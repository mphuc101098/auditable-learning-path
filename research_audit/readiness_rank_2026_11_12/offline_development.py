"""Read-only candidate-policy replay on the prior PDS validation archive."""

from __future__ import annotations

import hashlib
import json
import math
from collections import defaultdict
from pathlib import Path

from simulation_v2.contracts import ContractError, FullPath, LatentState, LearnerParameters, ObservedResponses, PolicyView
from simulation_v2.estimation import estimate, estimated_weak
from simulation_v2.gate_p_archive import _write_once
from simulation_v2.gate_p_preflight import GRAPH_FILE, GRAPH_SHA
from simulation_v2.graph import EnvironmentGraph, load_decision_graph, transform
from simulation_v2.outcomes import evaluate, path_diagnostics
from simulation_v2.policies import full_path, pds, prefix
from simulation_v2.rng import Streams, canonical_bytes
from simulation_v2.transition import TransitionConfig, event_disturbances, transition

from runner import open_archive, preflight
from schedule import cells


ROOT = Path(__file__).resolve().parent
BETAS = (0.0, 0.175, 0.35, 0.525, 0.70)
EXPECTED_CELLS = 10
EXPECTED_CHECKPOINTS = 800


def readiness_path(view: PolicyView, beta: float):
    if beta not in BETAS:
        raise ContractError("beta is outside the fixed development grid")
    remaining = set(view.weak.concepts)
    path: list[str] = []
    while remaining:
        eligible = sorted(c for c in remaining if not (view.decision_graph.ancestors(c) & remaining))
        if not eligible:
            raise ContractError("cycle in weak-set induced graph")
        chosen = min(eligible, key=lambda c: (-(1 - view.mastery.values[c] - beta * pds(c, view)), c))
        path.append(chosen)
        remaining.remove(chosen)
    result = FullPath(tuple(path))
    diagnostics = path_diagnostics(result, view.decision_graph)
    if diagnostics.direct_violations or diagnostics.transitive_violations:
        raise ContractError("readiness policy violates the decision Graph")
    if beta == 0 and result != full_path("G-M", view):
        raise ContractError("beta zero does not reproduce G-M")
    return result


