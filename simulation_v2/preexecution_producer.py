"""Fixture-supplied producer bridge; never draws a research learner or runs a cell."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Mapping, Sequence

from .contracts import ContractError, LatentState, LearnerParameters, ObservedResponses, PolicyView
from .estimation import estimate, estimated_weak
from .experiment import FixtureResult
from .graph import DecisionGraph, EnvironmentGraph
from .learner import draw_baseline, draw_observations
from .outcomes import evaluate
from .policies import POLICIES, full_path, prefix
from .preexecution_outcome_archive import FrozenOutcomeArchive
from .preexecution_vector_adapter import LearnerVector, save_learner_vectors
from .rng import Streams
from .transition import event_disturbances, transition


@dataclass(frozen=True)
class SuppliedLearner:
    learner_id: int
    baseline: LatentState
    observations: ObservedResponses
    parameters: LearnerParameters


def draw_input_for_cell(
    cell: Mapping[str, object], concepts: Iterable[str], streams: Streams,
    graph_draw_id: int, replication_id: int, learner_id: int,
) -> SuppliedLearner:
    """Wire frozen samplers to cell factors; Step 03 calls only use toy coordinates."""
    sensitivity = cell["sensitivity"]
    if sensitivity is not None and sensitivity["axis"] not in (
        "eta", "response_discrimination", "learner_rate_width"
    ):
        raise ContractError("unknown sampling sensitivity axis")
    rate_width = (sensitivity["value"] if sensitivity is not None
                  and sensitivity["axis"] == "learner_rate_width" else .20)
    discrimination = (sensitivity["value"] if sensitivity is not None
                      and sensitivity["axis"] == "response_discrimination" else 1.2)
    baseline = draw_baseline(
        concepts, streams, graph_draw_id, replication_id, learner_id, rate_width,
    )
    observations = draw_observations(
        baseline.latent, streams, graph_draw_id, replication_id,
        learner_id, discrimination,
    )
    return SuppliedLearner(learner_id, baseline.latent, observations, baseline.parameters)


def prepare_supplied_vectors(
    archive: FrozenOutcomeArchive, cell_id: str, graph_draw_id: int,
    replication_id: int, supplied: Sequence[SuppliedLearner],
    decision_graph: DecisionGraph, environment_graph: EnvironmentGraph | None,
) -> tuple[LearnerVector, ...]:
    """Run frozen policies/transitions on explicitly supplied inputs only."""
    _, cell, graph_hash = archive._identity(cell_id, graph_draw_id, replication_id)
    if decision_graph.hash() != archive.source_graph_hash or type(decision_graph) is not DecisionGraph:
        raise ContractError("decision Graph differs from frozen source")
    if cell["graphMode"] == "NONE":
        if environment_graph is not None:
            raise ContractError("A0 must not have an environment Graph")
    elif type(environment_graph) is not EnvironmentGraph or environment_graph.hash() != graph_hash:
        raise ContractError("environment Graph differs from frozen cell")
    if len(supplied) != 20 or {item.learner_id for item in supplied} != set(range(1, 21)):
        raise ContractError("fixture requires exactly 20 distinct learner inputs")
    for item in supplied:
        if (type(item) is not SuppliedLearner or type(item.baseline) is not LatentState
                or type(item.observations) is not ObservedResponses
                or type(item.parameters) is not LearnerParameters
                or set(item.baseline.values) != decision_graph.nodes
                or set(item.observations.values) != decision_graph.nodes
                or set(item.parameters.concept_learnability) != decision_graph.nodes
                or any(len(history) != 6 for history in item.observations.values.values())):
            raise ContractError("fixture input dimensions or observations differ from frozen domain")

    streams = Streams(archive.binding["master_seed"])
    config = archive._transition_config(cell)
    result = []
    for item in sorted(supplied, key=lambda value: value.learner_id):
        mastery = estimate(item.observations)
        weak = estimated_weak(mastery)
        view = PolicyView(mastery, weak, decision_graph)
        policy_results = []
        final_states = {}
        disturbances = {}
        intermediate_states = {}
        for policy in POLICIES:
            path = full_path(policy, view, streams, (graph_draw_id, replication_id, item.learner_id))
            actions = prefix(path, cell["budget"])
            state = item.baseline
            noise_steps = []
            state_steps = []
            for step, studied in enumerate(actions.concepts):
                noise = event_disturbances(
                    streams, graph_draw_id, replication_id, item.learner_id,
                    step, studied, environment_graph, cell["environment"], config.noise_sd,
                )
                state = transition(
                    state, studied, environment_graph, item.parameters,
                    cell["environment"], noise, config,
                )
                noise_steps.append(noise)
                state_steps.append(state)
            policy_results.append(FixtureResult(
                policy, path.concepts, actions.concepts,
                evaluate(item.baseline, state, actions),
            ))
            final_states[policy] = state
            disturbances[policy] = tuple(noise_steps)
            intermediate_states[policy] = tuple(state_steps)
        result.append(LearnerVector(
            item.learner_id, item.baseline, item.observations, len(weak.concepts),
            tuple(policy_results), final_states, item.parameters,
            disturbances, intermediate_states,
        ))
    return tuple(result)


def save_supplied_checkpoint(
    archive: FrozenOutcomeArchive, cell_id: str, graph_draw_id: int,
    replication_id: int, supplied: Sequence[SuppliedLearner],
    decision_graph: DecisionGraph, environment_graph: EnvironmentGraph | None,
) -> str:
    vectors = prepare_supplied_vectors(
        archive, cell_id, graph_draw_id, replication_id,
        supplied, decision_graph, environment_graph,
    )
    return save_learner_vectors(
        archive, cell_id, graph_draw_id, replication_id,
        vectors, decision_graph, environment_graph,
    )
