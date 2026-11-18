"""Read-only independent reconstruction and exploratory paired contrasts."""

from __future__ import annotations

import csv
import hashlib
import json
import math
from collections import defaultdict
from pathlib import Path

import numpy as np
from scipy.stats import t as student_t

from simulation_v2.experiment import load_manifest
from simulation_v2.preexecution_outcome_archive import _row_from_json
from simulation_v2.rng import RNG_VERSION, Streams
from simulation_v2.statistics import (
    HYPOTHESES, analyze, deserialize_bootstrap_plan, pair_rows, paired_interaction,
    replay_bootstrap_ci, unit_means, upper_unit_arrays, upper_unit_ids,
    validate_cell_binding, validate_condition_rows, validate_study_units,
)


HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
FINAL = REPO / "research_audit" / "simulation_v2_final"
RUN_ID = "2834b46361280021aa9aaa9d9827c752367b3d60cf4111b00b5d67c08eb3737e"
ARCHIVE = Path("artifacts/SimulationV2/runs") / RUN_ID / "research-study"
EXPECTED = {
    FINAL / "FROZEN_ANALYSIS_EVIDENCE.json": "3f18319557a46f934cd9066340455aa023a4965342841796353ab6c00f55934c",
    FINAL / "DESCRIPTIVE_98_CELL_POLICY_SUMMARY.csv": "48172013c5602a949ba040ad2c0ffc862b25d2d58565d73dda1e1b52bb2b8f3e",
    FINAL / "BOOTSTRAP_PLAN_E80.json": "b461208e809e25cbf6a8ab9d834e7dc0d881ee57aaf017715224282061c36391",
    FINAL / "BOOTSTRAP_PLAN_G20.json": "e9311b8bcc169eb0a8ca8ee2ece15c685f6fb6fc62c23af2bb68600478cc8685",
    REPO / "simulation_v2" / "statistics.py": "abc640c2e8fa9402b826e03321e923e4e41f7a2bbc1eb06b83d009c2ae737b65",
    REPO / "simulation_v2" / "preexecution_analysis_archive.py": "bb34c4edbe9a2321b5ee9326738e7d51207696870d42a62b6989f9623bc9bf99",
    ARCHIVE / "complete.json": "17dbe4c0376b9ea35a79ca03b3eb7eff10adc2daa28004fdbb6a50445c1835d0",
    ARCHIVE / "analysis.json": "9fbef8d0865448453a0fb7047ad2433926ae605b6e82fd35bd32145a9fd7b74e",
}


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def checked_json(path: Path, expected: str):
    data = path.read_bytes()
    if sha(data) != expected:
        raise RuntimeError(f"SHA256 drift: {path}")
    return json.loads(data)


def close(actual: float, expected: float, label: str) -> None:
    if not math.isclose(actual, expected, rel_tol=1e-11, abs_tol=1e-12):
        raise RuntimeError(f"statistical discrepancy {label}: {actual} != {expected}")


