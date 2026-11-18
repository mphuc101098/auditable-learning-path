"""Paired, hierarchy-aware descriptive analysis for the PDS extension."""

from __future__ import annotations

import math
from collections import defaultdict

from simulation_v2.contracts import ContractError

from archive import ExtensionArchive
from producer import policy_name
from schedule import cells, checkpoints


def cell_means(archive: ExtensionArchive, split: str,
               weights: tuple[float, ...]) -> tuple[dict[float, dict[str, float]], dict[str, object]]:
    """Equal upper-unit means; every policy uses the same eligible learner rows."""
    archive.verify_completion()
    if not weights or 0.0 not in weights or len(set(weights)) != len(weights):
        raise ContractError("analysis weights are incomplete")
    expected = {(cell.cell_id, graph, rep) for cell, graph, rep in checkpoints(split)}
    by_cell: dict[str, dict[float, dict[tuple[int, int], float]]] = {
        cell.cell_id: {alpha: {} for alpha in weights} for cell in cells(split)
    }
    denominators: dict[str, dict[tuple[int, int], int]] = defaultdict(dict)
    observed = set()
    for cell, graph, rep in checkpoints(split):
        chunk_id = f"{cell.cell_id}--g{graph:02}--r{rep:02}"
        payload = archive.load_payload(chunk_id)
        if (payload.get("split") != split or payload.get("cell_id") != cell.cell_id
                or payload.get("graph_draw_id") != graph or payload.get("replication_id") != rep
                or set(payload.get("weights", ())) != set(weights)
                or len(payload.get("traces", ())) != 20):
            raise ContractError("extension checkpoint factor, weight or learner identity differs")
        if {trace["learner_id"] for trace in payload["traces"]} != set(range(1, 21)):
            raise ContractError("paired learner IDs are incomplete")
        pairs: dict[float, list[float]] = {alpha: [] for alpha in weights}
        eligible = 0
        for trace in payload["traces"]:
            policies = trace["policies"]
            if set(policies) != {"G-M", *(policy_name(alpha) for alpha in weights)}:
                raise ContractError("paired policies are incomplete")
            control = policies["G-M"]["record"]
            reference = control["primary"]
            if (reference is None) != (control["primary_reason"] == "EMPTY_BASELINE_TRUE_WEAK_SET"):
                raise ContractError("invalid control primary missingness")
            if reference is None and control["true_weak_count"] != 0:
                raise ContractError("invalid missing control outcome")
            if reference is not None:
                eligible += 1
            for alpha in weights:
                record = policies[policy_name(alpha)]["record"]
                value = record["primary"]
                if (value is None) != (reference is None):
                    raise ContractError("asymmetric primary missingness")
                if (record["true_weak_count"] != control["true_weak_count"]
                        or record["actual_actions"] != control["actual_actions"]):
                    raise ContractError("paired baseline or action count differs")
                if value is not None:
                    if not -1 <= value <= 1 or not -1 <= reference <= 1:
                        raise ContractError("primary outside [-1,1]")
                    pairs[alpha].append(value - reference)
        if eligible == 0:
            raise ContractError("replication has no eligible learner outcomes")
        denominators[cell.cell_id][(graph, rep)] = eligible
        for alpha in weights:
            by_cell[cell.cell_id][alpha][(graph, rep)] = math.fsum(pairs[alpha]) / eligible
        observed.add((cell.cell_id, graph, rep))
    if observed != expected:
        raise ContractError("extension analysis has missing or extra checkpoint")
    result: dict[float, dict[str, float]] = {alpha: {} for alpha in weights}
    for cell in cells(split):
        for alpha in weights:
            rep_means = by_cell[cell.cell_id][alpha]
            if len(rep_means) != 80:
                raise ContractError("cell lacks 80 complete replications")
            if cell.graph_mode in ("NONE", "EXACT"):
                mean = math.fsum(rep_means.values()) / 80
            else:
                graph_means = [math.fsum(rep_means[(graph, rep)] for rep in range(1, 5)) / 4
                               for graph in range(1, 21)]
                mean = math.fsum(graph_means) / 20
            result[alpha][cell.source_cell_id] = mean
    audit = {"split": split, "checkpoints": len(observed),
             "eligible_learners_by_cell": {cell: sum(reps.values()) for cell, reps in denominators.items()},
             "replication_means": {
                 cell.cell_id: {
                     str(alpha): {f"g{graph:02}-r{rep:02}": value
                                  for (graph, rep), value in by_cell[cell.cell_id][alpha].items()}
                     for alpha in weights
                 } for cell in cells(split)
             },
             "estimand": "equal replication E80 / equal graph G20; equal focused cells"}
    return result, audit
