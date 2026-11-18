"""Non-executing bridge from computed learner vectors to frozen checkpoints."""

from __future__ import annotations

import hashlib
from dataclasses import asdict, dataclass
from typing import Mapping, Sequence

from .contracts import LatentState, LearnerParameters, ObservedResponses, OutcomeRecord, PolicyView
from .estimation import estimate, estimated_weak
from .experiment import FixtureResult
from .gate_p_archive import GatePArchiveError
from .graph import DecisionGraph, EnvironmentGraph
from .preexecution_outcome_archive import FrozenOutcomeArchive, POLICIES, _factors
from .policies import full_path
from .rng import RNG_VERSION, Streams, canonical_bytes


@dataclass(frozen=True)
class LearnerVector:
    learner_id: int
    baseline: LatentState
    observations: ObservedResponses
    estimated_weak_count: int
    results: tuple[FixtureResult, ...]
    final_states: Mapping[str, LatentState]
    parameters: LearnerParameters | None = None
    disturbances: Mapping[str, tuple[Mapping[str, float], ...]] | None = None
    intermediate_states: Mapping[str, tuple[LatentState, ...]] | None = None


def _provenance(vector: LearnerVector) -> str:
    return hashlib.sha256(canonical_bytes({
        "baseline": dict(vector.baseline.values),
        "observations": {key: list(value) for key, value in vector.observations.values.items()},
    })).hexdigest()


def save_learner_vectors(
    archive: FrozenOutcomeArchive, cell_id: str, graph_draw_id: int,
    replication_id: int, vectors: Sequence[LearnerVector],
    decision_graph: DecisionGraph, environment_graph: EnvironmentGraph | None,
) -> str:
    """Validate a complete handoff; this function never computes a learner or outcome."""
    _chunk_id, cell, graph_hash = archive._identity(cell_id, graph_draw_id, replication_id)
    if type(decision_graph) is not DecisionGraph or decision_graph.hash() != archive.source_graph_hash:
        raise GatePArchiveError("computed decision Graph identity differs from frozen source")
    if cell["graphMode"] == "NONE":
        if environment_graph is not None:
            raise GatePArchiveError("A0 must not receive an environment Graph")
    elif type(environment_graph) is not EnvironmentGraph or environment_graph.hash() != graph_hash:
        raise GatePArchiveError("computed environment Graph identity differs from frozen cell")
    if len(vectors) != 20 or {v.learner_id for v in vectors} != set(range(1, 21)):
        raise GatePArchiveError("checkpoint requires exactly 20 distinct learner vectors")
    budget = cell["budget"]
    rows: list[OutcomeRecord] = []
    traces: list[dict[str, object]] = []
    provenance: dict[str, str] = {}
    for vector in vectors:
        if (set(vector.baseline.values) != set(vector.observations.values)
                or (not archive.fixture_only and set(vector.baseline.values) != decision_graph.nodes)):
            raise GatePArchiveError("baseline and observations have different concepts")
        if not archive.fixture_only and any(len(history) != 6 for history in vector.observations.values.values()):
            raise GatePArchiveError("production requires six observations per concept")
        mastery = estimate(vector.observations)
        weak = estimated_weak(mastery).concepts
        if type(vector.estimated_weak_count) is not int or vector.estimated_weak_count != len(weak):
            raise GatePArchiveError("invalid estimated weak count")
        if (len(vector.results) != len(POLICIES) or {result.policy for result in vector.results} != POLICIES
                or set(vector.final_states) != POLICIES):
            raise GatePArchiveError("learner needs one outcome per frozen policy")
        if not archive.fixture_only and (vector.parameters is None or vector.disturbances is None
                or vector.intermediate_states is None or set(vector.disturbances) != POLICIES
                or set(vector.intermediate_states) != POLICIES):
            raise GatePArchiveError("production requires complete transition evidence")
        true_weak_count = sum(value < .5 for value in vector.baseline.values.values())
        provenance[str(vector.learner_id)] = _provenance(vector)
        for result in vector.results:
            outcome = result.outcome
            path = result.full_path
            prefix = result.executed_prefix
            if (outcome.true_weak_count != true_weak_count
                    or outcome.actual_actions != len(result.executed_prefix)
                    or len(prefix) != min(budget, len(weak))
                    or prefix != path[:min(budget, len(path))]
                    or not set(path) <= decision_graph.nodes
                    or len(path) != len(weak) or set(path) != weak
                    or len(path) != len(set(path))
                    or (result.policy not in ("B1", "RANDOM") and any(
                        path.index(ancestor) > path.index(concept) for concept in path
                        for ancestor in decision_graph.ancestors(concept) & weak))):
                raise GatePArchiveError("computed outcome/path disagrees with baseline or budget")
            if set(vector.final_states[result.policy].values) != set(vector.baseline.values):
                raise GatePArchiveError("final state dimensions differ from baseline")
            if not archive.fixture_only:
                expected = full_path(result.policy, PolicyView(mastery, estimated_weak(mastery), decision_graph),
                                     Streams(archive.binding["master_seed"]),
                                     (graph_draw_id, replication_id, vector.learner_id)).concepts
                if path != expected:
                    raise GatePArchiveError("frozen named-policy ordering mismatch")
            rows.append(OutcomeRecord(
                cell_id, graph_draw_id, replication_id, vector.learner_id,
                result.policy, budget, outcome.primary, outcome.primary_reason,
                outcome.actual_actions, outcome.true_weak_count,
                vector.estimated_weak_count, _factors(cell),
            ))
            traces.append({
                "learner_id": vector.learner_id, "policy": result.policy,
                "baseline": dict(vector.baseline.values),
                "observations": {key: list(value) for key, value in vector.observations.values.items()},
                "mastery": dict(mastery.values), "estimated_weak": sorted(weak),
                "full_path": list(path), "executed_prefix": list(prefix),
                "final_state": dict(vector.final_states[result.policy].values),
                "outcome": asdict(outcome),
                "rng": {"master_seed": archive.binding["master_seed"], "graph_draw_id": graph_draw_id,
                        "replication_id": replication_id, "learner_id": vector.learner_id,
                        "policy": result.policy, "action_steps": list(range(len(prefix))),
                        "policy_domain": "policy_random", "policy_key": [graph_draw_id, replication_id, vector.learner_id],
                        "rng_version": RNG_VERSION},
                "transition": None if archive.fixture_only else {
                    "learner_rate": vector.parameters.learner_rate,
                    "concept_learnability": dict(vector.parameters.concept_learnability),
                    "environment_graph_sha256": None if environment_graph is None else environment_graph.hash(),
                    "disturbances": [dict(step) for step in vector.disturbances[result.policy]],
                    "states": [dict(state.values) for state in vector.intermediate_states[result.policy]],
                },
            })
    return archive.save(cell_id, graph_draw_id, replication_id, rows, provenance, traces)
