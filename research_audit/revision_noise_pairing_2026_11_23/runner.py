"""Noise-pairing sensitivity (see PROTOCOL.md). Only the transition-disturbance key differs from the frozen run.

    python -B -m research_audit.revision_noise_pairing_2026_11_23.runner validate   # ORIGINAL key == frozen producer
    python -B -m research_audit.revision_noise_pairing_2026_11_23.runner run        # CONCEPT and INDEPENDENT, 98 conditions
"""
from __future__ import annotations

import csv
import json
import os
import sys
import tempfile
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from reproduce_main_results import analysis_cells, condition_rows as frozen_rows, policy_means
from simulation_v2.contracts import OutcomeRecord, PolicyView
from simulation_v2.estimation import estimate, estimated_weak
from simulation_v2.outcomes import evaluate
from simulation_v2.policies import POLICIES, full_path, prefix
from simulation_v2.preexecution_outcome_archive import FrozenOutcomeArchive, _factors
from simulation_v2.preexecution_producer import draw_input_for_cell
from simulation_v2.rng import Streams
from simulation_v2.statistics import HYPOTHESES, confirmatory_results, exploratory_results
from simulation_v2.transition import event_disturbances, transition

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
KEYS = ("ORIGINAL", "CONCEPT", "INDEPENDENT")
CONTRASTS = (("P", "G-M"), ("P", "B3"), ("B3", "B1"), ("G-M", "B1"))


def disturbances(key, streams, g, r, learner, policy, step, studied, seen, environment, family, sd):
    if key == "ORIGINAL":
        return event_disturbances(streams, g, r, learner, step, studied, environment, family, sd)
    affected = [studied] + (sorted(environment.children(studied)) if family == "C_TRANSFER" else [])
    k = seen.count(studied)  # times this policy already studied the concept (always 0 in frozen paths)
    tail = (policy,) if key == "INDEPENDENT" else ()
    return {c: sd * streams.normal("transition", g, r, learner, "concept-keyed", studied, c, k, *tail) for c in affected}


def condition(args) -> dict:
    cell_id, key = args
    with tempfile.TemporaryDirectory() as directory:
        archive = FrozenOutcomeArchive(Path(directory))  # read-only use: frozen manifest and graph draws
    cell = archive.cells[cell_id]
    streams = Streams(archive.binding["master_seed"])
    config = archive._transition_config(cell)
    decision = archive.decision_graph
    rows, shared, actions = [], 0, 0
    for g in range(1, 21):
        environment = archive._environment_graph(cell, g)
        for r in range(1, 5):
            for learner in range(1, 21):
                item = draw_input_for_cell(cell, decision.nodes, streams, g, r, learner)
                mastery = estimate(item.observations)
                weak = estimated_weak(mastery)
                view = PolicyView(mastery, weak, decision)
                draws = {}
                for policy in sorted(POLICIES):
                    executed = prefix(full_path(policy, view, streams, (g, r, learner)), cell["budget"])
                    state, seen, used = item.baseline, [], []
                    for step, studied in enumerate(executed.concepts):
                        noise = disturbances(key, streams, g, r, learner, policy, step, studied, seen,
                                             environment, cell["environment"], config.noise_sd)
                        state = transition(state, studied, environment, item.parameters, cell["environment"], noise, config)
                        seen.append(studied)
                        used.append(noise[studied])
                    draws[policy] = used
                    outcome = evaluate(item.baseline, state, executed)
                    rows.append(OutcomeRecord(cell_id, g, r, learner, policy, cell["budget"], outcome.primary,
                                              outcome.primary_reason, outcome.actual_actions, outcome.true_weak_count,
                                              len(weak.concepts), _factors(cell)))
                shared += len(set(draws["P"]) & set(draws["G-M"]))
                actions += len(draws["P"])
    return {"cell": cell_id, "key": key, "rows": tuple(rows), "p_gm_shared": shared / actions if actions else None}


def validate() -> None:
    """The ORIGINAL key must give exactly the rows of the frozen producer (one full condition per environment family)."""
    for cell_id in ("V2-001", "V2-033"):  # A0 and child-transfer with a reversed-edge graph
        ours = sorted(condition((cell_id, "ORIGINAL"))["rows"], key=lambda x: (x.graph_draw_id, x.replication_id, x.learner_id, x.policy))
        frozen = sorted(frozen_rows(cell_id), key=lambda x: (x.graph_draw_id, x.replication_id, x.learner_id, x.policy))
        assert ours == frozen, cell_id
        print(cell_id, "ORIGINAL key reproduces the frozen producer:", len(ours), "rows identical", flush=True)