def write_csv(path: Path, rows: list[dict]) -> None:
    if path.exists():
        raise RuntimeError(f"derivative already exists: {path}")
    with path.open("x", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def contrast(values: dict, unit: str, plan) -> tuple[float, tuple[float, float], int, int]:
    units = upper_unit_arrays(values, unit)
    ids = upper_unit_ids(values, unit)
    if ids != plan.upper_unit_ids:
        raise RuntimeError("exploratory contrast lost frozen upper-unit alignment")
    if len(values) != 1501 or len(units) != (80 if unit == "E80" else 20):
        raise RuntimeError("exploratory contrast paired denominator changed")
    return (float(np.mean(unit_means(units))), replay_bootstrap_ci(units, plan),
            len(values), len(units))


def main() -> None:
    verified = {str(path): expected for path, expected in EXPECTED.items()}
    for path, expected in EXPECTED.items():
        if sha(path.read_bytes()) != expected:
            raise RuntimeError(f"input hash mismatch: {path}")
    evidence = checked_json(FINAL / "FROZEN_ANALYSIS_EVIDENCE.json", EXPECTED[FINAL / "FROZEN_ANALYSIS_EVIDENCE.json"])
    artifact = checked_json(ARCHIVE / "analysis.json", EXPECTED[ARCHIVE / "analysis.json"])
    marker = checked_json(ARCHIVE / "complete.json", EXPECTED[ARCHIVE / "complete.json"])
    if evidence["run_id"] != RUN_ID or artifact["run_id"] != RUN_ID or len(marker["record_sha256"]) != 7840:
        raise RuntimeError("run identity or completed schedule differs")
    manifest = load_manifest()
    wanted = {(h.environment, h.graph_mode, h.budget) for h in HYPOTHESES}
    wanted.update({("B_WEAK", "PARTIAL_HIGH9", budget) for budget in (5, 10)})
    cell_ids = {}
    for cell in manifest["cells"]:
        key = (cell["environment"], cell["graphMode"], cell["budget"])
        if key in wanted and cell["block"] == "core" and cell["sensitivity"] is None:
            if key in cell_ids:
                raise RuntimeError("duplicate focused cell")
            cell_ids[key] = cell["cellId"]
    if set(cell_ids) != wanted:
        raise RuntimeError("focused cell coverage differs")

    rows_by_cell = {}
    for key, cell_id in sorted(cell_ids.items()):
        rows = []
        for graph in range(1, 21):
            for rep in range(1, 5):
                chunk_id = f"{cell_id}--g{graph:02}--r{rep:02}"
                path = ARCHIVE / "chunks" / f"{chunk_id}.json"
                wrapper = checked_json(path, marker["record_sha256"][chunk_id])
                if wrapper["chunk_id"] != chunk_id or wrapper["payload"]["cell_id"] != cell_id:
                    raise RuntimeError(f"checkpoint identity mismatch: {chunk_id}")
                rows.extend(_row_from_json(value) for value in wrapper["payload"]["rows"])
        if len(rows) != 11200:
            raise RuntimeError(f"incomplete focused cell: {cell_id}")
        rows_by_cell[key] = tuple(rows)
        print("FOCUSED_CELL_RELOADED", cell_id, flush=True)

    streams = Streams(20261014)
    plans = {}
    for unit in ("E80", "G20"):
        plan = deserialize_bootstrap_plan((FINAL / f"BOOTSTRAP_PLAN_{unit}.json").read_text(encoding="utf-8"))
        if (len(plan.draws) != 4000 or plan.implementation_version != RNG_VERSION
                or plan.analysis_seed != streams.child_seed("statistical_bootstrap", "paired", unit)):
            raise RuntimeError(f"frozen {unit} plan identity differs")
        plans[unit] = plan

    qa_rows = []
    paired_by_h = {}
    paired_ids = None
    raw_p = {}
    for h in HYPOTHESES:
        rows = rows_by_cell[(h.environment, h.graph_mode, h.budget)]
        validate_cell_binding(rows, h)
        validate_condition_rows(rows, h)
        paired = pair_rows(rows, h.first, h.second)
        if paired_ids is None:
            paired_ids = set(paired)
        elif set(paired) != paired_ids:
            raise RuntimeError("H family learner IDs differ across conditions/budgets")
        paired_by_h[h.id] = paired
        units = upper_unit_arrays(paired, h.unit)
        ids = upper_unit_ids(paired, h.unit)
        validate_study_units(units, h.unit)
        plan = plans[h.unit]
        result = analyze(units, streams, ("paired", h.unit), 4000, plan, ids)
        recorded = evidence["hypotheses"][h.id]
        for name, value in (("effect", result.effect), ("raw_p", result.raw_p),
                            ("t_statistic", result.t_statistic), ("df", result.df)):
            close(value, recorded[name], f"{h.id}.{name}")
        for index, value in enumerate(result.ci95):
            close(value, recorded["ci95"][index], f"{h.id}.ci95[{index}]")
        for index, value in enumerate(result.bonferroni_ci):
            close(value, recorded["bonferroni_ci"][index], f"{h.id}.bonferroni[{index}]")
        if len(paired) != recorded["eligible_pairs"] or len(paired) != 1501:
            raise RuntimeError(f"{h.id}: wrong eligible paired denominator")
        # Separate arithmetic check of the frozen analytical t tail, not a bootstrap tail count.
        means = np.asarray(unit_means(units))
        effect = float(means.mean())
        se = float(means.std(ddof=1)) / math.sqrt(len(means))
        t_stat = effect / se
        p_analytic = float(2 * student_t.sf(abs(t_stat), df=len(means) - 1))
        close(p_analytic, recorded["raw_p"], f"{h.id}.independent_t_tail")
        raw_p[h.id] = p_analytic
        qa_rows.append({"hypothesis": h.id, "environment": h.environment, "graph_mode": h.graph_mode,
                        "budget": h.budget, "contrast": f"{h.first}-{h.second}", "unit": h.unit,
                        "eligible_pairs": len(paired), "upper_units": len(units), "df": result.df,
                        "effect": result.effect, "t_statistic": result.t_statistic,
                        "raw_p_analytic_t": p_analytic, "bootstrap_ci95_low": result.ci95[0],
                        "bootstrap_ci95_high": result.ci95[1],
                        "bonferroni_ci_low": result.bonferroni_ci[0],
                        "bonferroni_ci_high": result.bonferroni_ci[1]})
        print("H_REPRODUCED", h.id, flush=True)

    running = 0.0
    adjusted = {}
    for index, h_id in enumerate(sorted(raw_p, key=lambda h: (raw_p[h], h))):
        running = max(running, (16 - index) * raw_p[h_id])
        adjusted[h_id] = min(1.0, running)
    for row in qa_rows:
        h_id = row["hypothesis"]
        close(adjusted[h_id], evidence["hypotheses"][h_id]["holm_p"], f"{h_id}.Holm")
        row["holm_p"] = adjusted[h_id]

    interaction_rows = []
    p_vs_b1_rows = []
    for environment, mode in (("A0", "NONE"), ("B_WEAK", "EXACT"),
                              ("B_STRONG", "EXACT"), ("B_STRONG", "PARTIAL_HIGH9")):
        unit = "G20" if mode == "PARTIAL_HIGH9" else "E80"
        for first, second in (("B3", "B1"), ("P", "B3")):
            h5 = next(h for h in HYPOTHESES if (h.environment, h.graph_mode, h.budget, h.first, h.second)
                      == (environment, mode, 5, first, second))
            h10 = next(h for h in HYPOTHESES if (h.environment, h.graph_mode, h.budget, h.first, h.second)
                       == (environment, mode, 10, first, second))
            values = paired_interaction(paired_by_h[h10.id], paired_by_h[h5.id])
            effect, ci, count, upper = contrast(values, unit, plans[unit])
            close(effect, evidence["hypotheses"][h10.id]["effect"] - evidence["hypotheses"][h5.id]["effect"],
                  f"budget_interaction.{environment}.{mode}.{first}-{second}")
            interaction_rows.append({"environment": environment, "graph_mode": mode,
                                     "contrast": f"{first}-{second}", "unit": unit,
                                     "b5_effect": evidence["hypotheses"][h5.id]["effect"],
                                     "b10_effect": evidence["hypotheses"][h10.id]["effect"],
                                     "interaction_b10_minus_b5": effect,
                                     "descriptive_ci95_low": ci[0], "descriptive_ci95_high": ci[1],
                                     "eligible_paired_learners": count, "upper_units": upper,
                                     "status": "POST_HOC_EXPLORATORY"})
        for budget in (5, 10):
            values = pair_rows(rows_by_cell[(environment, mode, budget)], "P", "B1")
            effect, ci, count, upper = contrast(values, unit, plans[unit])
            p_vs_b1_rows.append({"environment": environment, "graph_mode": mode, "budget": budget,
                                 "unit": unit, "effect_P_minus_B1": effect,
                                 "descriptive_ci95_low": ci[0], "descriptive_ci95_high": ci[1],
                                 "eligible_paired_learners": count, "upper_units": upper,
                                 "status": "POST_HOC_EXPLORATORY_NO_P_VALUE"})

    # These cross-condition interactions use paired learner identities and the same frozen plan.
    cross_rows = []
    for budget in (5, 10):
        for first, second in (("B3", "B1"), ("P", "B3")):
            def paired(env, mode):
                h = next(h for h in HYPOTHESES if (h.environment, h.graph_mode, h.budget, h.first, h.second)
                         == (env, mode, budget, first, second))
                return paired_by_h[h.id]
            for label, high, low, unit in (
                ("B_WEAK_EXACT-minus-A0", ("B_WEAK", "EXACT"), ("A0", "NONE"), "E80"),
                ("B_STRONG_EXACT-minus-B_WEAK_EXACT", ("B_STRONG", "EXACT"), ("B_WEAK", "EXACT"), "E80"),
                ("B_STRONG_PARTIAL_HIGH9-minus-EXACT", ("B_STRONG", "PARTIAL_HIGH9"),
                 ("B_STRONG", "EXACT"), "G20"),
            ):
                values = paired_interaction(paired(*high), paired(*low))
                effect, ci, count, upper = contrast(values, unit, plans[unit])
                cross_rows.append({"comparison": label, "budget": budget,
                                   "policy_contrast": f"{first}-{second}", "unit": unit,
                                   "difference_of_policy_effects": effect,
                                   "descriptive_ci95_low": ci[0], "descriptive_ci95_high": ci[1],
                                   "eligible_paired_learners": count, "upper_units": upper,
                                   "status": "POST_HOC_EXPLORATORY"})

    write_csv(HERE / "H01_H16_REPRODUCTION.csv", qa_rows)
    write_csv(HERE / "BUDGET_INTERACTIONS.csv", interaction_rows)
    write_csv(HERE / "P_VS_B1_EXPLORATORY.csv", p_vs_b1_rows)
    write_csv(HERE / "CROSS_CONDITION_INTERACTIONS.csv", cross_rows)
    input_record = {"run_id": RUN_ID, "input_sha256": verified, "master_seed": 20261014,
                    "bootstrap_draws": 4000, "eligible_pairs_each_H": 1501,
                    "H_reproduced": 16, "Holm_family": 16, "status": "STATISTICAL_QA_PASS"}
    (HERE / "INPUT_AND_QA_BINDING.json").write_text(json.dumps(input_record, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print("STATISTICAL_QA_PASS", flush=True)


if __name__ == "__main__":
    main()
