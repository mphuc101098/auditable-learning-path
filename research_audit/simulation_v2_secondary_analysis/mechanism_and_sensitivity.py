"""Read-only trace and frozen-grid summaries for Simulation V2."""

from __future__ import annotations

import csv
import hashlib
import json
from collections import defaultdict
from pathlib import Path

from simulation_v2.experiment import load_manifest
from simulation_v2.graph import load_decision_graph
from simulation_v2.preexecution_outcome_archive import ORIGINAL_GRAPH

from .audit_and_contrasts import ARCHIVE, EXPECTED, FINAL, HERE, RUN_ID, sha, write_csv


def record():
    return defaultdict(float)


def graph_violations(path, weak, graph):
    seen = set()
    violations = 0
    for node in path:
        if graph.ancestors(node) & weak - seen:
            violations += 1
        seen.add(node)
    return violations


def main() -> None:
    marker_path = ARCHIVE / "complete.json"
    if sha(marker_path.read_bytes()) != EXPECTED[marker_path]:
        raise RuntimeError("completion marker drift")
    marker = json.loads(marker_path.read_bytes())
    manifest = load_manifest()
    cells = {(c["environment"], c["graphMode"], c["budget"]): c
             for c in manifest["cells"] if c["block"] == "core" and c["sensitivity"] is None}
    focus = [(env, mode, budget) for env, mode in
             (("A0", "NONE"), ("B_WEAK", "EXACT"), ("B_STRONG", "EXACT"),
              ("B_STRONG", "PARTIAL_HIGH9")) for budget in (5, 10)]
    if not all(k in cells for k in focus):
        raise RuntimeError("core focused schedule incomplete")
    graph_sha = sha(ORIGINAL_GRAPH.read_bytes())
    decision = load_decision_graph(ORIGINAL_GRAPH, graph_sha)
    catalogue_path = HERE.parent / "phase_02c_gate_p" / "13_PREEXECUTION_MANIFEST.json"
    catalogue = json.loads(catalogue_path.read_bytes())
    if catalogue["source_integrity"]["original_graph_sha256"] != graph_sha:
        raise RuntimeError("original graph hash mismatch")
    env_graphs = {}
    for item in catalogue["graph_draws"]:
        if item["treatment"] != "PARTIAL_HIGH9":
            continue
        source = HERE.parents[1] / item["path"]
        if sha(source.read_bytes()) != item["sha256"]:
            raise RuntimeError("graph catalogue hash mismatch")
        payload = json.loads(source.read_bytes())["payload"]
        from simulation_v2.graph import EnvironmentGraph
        graph = EnvironmentGraph(frozenset(payload["nodes"]),
                                 frozenset(tuple(edge) for edge in payload["edges"]))
        if graph.hash() != item["derived_graph_hash"]:
            raise RuntimeError("derived graph hash mismatch")
        env_graphs[item["draw_index"]] = graph
    if len(env_graphs) != 20:
        raise RuntimeError("partial-high9 graph catalogue incomplete")

    summary = defaultdict(record)
    prefix = {}
    policy_prefix = defaultdict(dict)
    for env, mode, budget in focus:
        cell_id = cells[(env, mode, budget)]["cellId"]
        for draw in range(1, 21):
            environment_graph = (None if mode == "NONE" else decision if mode == "EXACT"
                                 else env_graphs[draw])
            for rep in range(1, 5):
                chunk_id = f"{cell_id}--g{draw:02}--r{rep:02}"
                raw = (ARCHIVE / "chunks" / f"{chunk_id}.json").read_bytes()
                if sha(raw) != marker["record_sha256"][chunk_id]:
                    raise RuntimeError(f"chunk SHA drift {chunk_id}")
                payload = json.loads(raw)["payload"]
                if len(payload["rows"]) != 140 or len(payload["traces"]) != 140:
                    raise RuntimeError(f"incomplete trace {chunk_id}")
                rows = {(r["learner_id"], r["policy"]): r for r in payload["rows"]}
                for trace in payload["traces"]:
                    learner = trace["learner_id"]
                    policy = trace["policy"]
                    row = rows[(learner, policy)]
                    key = (env, mode, budget, policy)
                    s = summary[key]
                    s["n"] += 1
                    weak = frozenset(trace["estimated_weak"])
                    path = tuple(trace["full_path"])
                    executed = tuple(trace["executed_prefix"])
                    if len(path) != len(weak) or set(path) != weak or len(executed) != row["actual_actions"]:
                        raise RuntimeError(f"trace path/row mismatch {chunk_id}")
                    s["weak_sum"] += len(weak)
                    s["actions_sum"] += len(executed)
                    s["weak_lt5"] += len(weak) < 5
                    s["weak_5to9"] += 5 <= len(weak) < 10
                    s["weak_gte10"] += len(weak) >= 10
                    s["no_actions"] += len(executed) == 0
                    outcome = row["primary"]
                    if outcome is None:
                        if row["primary_reason"] != "EMPTY_BASELINE_TRUE_WEAK_SET":
                            raise RuntimeError("invalid missingness")
                        s["missing"] += 1
                    else:
                        s["available"] += 1
                        s["primary_sum"] += outcome
                        s["negative"] += outcome < 0
                        s["zero"] += outcome == 0
                        if executed:
                            s["gain_per_action_sum"] += outcome / len(executed)
                            s["gain_per_action_n"] += 1
                    if policy not in ("B1", "RANDOM"):
                        s["decision_violation_steps"] += graph_violations(path, weak, decision)
                    if environment_graph is not None:
                        s["environment_violation_steps"] += graph_violations(path, weak, environment_graph)
                        states = trace["transition"]["states"]
                        if len(states) != len(executed):
                            raise RuntimeError("transition state count mismatch")
                        for step, concept in enumerate(executed):
                            parents = environment_graph.parents(concept)
                            before = trace["baseline"] if step == 0 else states[step - 1]
                            if parents:
                                s["readiness_sum"] += sum(before[p] for p in parents) / len(parents)
                                s["readiness_n"] += 1
                    individual = (env, mode, draw, rep, learner, policy)
                    prefix[(individual, budget)] = executed
                    policy_prefix[(env, mode, budget, draw, rep, learner)][policy] = executed
        print("TRACE_CELL_VERIFIED", cell_id, flush=True)

    mechanism_rows = []
    for (env, mode, budget, policy), s in sorted(summary.items()):
        n = int(s["n"])
        if n != 1600 or s["available"] + s["missing"] != n:
            raise RuntimeError("mechanism denominator invalid")
        mechanism_rows.append({
            "environment": env, "graph_mode": mode, "budget": budget, "policy": policy,
            "learners": n, "primary_available": int(s["available"]),
            "missing_empty_true_weak": int(s["missing"]),
            "mean_estimated_weak": s["weak_sum"] / n,
            "mean_actual_actions": s["actions_sum"] / n,
            "estimated_weak_lt5_pct": 100 * s["weak_lt5"] / n,
            "estimated_weak_5to9_pct": 100 * s["weak_5to9"] / n,
            "estimated_weak_gte10_pct": 100 * s["weak_gte10"] / n,
            "zero_action_pct": 100 * s["no_actions"] / n,
            "mean_primary_available": s["primary_sum"] / s["available"],
            "mean_primary_per_action_available_nonzero_actions":
                s["gain_per_action_sum"] / s["gain_per_action_n"],
            "negative_primary_count": int(s["negative"]), "zero_primary_count": int(s["zero"]),
            "mean_environment_parent_readiness_at_executed_steps":
                s["readiness_sum"] / s["readiness_n"] if s["readiness_n"] else "",
            "environment_parent_readiness_steps": int(s["readiness_n"]),
            "decision_graph_violation_steps": int(s["decision_violation_steps"]),
            "environment_graph_violation_steps": int(s["environment_violation_steps"]),
        })

    overlap = defaultdict(record)
    for key, paths in policy_prefix.items():
        env, mode, budget, *_ = key
        if set(paths) != {"B1", "B3", "P", "RANDOM", "G-M", "G-R", "G-PDS"}:
            raise RuntimeError("incomplete policy path vector")
        for a, b in (("B1", "B3"), ("B3", "P"), ("B1", "P")):
            s = overlap[(env, mode, budget, a, b)]
            left, right = paths[a], paths[b]
            s["n"] += 1
            s["identical"] += left == right
            s["shared_sum"] += len(set(left) & set(right))
            s["union_sum"] += len(set(left) | set(right))
    overlap_rows = []
    for (env, mode, budget, a, b), s in sorted(overlap.items()):
        overlap_rows.append({"environment": env, "graph_mode": mode, "budget": budget,
                             "policy_a": a, "policy_b": b, "paired_learners": int(s["n"]),
                             "identical_order_pct": 100 * s["identical"] / s["n"],
                             "mean_shared_concepts": s["shared_sum"] / s["n"],
                             "pooled_set_jaccard": s["shared_sum"] / s["union_sum"] if s["union_sum"] else 1.0})

    cross = defaultdict(record)
    for (individual, budget), p in prefix.items():
        if budget != 5:
            continue
        longer = prefix.get((individual, 10))
        if longer is None:
            raise RuntimeError("missing cross-budget learner-policy pair")
        env, mode, *_rest, policy = individual
        s = cross[(env, mode, policy)]
        s["n"] += 1
        s["b5_is_b10_prefix"] += p == longer[:len(p)]
        s["b5_same_as_b10_first5"] += p == longer[:5]
        s["b5_b10_shared_sum"] += len(set(p) & set(longer))
        s["b5_b10_union_sum"] += len(set(p) | set(longer))
    cross_rows = []
    for (env, mode, policy), s in sorted(cross.items()):
        if s["n"] != 1600:
            raise RuntimeError("cross-budget denominator invalid")
        cross_rows.append({"environment": env, "graph_mode": mode, "policy": policy,
                           "paired_learners": int(s["n"]),
                           "b5_exact_prefix_of_b10_pct": 100 * s["b5_is_b10_prefix"] / s["n"],
                           "mean_shared_concepts": s["b5_b10_shared_sum"] / s["n"],
                           "pooled_set_jaccard": s["b5_b10_shared_sum"] / s["b5_b10_union_sum"]
                           if s["b5_b10_union_sum"] else 1.0})

    # All 98 frozen conditions: descriptive policy contrasts only, no new significance tests.
    source = FINAL / "DESCRIPTIVE_98_CELL_POLICY_SUMMARY.csv"
    if sha(source.read_bytes()) != EXPECTED[source]:
        raise RuntimeError("98-cell summary drift")
    with source.open(newline="", encoding="utf-8") as stream:
        summary_source = {(r["cell_id"], r["policy"]): r for r in csv.DictReader(stream)}
    sensitivity_rows = []
    for cell in manifest["cells"]:
        cell_id = cell["cellId"]
        for a, b in (("B3", "B1"), ("P", "B3"), ("P", "B1")):
            first, second = summary_source[(cell_id, a)], summary_source[(cell_id, b)]
            if first["primary_available"] != second["primary_available"]:
                raise RuntimeError("policy missingness mismatch in descriptive grid")
            sensitivity_rows.append({
                "cell_id": cell_id, "block": cell["block"], "environment": cell["environment"],
                "graph_mode": cell["graphMode"], "budget": cell["budget"],
                "sensitivity_axis": cell["sensitivity"]["axis"] if cell["sensitivity"] else "",
                "sensitivity_value": cell["sensitivity"]["value"] if cell["sensitivity"] else "",
                "contrast": f"{a}-{b}", "first_mean_primary": first["mean_primary_available"],
                "second_mean_primary": second["mean_primary_available"],
                "descriptive_difference": float(first["mean_primary_available"]) - float(second["mean_primary_available"]),
                "available_each_policy": first["primary_available"],
                "first_graph_mean_min": first["graph_mean_min"],
                "first_graph_mean_max": first["graph_mean_max"],
                "second_graph_mean_min": second["graph_mean_min"],
                "second_graph_mean_max": second["graph_mean_max"],
            })
    if len(sensitivity_rows) != 294:
        raise RuntimeError("98-cell contrast coverage invalid")

    write_csv(HERE / "CORE_TRACE_MECHANISM.csv", mechanism_rows)
    write_csv(HERE / "WITHIN_BUDGET_PREFIX_OVERLAP.csv", overlap_rows)
    write_csv(HERE / "CROSS_BUDGET_PREFIX.csv", cross_rows)
    write_csv(HERE / "FROZEN_GRID_DESCRIPTIVE_CONTRASTS.csv", sensitivity_rows)
    print("MECHANISM_AND_SENSITIVITY_READY", flush=True)


if __name__ == "__main__":
    main()