def replay() -> dict[str, object]:
    preflight()
    archive = open_archive("validation")
    archive.verify_completion()
    expected = tuple(archive.expected)
    if len(expected) != EXPECTED_CHECKPOINTS:
        raise ContractError("development checkpoint schedule changed")
    decision = load_decision_graph(GRAPH_FILE, GRAPH_SHA)
    streams = Streams(20261111)
    config = TransitionConfig()
    factors = {cell.cell_id: cell for cell in cells("validation")}
    if len(factors) != EXPECTED_CELLS:
        raise ContractError("focused factor inventory changed")
    graph_cache: dict[tuple[str, int], EnvironmentGraph] = {}
    rep_differences: dict[tuple[str, float, int, int], float] = {}
    available: dict[str, int] = defaultdict(int)
    missing: dict[str, int] = defaultdict(int)
    for index, chunk_id in enumerate(expected, 1):
        payload = archive.load_payload(chunk_id)
        cell = factors[payload["cell_id"]]
        graph, rep = payload["graph_draw_id"], payload["replication_id"]
        if payload["decision_graph_sha256"] != decision.hash():
            raise ContractError("saved decision Graph differs")
        if cell.graph_mode == "NONE":
            environment = None
        elif cell.graph_mode == "EXACT":
            environment = EnvironmentGraph(decision.nodes, decision.edges)
        else:
            key = cell.graph_mode, graph
            if key not in graph_cache:
                graph_cache[key] = transform(decision, cell.graph_mode, graph, streams)[0]
            environment = graph_cache[key]
        if payload["environment_graph_sha256"] != (environment.hash() if environment else None):
            raise ContractError("saved environment Graph differs")
        by_beta: dict[float, list[float]] = {beta: [] for beta in BETAS}
        if len(payload["traces"]) != 20:
            raise ContractError("saved learner vector differs")
        for trace in payload["traces"]:
            learner_id = trace["learner_id"]
            before = LatentState(trace["baseline"])
            observations = ObservedResponses({k: tuple(v) for k, v in trace["observations"].items()})
            params = LearnerParameters(trace["parameters"]["concept_learnability"],
                                       trace["parameters"]["learner_rate"])
            mastery = estimate(observations)
            weak = estimated_weak(mastery)
            if (dict(mastery.values) != trace["estimated_mastery"]
                    or sorted(weak.concepts) != trace["estimated_weak"]):
                raise ContractError("saved estimated state differs")
            view = PolicyView(mastery, weak, decision)
            reference = trace["policies"]["G-M"]
            reference_primary = reference["record"]["primary"]
            for beta in BETAS:
                path = readiness_path(view, beta)
                actions = prefix(path, cell.budget)
                state = before
                for step, studied in enumerate(actions.concepts):
                    noise = event_disturbances(streams, graph, rep, learner_id, step, studied,
                                               environment, cell.environment, config.noise_sd)
                    state = transition(state, studied, environment, params, cell.environment, noise, config)
                outcome = evaluate(before, state, actions)
                if beta == 0 and (list(path.concepts) != reference["path"]
                                  or outcome.primary != reference_primary):
                    if outcome.primary is None or reference_primary is None or not math.isclose(
                            outcome.primary, reference_primary, abs_tol=1e-12):
                        raise ContractError("G-M zero-beta replay differs")
                if (outcome.primary is None) != (reference_primary is None):
                    raise ContractError("paired primary availability differs")
                if outcome.primary is not None:
                    by_beta[beta].append(outcome.primary - reference_primary)
            if reference_primary is None:
                missing[cell.source_cell_id] += 1
            else:
                available[cell.source_cell_id] += 1
        if any(len(by_beta[beta]) != len(by_beta[0]) for beta in BETAS):
            raise ContractError("paired checkpoint missingness differs")
        if not by_beta[0]:
            raise ContractError("checkpoint has no eligible learner")
        for beta in BETAS:
            rep_differences[cell.source_cell_id, beta, graph, rep] = math.fsum(by_beta[beta]) / len(by_beta[beta])
        if index % 100 == 0:
            print(json.dumps({"checked": index, "expected": EXPECTED_CHECKPOINTS}), flush=True)
    if len(rep_differences) != EXPECTED_CHECKPOINTS * len(BETAS):
        raise ContractError("upper-unit comparison incomplete")

    cell_means: dict[float, dict[str, float]] = {beta: {} for beta in BETAS}
    for cell in factors.values():
        for beta in BETAS:
            if cell.graph_mode == "PARTIAL_HIGH9":
                draw_means = [math.fsum(rep_differences[cell.source_cell_id, beta, g, r]
                                        for r in range(1, 5)) / 4 for g in range(1, 21)]
                value = math.fsum(draw_means) / 20
            else:
                value = math.fsum(rep_differences[cell.source_cell_id, beta, g, r]
                                  for g in range(1, 21) for r in range(1, 5)) / 80
            cell_means[beta][cell.source_cell_id] = value
    summary: dict[str, object] = {}
    for beta in BETAS:
        means = cell_means[beta]
        families = {family: math.fsum(means[cell.source_cell_id] for cell in factors.values()
                                     if cell.environment == family)
                    / sum(cell.environment == family for cell in factors.values())
                    for family in ("A0", "B_WEAK", "B_STRONG")}
        overall = math.fsum(means.values()) / EXPECTED_CELLS
        summary[str(beta)] = {"overall": overall, "families": families,
                              "admissible": all(value >= 0 for value in families.values()),
                              "development_positive": overall > 0 and all(value >= 0 for value in families.values()),
                              "cells": means}
    candidates = [beta for beta in BETAS if beta > 0 and summary[str(beta)]["development_positive"]]
    selected = min(candidates, key=lambda beta: (-round(summary[str(beta)]["overall"], 12), beta)) if candidates else None
    return {"schema": "readiness-ranking-development-replay-v1", "source_split": "validation_only",
            "source_complete_sha256": hashlib.sha256((archive.root / "complete.json").read_bytes()).hexdigest(),
            "graph_sha256": GRAPH_SHA, "beta_grid": list(BETAS), "checked_checkpoints": len(expected),
            "available_by_cell": dict(available), "missing_by_cell": dict(missing),
            "summary": summary, "selected_beta_for_future_independent_test": selected,
            "claim_boundary": "exploratory development replay; no held-out or real-student claim"}


if __name__ == "__main__":
    result = replay()
    target = ROOT / "DEVELOPMENT_RESULT.json"
    _write_once(target, result)
    print(json.dumps({"selected_beta": result["selected_beta_for_future_independent_test"],
                      "summary": {beta: {k: v for k, v in row.items() if k != "cells"}
                                  for beta, row in result["summary"].items()},
                      "result_sha256": hashlib.sha256(target.read_bytes()).hexdigest()}, sort_keys=True))