def analyse(rows_by_cell: dict, manifest_cells) -> dict:
    by_key = analysis_cells(manifest_cells)
    by_condition = {k: rows_by_cell[c] for k, c in by_key.items()}
    streams = Streams(20261014)
    results, holm = confirmatory_results(by_condition, streams, draws=4000)
    exploratory = exploratory_results(by_condition, streams, draws=4000)
    hypotheses = {h.id: {"contrast": f"{h.first}-{h.second}", "effect": results[h.id].effect,
                         "ci95": list(results[h.id].ci95), "holm_p": holm[h.id]} for h in HYPOTHESES}
    return {"hypotheses": hypotheses, "exploratory": {n: v.effect for n, v in exploratory.items()}}


def run() -> None:
    out = HERE / "results"
    if (out / "RESULTS.json").exists():
        raise SystemExit("results already exist; this run is write-once")
    with tempfile.TemporaryDirectory() as directory:
        manifest_cells = FrozenOutcomeArchive(Path(directory)).manifest["cells"]
    cells = [c["cellId"] for c in manifest_cells]
    evidence = json.loads((PROJECT / "research_audit/simulation_v2_final/FROZEN_ANALYSIS_EVIDENCE.json").read_bytes())
    with open(PROJECT / "research_audit/simulation_v2_final/DESCRIPTIVE_98_CELL_POLICY_SUMMARY.csv", newline="", encoding="utf-8") as h:
        reported_means = {}
        for row in csv.DictReader(h):
            reported_means.setdefault(row["cell_id"], {})[row["policy"]] = float(row["mean_primary_available"])
    reported = {"hypotheses": {k: {"effect": v["effect"], "ci95": v["ci95"], "holm_p": v["holm_p"]}
                               for k, v in evidence["hypotheses"].items()}}
    start = time.time()
    summary = {"protocol": "PROTOCOL.md", "seed": 20261014, "reported": reported, "variants": {}}
    table = []
    for key in ("CONCEPT", "INDEPENDENT"):
        rows_by_cell, shared = {}, {}
        with ProcessPoolExecutor(max(1, (os.cpu_count() or 2) - 1)) as pool:
            for result in pool.map(condition, [(c, key) for c in cells]):
                rows_by_cell[result["cell"]] = result["rows"]
                shared[result["cell"]] = result["p_gm_shared"]
                print(key, result["cell"], f"{time.time() - start:.0f} s", flush=True)
        means = {c: policy_means(rows) for c, rows in rows_by_cell.items()}
        variant = analyse(rows_by_cell, manifest_cells)
        same = {h: (v["effect"] > 0) == (reported["hypotheses"][h]["effect"] > 0)
                and (v["holm_p"] < .05) == (reported["hypotheses"][h]["holm_p"] < .05) for h, v in variant["hypotheses"].items()}
        counts = {}
        for a, b in CONTRASTS:
            new = {c: means[c][a] - means[c][b] for c in cells}
            old = {c: reported_means[c][a] - reported_means[c][b] for c in cells}
            counts[f"{a}-{b}"] = {"negative": sum(v < 0 for v in new.values()),
                                  "reported_negative": sum(v < 0 for v in old.values()),
                                  "sign_changes": sum((new[c] < 0) != (old[c] < 0) for c in cells)}
            table += [{"variant": key, "cell": c, "contrast": f"{a}-{b}", "difference": new[c], "reported": old[c]} for c in cells]
        variant.update({"hypotheses_same_sign_and_holm_decision": sum(same.values()), "per_hypothesis_same": same,
                        "condition_counts": counts,
                        "p_gm_shared_draw_share_mean": sum(shared.values()) / len(shared),
                        "robust_by_protocol_rule": all(same.values()) and counts["P-G-M"]["negative"] >= 95})
        summary["variants"][key] = variant
    original_shared = [condition((c, "ORIGINAL"))["p_gm_shared"] for c in ("V2-001", "V2-033")]
    summary["original_p_gm_shared_draw_share_two_cells"] = original_shared
    summary["wall_seconds"] = time.time() - start
    out.mkdir(exist_ok=True)
    with open(out / "CONDITION_CONTRASTS.csv", "w", newline="", encoding="utf-8") as h:
        writer = csv.DictWriter(h, fieldnames=list(table[0]))
        writer.writeheader()
        writer.writerows(table)
    (out / "RESULTS.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
    print("DONE", json.dumps({k: {x: v[x] for x in ("hypotheses_same_sign_and_holm_decision", "condition_counts",
                                                      "robust_by_protocol_rule", "p_gm_shared_draw_share_mean")}
                              for k, v in summary["variants"].items()}, indent=1))


if __name__ == "__main__":
    {"validate": validate, "run": run}[sys.argv[1]]()
