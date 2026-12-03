"""Regenerate the main simulation results from source and compare them with the recorded files.

It first reruns the controlled 100-profile path study (RQ2, a few seconds) and, when the derived
ASSISTments file is present (rq1/README.md), refits the four classical models of Table 6. For the simulation,
the learners, paths and transitions are produced by the unchanged frozen functions
(`draw_input_for_cell`, `prepare_supplied_vectors`) at master seed 20261014, the seed of the
reported 98-condition run. Nothing is read from the excluded checkpoint archives, and no
recorded file is written.

    python -B reproduce_main_results.py                 # 8 conditions behind H01-H16 and 2 exploratory conditions (Tables 8 and S6)
    python -B reproduce_main_results.py --cells all     # all 98 conditions, adds the 97/98 count (Table 10)
    python -B reproduce_main_results.py --cells V2-001  # any comma-separated condition IDs

Exit status 0 means every compared value agrees within the tolerance.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import sys
import tempfile
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from simulation_v2.contracts import OutcomeRecord  # noqa: E402
from simulation_v2.preexecution_outcome_archive import FrozenOutcomeArchive, _factors  # noqa: E402
from simulation_v2.preexecution_producer import draw_input_for_cell, prepare_supplied_vectors  # noqa: E402
from simulation_v2.rng import Streams  # noqa: E402
from simulation_v2.statistics import HYPOTHESES, confirmatory_results, exploratory_results  # noqa: E402

FINAL = ROOT / "research_audit/simulation_v2_final"
TOL = 1e-12


def close(a: float, b: float) -> bool:
    return abs(a - b) <= TOL * max(1.0, abs(a), abs(b))


def condition_rows(cell_id: str) -> tuple[OutcomeRecord, ...]:
    """All 80 checkpoints x 20 learners x 7 policies of one condition, in memory."""
    with tempfile.TemporaryDirectory() as directory:
        archive = FrozenOutcomeArchive(Path(directory))  # read-only use: frozen manifest and graph draws
        cell = archive.cells[cell_id]
        streams = Streams(archive.binding["master_seed"])
        rows = []
        for draw in range(1, 21):
            environment = archive._environment_graph(cell, draw)
            for rep in range(1, 5):
                supplied = tuple(draw_input_for_cell(cell, archive.decision_graph.nodes, streams, draw, rep, learner)
                                 for learner in range(1, 21))
                vectors = prepare_supplied_vectors(archive, cell_id, draw, rep, supplied,
                                                   archive.decision_graph, environment)
                for vector in vectors:
                    for result in vector.results:
                        outcome = result.outcome
                        rows.append(OutcomeRecord(
                            cell_id, draw, rep, vector.learner_id, result.policy, cell["budget"],
                            outcome.primary, outcome.primary_reason, outcome.actual_actions,
                            outcome.true_weak_count, vector.estimated_weak_count, _factors(cell)))
        return tuple(rows)


def policy_means(rows) -> dict[str, float]:
    sums, counts = {}, {}
    for row in rows:
        if row.primary is not None:
            sums[row.policy] = sums.get(row.policy, 0.0) + row.primary
            counts[row.policy] = counts.get(row.policy, 0) + 1
    return {policy: sums[policy] / counts[policy] for policy in sums}


def analysis_cells(manifest_cells) -> dict[tuple[str, str, int], str]:
    wanted = {(h.environment, h.graph_mode, h.budget) for h in HYPOTHESES}
    wanted |= {("B_WEAK", "PARTIAL_HIGH9", budget) for budget in (5, 10)}
    return {(c["environment"], c["graphMode"], c["budget"]): c["cellId"] for c in manifest_cells
            if c["block"] == "core" and c["sensitivity"] is None
            and (c["environment"], c["graphMode"], c["budget"]) in wanted}


RQ2_FILES = ("execution_summary.json", "path_traces.jsonl", "student_paths.jsonl", "paired_comparisons.csv")
# The public copy of the question-concept mapping differs from the original only in one redacted
# machine path ("packPath"), so its file hash differs; the runner checks the original hash.
RQ2_REDACTED_INSTRUMENT_SHA256 = "0e2a3880a8bb3b8190304282fa1c2b23bd9a5b5edb8cd60c7677b062aed0d577"


def rq2_checks() -> list[tuple[str, bool]]:
    """Rerun the controlled 100-profile path study and compare its outputs byte for byte."""
    import contextlib
    import io
    import research_plan.final_experiments.rq2_synthetic_v2_execution as rq2
    rq2.INSTRUMENT_SHA256 = RQ2_REDACTED_INSTRUMENT_SHA256
    recorded = ROOT / "final_research/rq2_synthetic_v2/execution"
    with tempfile.TemporaryDirectory() as directory:
        with contextlib.redirect_stdout(io.StringIO()):
            summary = rq2.run_execution(ROOT, Path(directory) / "out")
        same = [(f"RQ2 {name} identical", (Path(directory) / "out" / name).read_bytes() == (recorded / name).read_bytes())
                for name in RQ2_FILES]
    metrics = summary["method_metrics"]
    print(f"RQ2: reversed prerequisite pairs per profile B1 {metrics['B1']['mean_prerequisite_violation_count']}, "
          f"B3 {metrics['B3']['mean_prerequisite_violation_count']}, P {metrics['P']['mean_prerequisite_violation_count']}; "
          f"Priority changes the B3 order in {summary['method_distinguishability']['priority_changed_path_count']} of 100 "
          "profiles (manuscript: 5.37, 0, 0, 86).", flush=True)
    return same + [("RQ2 values 5.37/0/0/86", (metrics["B1"]["mean_prerequisite_violation_count"], metrics["B3"][
        "mean_prerequisite_violation_count"], metrics["P"]["mean_prerequisite_violation_count"],
        summary["method_distinguishability"]["priority_changed_path_count"]) == (5.37, 0.0, 0.0, 86))]


RQ1_DATA = ROOT / "research_plan/assistments/derived/candidate_kt_dataset.csv"
RQ1_DATA_SHA256 = "0f5314ef183a7fe480f9d6f577c6a1261c48f7215827ba6388b2b0fcdb944502"
RQ1_TOL = 1e-4  # README: a newer SciPy moves PFA metrics by at most 6.3e-5


def rq1_checks() -> list[dict]:
    """Refit the four classical models (Table 6) on train/validation and score the test split once.

    Uses the orchestrator's own loading, fitting and scoring functions; only its one-shot run gate
    (bound to the original machine's protocol files) is not used. Needs the derived ASSISTments file.
    """
    import hashlib
    from research_plan.final_experiments import rq1_orchestrator as o
    from research_plan.final_experiments.rq1_evaluation import aggregate_model_metrics
    if hashlib.sha256(RQ1_DATA.read_bytes()).hexdigest() != RQ1_DATA_SHA256:
        raise SystemExit("derived ASSISTments file differs from the expected SHA-256; see rq1/README.md")
    frames = o.load_rq1_splits(RQ1_DATA, allowed_splits=frozenset({"train", "validation"}))
    pfa, bkt = o._fit_train_validation(frames["train"], frames["validation"],
                                       pfa_config=o.FINAL_PFA_CONFIG, bkt_config=o.FINAL_BKT_CONFIG)
    test = o.load_rq1_splits(RQ1_DATA, allowed_splits=frozenset({"test"}))["test"]
    predictions = test[["student_id", "skill_id", "interaction_order", "correct"]].rename(columns={"correct": "actual"}).copy()
    predictions["global_prior"], predictions["skill_prior"] = o._baseline_predictions(frames["train"], test)
    predictions["pfa_probability"] = pfa.model.predict(test)
    predictions["bkt_probability"] = bkt.predict(test)
    ours = aggregate_model_metrics(predictions)
    with open(ROOT / "final_research/rq1/final_run/model_metrics.csv", newline="", encoding="utf-8") as handle:
        recorded = {(r["scope"], r["model"]): r for r in csv.DictReader(handle)}
    checks = []
    for _, row in ours[ours["scope"] == "overall_interaction"].iterrows():
        for metric in ("auc", "log_loss", "brier", "rmse", "accuracy"):
            value, old = float(row[metric]), float(recorded[(row["scope"], row["model"])][metric])
            checks.append({"check": f"RQ1 {row['model']} {metric}", "regenerated": value, "recorded": old,
                           "agree": abs(value - old) <= RQ1_TOL})
    bkt_auc = float(ours[(ours["scope"] == "overall_interaction") & (ours["model"] == "bkt_probability")]["auc"].iloc[0])
    print(f"RQ1: refitted BKT test AUC {bkt_auc:.4f} (manuscript: 0.7003).", flush=True)
    return checks


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--cells", default="hypotheses", help="'hypotheses' (default), 'all', or comma-separated IDs")
    parser.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2) - 1))
    parser.add_argument("--report", type=Path, help="optional JSON report path")
    args = parser.parse_args()

    with tempfile.TemporaryDirectory() as directory:
        manifest_cells = FrozenOutcomeArchive(Path(directory)).manifest["cells"]
    by_key = analysis_cells(manifest_cells)
    if args.cells == "hypotheses":
        selected = sorted(by_key.values())
    elif args.cells == "all":
        selected = [c["cellId"] for c in manifest_cells]
    else:
        selected = args.cells.split(",")

    start = time.time()
    print(f"Regenerating {len(selected)} condition(s) with {args.workers} worker(s).", flush=True)
    rows = {}
    with ProcessPoolExecutor(args.workers) as pool:
        for cell_id, result in zip(selected, pool.map(condition_rows, selected)):
            rows[cell_id] = result
            print(f"  {cell_id}: {len(result)} outcome rows ({time.time() - start:.0f} s)", flush=True)

    checks, failures = [], 0
    for name, ok in rq2_checks():
        failures += not ok
        checks.append({"check": name, "agree": ok})
    if RQ1_DATA.is_file():
        rq1 = rq1_checks()
        failures += sum(not item["agree"] for item in rq1)
        checks += rq1
    else:
        print(f"RQ1 skipped: {RQ1_DATA.relative_to(ROOT)} not found (derive it as in rq1/README.md).", flush=True)

    def check(name: str, ours: float, recorded: float) -> None:
        nonlocal failures
        ok = close(ours, recorded)
        failures += not ok
        checks.append({"check": name, "regenerated": ours, "recorded": recorded, "agree": ok})

    # Per-condition, per-policy mean primary outcome (DESCRIPTIVE_98_CELL_POLICY_SUMMARY.csv).
    with open(FINAL / "DESCRIPTIVE_98_CELL_POLICY_SUMMARY.csv", newline="", encoding="utf-8") as handle:
        recorded_means = {(r["cell_id"], r["policy"]): float(r["mean_primary_available"]) for r in csv.DictReader(handle)}
    means = {cell_id: policy_means(result) for cell_id, result in rows.items()}
    for cell_id, values in means.items():
        for policy, value in sorted(values.items()):
            check(f"mean {cell_id} {policy}", value, recorded_means[(cell_id, policy)])

    # H01-H16 and the exploratory classes (FROZEN_ANALYSIS_EVIDENCE.json; manuscript Tables 8 and S6).
    if set(by_key.values()) <= set(rows):
        evidence = json.loads((FINAL / "FROZEN_ANALYSIS_EVIDENCE.json").read_bytes())
        by_condition = {key: rows[cell_id] for key, cell_id in by_key.items()}
        streams = Streams(20261014)
        results, holm = confirmatory_results(by_condition, streams, draws=4000)
        for h in HYPOTHESES:
            recorded = evidence["hypotheses"][h.id]
            check(f"{h.id} effect", results[h.id].effect, recorded["effect"])
            check(f"{h.id} CI low", results[h.id].ci95[0], recorded["ci95"][0])
            check(f"{h.id} CI high", results[h.id].ci95[1], recorded["ci95"][1])
            check(f"{h.id} Holm p", holm[h.id], recorded["holm_p"])
        for name, value in exploratory_results(by_condition, streams, draws=4000).items():
            check(f"exploratory {name} effect", value.effect, evidence["exploratory"][name]["effect"])

    # P minus G-M over the full grid (Table 12, Supplementary S1; 97 of 98 negative), from the recorded policy means.
    if len(rows) == len(manifest_cells):
        negative = 0
        for cell_id, values in means.items():
            diff = values["P"] - values["G-M"]
            negative += diff < 0
            check(f"P-G-M {cell_id}", diff, recorded_means[(cell_id, "P")] - recorded_means[(cell_id, "G-M")])
        print(f"P - G-M negative in {negative} of {len(means)} conditions (manuscript: 97 of 98).")
        failures += negative != 97

    print(f"{len(checks) - failures} of {len(checks)} compared values agree within {TOL:g} "
          f"(relative); {time.time() - start:.0f} s.")
    for item in checks:
        if not item["agree"]:
            print("  DIFFERS:", item)
    if args.report:
        args.report.write_text(json.dumps({"cells": selected, "tolerance": TOL, "failures": failures,
                                           "checks": checks}, indent=1), encoding="utf-8")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
