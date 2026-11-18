"""Paired weighted-policy outcomes using the frozen scientific primitives."""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import asdict

from simulation_v2.contracts import (ContractError, OutcomeRecord, PolicyView,
                                     validate_outcome_record)
from simulation_v2.estimation import estimate, estimated_weak
from simulation_v2.graph import DecisionGraph, EnvironmentGraph
from simulation_v2.outcomes import evaluate, path_diagnostics
from simulation_v2.policies import full_path, prefix
from simulation_v2.preexecution_producer import SuppliedLearner
from simulation_v2.rng import Streams
from simulation_v2.transition import TransitionConfig, event_disturbances, transition

from schedule import ExtensionCell
from selection import WEIGHTS
from weighted_policy import weighted_path


def policy_name(alpha: float) -> str:
    if alpha not in WEIGHTS:
        raise ContractError("weight outside prespecified grid")
    return f"PDS-{WEIGHTS.index(alpha)}"


def produce_checkpoint(cell: ExtensionCell, graph_draw_id: int, replication_id: int,
                       supplied: Sequence[SuppliedLearner], decision_graph: DecisionGraph,
                       environment_graph: EnvironmentGraph | None, streams: Streams,
                       *, expected_learners: int = 20,
                       weights: tuple[float, ...] = WEIGHTS) -> dict[str, object]:
    """Use one observed learner/input stream for G-M and every alpha.

    `supplied` is injected; this function never samples a learner. The caller
    binds the stream master seed, graph identity, and checkpoint destination.
    """
    if (not weights or len(set(weights)) != len(weights) or any(alpha not in WEIGHTS for alpha in weights)
            or 0.0 not in weights):
        raise ContractError("checkpoint weights must be a distinct prespecified subset including zero")
    if (type(decision_graph) is not DecisionGraph or type(graph_draw_id) is not int
            or type(replication_id) is not int or graph_draw_id < 1 or replication_id < 1):
        raise ContractError("invalid checkpoint or decision Graph")
    if cell.graph_mode == "NONE":
        if environment_graph is not None or cell.environment != "A0":
            raise ContractError("A0 must have no environment Graph")
    elif (type(environment_graph) is not EnvironmentGraph
          or environment_graph.nodes != decision_graph.nodes):
        raise ContractError("invalid environment Graph")
    if cell.graph_mode == "EXACT" and environment_graph is not None and environment_graph.edges != decision_graph.edges:
        raise ContractError("EXACT environment Graph differs from decision Graph")
    if (len(supplied) != expected_learners
            or {item.learner_id for item in supplied} != set(range(1, expected_learners + 1))):
        raise ContractError("learner vector is incomplete or duplicated")
    config = TransitionConfig()
    traces = []
    for item in sorted(supplied, key=lambda x: x.learner_id):
        if (type(item) is not SuppliedLearner
                or set(item.baseline.values) != decision_graph.nodes
                or set(item.observations.values) != decision_graph.nodes
                or set(item.parameters.concept_learnability) != decision_graph.nodes
                or any(len(history) != 6 for history in item.observations.values.values())):
            raise ContractError("learner input dimensions differ from decision Graph")
        mastery = estimate(item.observations)
        weak = estimated_weak(mastery)
        view = PolicyView(mastery, weak, decision_graph)
        policy_results: dict[str, object] = {}
        for name, alpha in (("G-M", None), *((policy_name(a), a) for a in weights)):
            path = full_path("G-M", view) if alpha is None else weighted_path(view, alpha)
            diagnostics = path_diagnostics(path, decision_graph)
            if diagnostics.direct_violations or diagnostics.transitive_violations:
                raise ContractError("Graph-aware policy violated precedence")
            actions = prefix(path, cell.budget)
            state = item.baseline
            steps = []
            for step, studied in enumerate(actions.concepts):
                noise = event_disturbances(streams, graph_draw_id, replication_id,
                                           item.learner_id, step, studied,
                                           environment_graph, cell.environment, config.noise_sd)
                state = transition(state, studied, environment_graph, item.parameters,
                                   cell.environment, noise, config)
                steps.append({"studied": studied, "noise": noise, "state": dict(state.values)})
            outcome = evaluate(item.baseline, state, actions)
            record = OutcomeRecord(cell.cell_id, graph_draw_id, replication_id,
                                   item.learner_id, name, cell.budget,
                                   outcome.primary, outcome.primary_reason,
                                   outcome.actual_actions, outcome.true_weak_count,
                                   len(weak.concepts))
            validate_outcome_record(record)
            policy_results[name] = {
                "path": list(path.concepts), "actions": list(actions.concepts),
                "record": asdict(record), "steps": steps,
                "final_state": dict(state.values),
            }
        control = policy_results["G-M"]["record"]
        zero = policy_results[policy_name(0.0)]["record"]
        if (policy_results["G-M"]["path"] != policy_results[policy_name(0.0)]["path"]
                or control["primary"] != zero["primary"]):
            raise ContractError("alpha zero differs from G-M")
        reasons = {result["record"]["primary_reason"] for result in policy_results.values()}
        if len(reasons) != 1:
            raise ContractError("paired primary missingness is asymmetric")
        if any(result["record"]["primary"] is not None
               and not math.isfinite(result["record"]["primary"])
               for result in policy_results.values()):
            raise ContractError("nonfinite paired outcome")
        traces.append({
            "learner_id": item.learner_id,
            "baseline": dict(item.baseline.values),
            "observations": {k: list(v) for k, v in item.observations.values.items()},
            "parameters": {"learner_rate": item.parameters.learner_rate,
                           "concept_learnability": dict(item.parameters.concept_learnability)},
            "estimated_mastery": dict(mastery.values),
            "estimated_weak": sorted(weak.concepts),
            "policies": policy_results,
        })
    return {"schema": "pds-extension-checkpoint-v1", "split": cell.split,
            "cell_id": cell.cell_id, "source_factor_cell": cell.source_cell_id,
            "environment": cell.environment, "graph_mode": cell.graph_mode,
            "budget": cell.budget, "graph_draw_id": graph_draw_id,
            "replication_id": replication_id, "decision_graph_sha256": decision_graph.hash(),
            "environment_graph_sha256": environment_graph.hash() if environment_graph else None,
            "master_seed": streams.master_seed, "weights": list(weights), "traces": traces}
