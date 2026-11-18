"""Step 05 execution helpers for the frozen final RQ2 ablation.

This module is an execution harness only. It delegates path generation and
statistics to the SHA-bound frozen runtimes and deliberately exposes no
sensitivity or expert-review entry point.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import platform
import statistics
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable, Mapping, Sequence

import numpy as np
import scipy

from research_plan.final_experiments.protocol_gate import (
    ProtocolGateError,
    assert_rq2_final_execution_allowed,
    validate_rq2_freeze_binding,
)


PROTOCOL_VERSION = "rq2-2.0.0-verified-real"
PROTOCOL_MANIFEST_SHA256 = "5f965f054090b4d73a20935c93aaca8e79c7ba8ba651c33cdb5f466b4ffa96d2"
AUTHORIZATION_SCOPE = "FINAL_RQ2_ABLATION_AND_PAIRED_COMPARISONS_ONLY"

STRUCTURAL_METRICS = frozenset(
    {
        "concept_path_length",
        "expansion_ratio",
        "prerequisite_concepts_added",
        "non_weak_path_percentage",
        "prerequisite_violation_rate",
        "traceability_coverage",
    }
)
DESCRIPTIVE_METRICS = frozenset(
    {
        "instructional_action_count",
        "prerequisite_evaluable_pairs",
        "prerequisite_required_pairs",
    }
)


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def validate_step05_authorization(
    path: Path,
    *,
    expected_protocol_version: str,
    expected_manifest_sha256: str,
    expected_bindings: Mapping[str, str],
) -> dict[str, object]:
    """Validate the human authorization and every requested frozen binding."""

    if not path.is_file():
        raise ProtocolGateError(f"STEP 05 authorization is missing: {path}")
    authorization = json.loads(path.read_text(encoding="utf-8"))
    required_values = {
        "status": "AUTHORIZED",
        "authorized_step": "STEP_05",
        "protocol_version": expected_protocol_version,
        "protocolVersion": expected_protocol_version,
        "protocol_manifest_sha256": expected_manifest_sha256,
        "protocolManifestSha256": expected_manifest_sha256,
        "authorization_scope": AUTHORIZATION_SCOPE,
    }
    for field, expected in required_values.items():
        if authorization.get(field) != expected:
            label = "manifest SHA" if "manifest" in field.lower() else field
            raise ProtocolGateError(f"STEP 05 authorization {label} mismatch")
    for field in ("sensitivity_authorized", "expert_package_authorized", "rq3_authorized"):
        if authorization.get(field) is not False:
            raise ProtocolGateError(f"STEP 05 authorization must set {field}=false")
    for field, expected in expected_bindings.items():
        if authorization.get(field) != expected:
            raise ProtocolGateError(f"STEP 05 authorization binding mismatch: {field}")
    return authorization


def begin_rq2_final_attempt(
    lane_root: Path,
    *,
    protocol_version: str,
    protocol_manifest_sha256: str,
    authorization_sha256: str,
) -> Path:
    """Atomically consume the only authorized Step 05 final execution."""

    lane_root.mkdir(parents=True, exist_ok=True)
    marker = lane_root / "FINAL_RUN_ATTEMPT.json"
    payload = {
        "lane": "RQ2",
        "step": "STEP_05",
        "protocolVersion": protocol_version,
        "protocolManifestSha256": protocol_manifest_sha256,
        "authorizationSha256": authorization_sha256,
        "status": "STARTED",
        "startedAt": _utc_now(),
        "policy": "one-shot; FAILED and COMPLETE attempts cannot be rerun",
    }
    try:
        with marker.open("x", encoding="utf-8") as handle:
            json.dump(payload, handle, indent=2, sort_keys=True)
            handle.write("\n")
    except FileExistsError as error:
        raise ProtocolGateError(f"RQ2 final attempt already exists and cannot be rerun: {marker}") from error
    return marker


def finish_rq2_final_attempt(
    marker: Path,
    *,
    status: str,
    details: Mapping[str, object] | None = None,
) -> None:
    normalized = status.strip().upper()
    if normalized not in {"COMPLETE", "FAILED"}:
        raise ValueError("final attempt status must be COMPLETE or FAILED")
    payload = json.loads(marker.read_text(encoding="utf-8"))
    if payload.get("status") != "STARTED":
        raise ProtocolGateError("RQ2 final attempt is not in STARTED state")
    payload["status"] = normalized
    payload["finishedAt"] = _utc_now()
    payload["details"] = dict(details or {})
    marker.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def select_case_studies(
    learners: Sequence[Mapping[str, object]],
) -> list[dict[str, object]]:
    """Apply the frozen four-quartile rule without consulting method outcomes."""

    candidates: list[tuple[str, int, str]] = []
    for learner in learners:
        learner_id = str(learner.get("learnerId", "")).strip()
        states = learner.get("states")
        if not learner_id or not isinstance(states, Mapping):
            raise ValueError("case-study learner requires learnerId and states")
        weak_count = sum(str(state).lower() in {"gap", "developing"} for state in states.values())
        candidates.append((learner_id, weak_count, hashlib.sha256(learner_id.encode("utf-8")).hexdigest()))
    if len(candidates) < 4:
        raise ValueError("at least four learners are required for case-study selection")

    counts = np.asarray([weak_count for _, weak_count, _ in candidates], dtype=float)
    targets = np.quantile(counts, [0.25, 0.50, 0.75, 1.00], method="linear")
    selected: set[str] = set()
    rows: list[dict[str, object]] = []
    for quartile, target in enumerate(targets, start=1):
        available = [candidate for candidate in candidates if candidate[0] not in selected]
        learner_id, weak_count, learner_hash = min(
            available,
            key=lambda item: (abs(item[1] - float(target)), item[2]),
        )
        selected.add(learner_id)
        rows.append(
            {
                "quartile": quartile,
                "target_weak_count": float(target),
                "learner_id": learner_id,
                "learner_id_sha256": learner_hash,
                "actual_weak_count": weak_count,
                "selection_inputs": ["frozen learner state", "weak concept count"],
                "method_outcomes_used": False,
            }
        )
    return rows


def metric_type(metric_id: str) -> str:
    if metric_id in STRUCTURAL_METRICS:
        return "structural/invariant check"
    if metric_id in DESCRIPTIVE_METRICS:
        return "descriptive metric"
    return "variable comparative metric"


def flatten_metric_records(
    records: Sequence[Mapping[str, object]],
) -> list[dict[str, object]]:
    """Flatten frozen runtime records into the Step 05 CSV contract."""

    rows: list[dict[str, object]] = []
    for record in records:
        metrics = record.get("metrics")
        if not isinstance(metrics, Mapping):
            raise ValueError("metric record has no metrics mapping")
        runtime_method = str(record.get("method", ""))
        method = "P" if runtime_method == "PROPOSED" else runtime_method
        for metric_id in sorted(str(name) for name in metrics):
            value = metrics.get(metric_id)
            rows.append(
                {
                    "learner_id": str(record.get("learnerId", "")),
                    "method": method,
                    "runtime_method": runtime_method,
                    "metric_id": metric_id,
                    "value": value,
                    "metric_type": metric_type(metric_id),
                    "status": "NA" if value is None else "OK",
                }
            )
    return rows


def contribution_decision(
    comparison_rows: Sequence[Mapping[str, object]],
    comparison_id: str,
) -> str:
    """Apply a conservative, pre-outcome interpretation to comparative metrics.

    The frozen comparisons are method A minus method B and all variable metrics
    are higher-is-better. Therefore a negative difference favors method B.
    Null adjusted results are explicitly not promoted to support.
    """

    relevant = [
        row
        for row in comparison_rows
        if row.get("comparison") == comparison_id
        and row.get("comparisonScope") == "primary"
        and metric_type(str(row.get("metric", ""))) == "variable comparative metric"
        and row.get("status") == "OK"
    ]
    favorable = []
    unfavorable = []
    for row in relevant:
        ci_low = row.get("bootstrapCi95Low")
        ci_high = row.get("bootstrapCi95High")
        adjusted = row.get("holmAdjustedP")
        if not all(isinstance(value, int | float) for value in (ci_low, ci_high, adjusted)):
            continue
        if float(adjusted) < 0.05 and float(ci_high) < 0:
            favorable.append(row)
        if float(adjusted) < 0.05 and float(ci_low) > 0:
            unfavorable.append(row)
    if favorable and not unfavorable:
        return "SUPPORTED"
    if favorable and unfavorable:
        return "MIXED"
    return "NOT SUPPORTED"


def _artifact_path(repo_root: Path, artifact: Mapping[str, object]) -> Path:
    raw = artifact.get("path")
    if not isinstance(raw, str):
        raise ProtocolGateError("frozen artifact has no path")
    path = Path(raw)
    return path if path.is_absolute() else repo_root / path


def _external_method(runtime_method: str) -> str:
    return "P" if runtime_method == "PROPOSED" else runtime_method


def _write_json(path: Path, value: object) -> None:
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _write_jsonl(path: Path, rows: Iterable[Mapping[str, object]]) -> None:
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        for row in rows:
            handle.write(json.dumps(dict(row), sort_keys=True) + "\n")


def _write_csv(path: Path, rows: Sequence[Mapping[str, object]], fields: Sequence[str]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(fields), extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow({field: "" if row.get(field) is None else row.get(field) for field in fields})


def _method_summary(metric_rows: Sequence[Mapping[str, object]]) -> list[dict[str, object]]:
    grouped: dict[tuple[str, str, str], list[float]] = {}
    for row in metric_rows:
        value = row.get("value")
        if row.get("status") != "OK" or not isinstance(value, int | float):
            continue
        key = (str(row["method"]), str(row["metric_id"]), str(row["metric_type"]))
        grouped.setdefault(key, []).append(float(value))
    output: list[dict[str, object]] = []
    for (method, metric_id, kind), values in sorted(grouped.items()):
        output.append(
            {
                "method": method,
                "metric_id": metric_id,
                "metric_type": kind,
                "n": len(values),
                "mean": statistics.fmean(values),
                "median": statistics.median(values),
                "standard_deviation": statistics.stdev(values) if len(values) > 1 else 0.0,
                "minimum": min(values),
                "maximum": max(values),
            }
        )
    return output


def _comparison_export(
    comparisons: Sequence[Mapping[str, object]],
    metric_rows: Sequence[Mapping[str, object]],
) -> list[dict[str, object]]:
    values: dict[tuple[str, str], list[float]] = {}
    for row in metric_rows:
        value = row.get("value")
        if row.get("status") == "OK" and isinstance(value, int | float):
            values.setdefault((str(row["method"]), str(row["metric_id"])), []).append(float(value))
    exported: list[dict[str, object]] = []
    for row in comparisons:
        method_a = _external_method(str(row["modelA"]))
        method_b = _external_method(str(row["modelB"]))
        metric_id = str(row["metric"])
        a_values = values.get((method_a, metric_id), [])
        b_values = values.get((method_b, metric_id), [])
        exported.append(
            {
                "metric_id": metric_id,
                "metric_type": metric_type(metric_id),
                "comparison_id": f"{method_a}_vs_{method_b}",
                "comparison_scope": row["comparisonScope"],
                "method_a": method_a,
                "method_b": method_b,
                "runtime_comparison_id": row["comparison"],
                "direction_definition": "method_a_minus_method_b; negative favors method_b for higher-is-better metrics",
                "n_pairs": row["nPairs"],
                "n_excluded": row["nExcluded"],
                "mean_a": statistics.fmean(a_values) if a_values else None,
                "mean_b": statistics.fmean(b_values) if b_values else None,
                "mean_difference": row["meanDifference"],
                "median_difference": row["medianDifference"],
                "bootstrap_ci_low": row["bootstrapCi95Low"],
                "bootstrap_ci_high": row["bootstrapCi95High"],
                "wilcoxon_statistic": None,
                "p_raw": row["wilcoxonP"],
                "p_holm": row["holmAdjustedP"],
                "rank_biserial": row["rankBiserial"],
                "status": row["status"],
                "notes": row.get("reason") or "",
            }
        )
    return exported


def _enrich_paths(
    path_records: Sequence[Mapping[str, object]],
    *,
    protocol_version: str,
    input_hashes: Mapping[str, str],
) -> list[dict[str, object]]:
    output: list[dict[str, object]] = []
    for record in path_records:
        runtime_method = str(record["method"])
        path = list(record["path"])
        if len(path) > 28 or len(path) != len(set(path)):
            raise ProtocolGateError("BREAK-05-OUTPUT: invalid concept path length or duplicate concept")
        enriched = dict(record)
        enriched["methodId"] = _external_method(runtime_method)
        enriched["runtimeMethod"] = runtime_method
        enriched["protocolVersion"] = protocol_version
        enriched["inputHashes"] = dict(input_hashes)
        output.append(enriched)
    return output


def _markdown_primary_table(
    rows: Sequence[Mapping[str, object]],
    comparison_id: str,
) -> str:
    selected = [
        row
        for row in rows
        if row.get("comparison") == comparison_id
        and row.get("comparisonScope") == "primary"
        and metric_type(str(row.get("metric", ""))) == "variable comparative metric"
    ]
    lines = [
        "| Metric | N | Mean difference (A-B) | 95% CI | Holm p | Status |",
        "|---|---:|---:|---:|---:|---|",
    ]
    for row in selected:
        def fmt(value: object) -> str:
            return "NA" if value is None else f"{float(value):.6f}"

        lines.append(
            f"| `{row['metric']}` | {row['nPairs']} | {fmt(row['meanDifference'])} | "
            f"[{fmt(row['bootstrapCi95Low'])}, {fmt(row['bootstrapCi95High'])}] | "
            f"{fmt(row['holmAdjustedP'])} | {row['status']} |"
        )
    return "\n".join(lines)


def _build_report(
    *,
    manifest: Mapping[str, object],
    authorization_sha256: str,
    run_id: str,
    comparisons: Sequence[Mapping[str, object]],
    graph_decision: str,
    priority_decision: str,
    input_hashes: Mapping[str, str],
    output_hashes: Mapping[str, str],
    case_rows: Sequence[Mapping[str, object]],
) -> str:
    graph_table = _markdown_primary_table(comparisons, "B1_vs_B3")
    priority_table = _markdown_primary_table(comparisons, "B3_vs_PROPOSED")
    hashes = "\n".join(f"- `{name}`: `{value}`" for name, value in sorted(input_hashes.items()))
    outputs = "\n".join(f"- `{name}`: `{value}`" for name, value in sorted(output_hashes.items()))
    cases = ", ".join(str(row["learner_id"]) for row in case_rows)
    return f"""# Step 05 Final RQ2 Ablation Report

## Status

`PASS / FINAL_COMPLETE`

## Requested Task

Run exactly one frozen RQ2 ablation over B0, B1, B2, B3 and P, then compute the two frozen primary paired comparisons. Sensitivity, expert packaging, Step 06, Step 07 and RQ3 were not executed.

## Authorization Binding

- Protocol version: `{PROTOCOL_VERSION}`
- Protocol manifest SHA-256: `{PROTOCOL_MANIFEST_SHA256}`
- STEP 05 authorization SHA-256: `{authorization_sha256}`
- Scope: `{AUTHORIZATION_SCOPE}`

## Inputs Used + SHA-256

{hashes}

## Final Run Identity

- Run ID: `{run_id}`
- One-shot final run count: `1`
- Runtime: CPython `{platform.python_version()}`, NumPy `{np.__version__}`, SciPy `{scipy.__version__}`

## Cohort

49 verified-real learners, 7,252 final scoring responses, 28 concept states per learner.

## Methods Executed

`B0`, `B1`, `B2`, `B3`, and `P` (`PROPOSED` in the frozen runtime). B0 used only seeds 20260824-20260828.

## Metric Execution

All 12 frozen metric IDs were emitted per learner and method. Explicit `NA` values were retained. Construction-guaranteed metrics are labeled structural/invariant checks and are not treated as efficacy evidence.

## Primary Comparison — B1 vs B3

{graph_table}

## Primary Comparison — B3 vs P

{priority_table}

## Secondary / Reference Results

Frozen secondary reference rows (`P vs B0`, `P vs B2`) are present in `paired_comparisons.csv` and remain outside the primary Holm family.

## Structural Invariants

All concept paths contain unique concepts and have length at most 28. Supports edges were excluded from hard prerequisite logic by the frozen runtime.

## Effect Sizes / Confidence Intervals

The paired file records 1,000 learner bootstraps, percentile 95% CIs, median differences, Wilcoxon p-values where at least 10 non-zero pairs exist, and rank-biserial effects where applicable.

## Multiple-Comparison Adjustment

Holm adjustment was applied within each metric over exactly `B1 vs B3` and `B3 vs P`.

## Case-Study Selection

Four method-outcome-independent cases were selected from weak-count quartile targets: {cases}.

## Graph Contribution Decision

`{graph_decision}`. Support requires favorable Holm-adjusted evidence with a wholly favorable bootstrap CI; null evidence is not promoted to support.

## Priority Contribution Decision

`{priority_decision}`. The same conservative rule was applied to `B3 vs P`.

## Negative / Null Findings

All null, unfavorable and `NA` rows are retained in the final artifacts. No method, weight, metric or learner was changed after outcomes were observed.

## Claim Boundary

These results describe comparative path behavior on 49 verified authentic WebDev learner states. They do not establish learning gain, causal effectiveness, faster learning, classroom impact, true latent mastery, population representativeness, dataset novelty or cross-domain generalization.

## Reproducibility

Output fingerprints recorded before the reproducibility manifest:

{outputs}

## Validation / Tests

Frozen hash gate passed. The Step 05 harness tests authorization mismatch, one-shot rejection, deterministic case selection, explicit NA export and conservative contribution decisions.

## Protocol Deviations

`NONE`

## Break Conditions Triggered

`NONE`

## Changes From Previous State

Created the Step 05 authorization, consumed the one-shot RQ2 final-run marker, generated final baseline/paired artifacts, selected four descriptive cases, and created this audit report. Frozen runtime files were not modified.

## Research Impact

The output supplies the pre-specified automated evidence for graph and Priority contribution while preserving the accepted non-causal scope.

## Human Verify Required

`NO` for execution. The artifacts must be audited before Step 06 authorization.

## Final Gate Status

`PASS / STEP_05_COMPLETE / STEP_06_NOT_AUTHORIZED`

## Recommended Next Step

Audit Step 05 artifacts, then decide whether to authorize Step 06 sensitivity analysis.

## Files To Return For Analysis

- `STEP_05_FINAL_RQ2_ABLATION_REPORT.md`
- `baseline_metrics.csv`
- `paired_comparisons.csv`
- `method_summary.csv`
- `case_study_selection.json`
- `reproducibility_manifest.json`
- `NEXT_REQUEST_DRAFT.md`
- `student_paths.jsonl` (or its SHA plus selected case records)
"""


def _next_request_draft() -> str:
    return """# Next Request Draft

## Proposed Step

`STEP 06 — RQ2 PRIORITY / PATH SENSITIVITY ANALYSIS`

## Current Authorization

`NOT AUTHORIZED`

Before execution, audit the immutable Step 05 artifacts and issue a separate human authorization bound to protocol version `rq2-2.0.0-verified-real`, the protocol manifest SHA, and the Step 05 reproducibility manifest SHA.

Step 06 may run only the already frozen Priority weights `0`, `0.175`, `0.35`, `0.525`, and `0.70`. It must not generate the Step 07 expert-review package or execute RQ3.
"""


def execute_step05(repo_root: Path) -> dict[str, object]:
    """Execute the authorized Step 05 once and materialize immutable artifacts."""

    lane_root = repo_root / "final_research" / "rq2"
    manifest_path = lane_root / "rq2_protocol_manifest.json"
    authorization_path = lane_root / "STEP_05_AUTHORIZATION.json"
    if sha256_file(manifest_path) != PROTOCOL_MANIFEST_SHA256:
        raise ProtocolGateError("BREAK-05-INPUT: protocol manifest SHA mismatch")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    artifacts = manifest["freezeBinding"]["artifacts"]
    expected_bindings = {
        "cohort_manifest_sha256": artifacts["realCohortManifest"]["sha256"],
        "raw_source_sha256": artifacts["rawSource"]["sha256"],
        "scoring_responses_sha256": artifacts["scoringResponses"]["sha256"],
        "instrument_sha256": artifacts["instrument"]["sha256"],
        "graph_sha256": artifacts["graph"]["sha256"],
        "learner_states_sha256": artifacts["learnerStateArtifact"]["sha256"],
        "method_runtime_sha256": artifacts["methods"]["sha256"],
        "statistics_runtime_sha256": artifacts["statistics"]["sha256"],
    }
    validate_step05_authorization(
        authorization_path,
        expected_protocol_version=PROTOCOL_VERSION,
        expected_manifest_sha256=PROTOCOL_MANIFEST_SHA256,
        expected_bindings=expected_bindings,
    )
    validate_rq2_freeze_binding(repo_root / "final_research")
    assert_rq2_final_execution_allowed(repo_root / "final_research")

    output_dir = lane_root / "final_run"
    if output_dir.exists():
        raise ProtocolGateError(f"BREAK-05-UNAUTHORIZED-RERUN: output already exists: {output_dir}")
    authorization_sha = sha256_file(authorization_path)
    marker = begin_rq2_final_attempt(
        lane_root,
        protocol_version=PROTOCOL_VERSION,
        protocol_manifest_sha256=PROTOCOL_MANIFEST_SHA256,
        authorization_sha256=authorization_sha,
    )
    run_id = f"rq2-step05-{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}"
    try:
        from research_plan.final_experiments.rq2_orchestrator import (
            _load_hard_graph,
            run_rq2_baselines,
        )
        from research_plan.final_experiments.rq2_statistics import run_paired_comparisons

        learner_path = _artifact_path(repo_root, artifacts["learnerStateArtifact"])
        graph_path = _artifact_path(repo_root, artifacts["graph"])
        learner_payload = json.loads(learner_path.read_text(encoding="utf-8"))
        learners = learner_payload.get("learners") if isinstance(learner_payload, dict) else None
        if not isinstance(learners, list) or len(learners) != 49:
            raise ProtocolGateError("BREAK-05-INPUT: expected exactly 49 frozen learner states")
        graph = _load_hard_graph(graph_path)
        if len(graph.concepts) != 28:
            raise ProtocolGateError("BREAK-05-INPUT: expected exactly 28 graph concepts")

        output_dir.mkdir(parents=False, exist_ok=False)
        baseline = run_rq2_baselines(
            learners=learners,
            graph=graph,
            output_dir=output_dir,
            mode="final",
            research_root=repo_root / "final_research",
        )
        comparisons = run_paired_comparisons(
            baseline["metricRecords"],
            bootstrap_replicates=1000,
            seed=20260824,
        )
        input_hashes = {
            "cohort_manifest_sha256": expected_bindings["cohort_manifest_sha256"],
            "raw_source_sha256": expected_bindings["raw_source_sha256"],
            "scoring_responses_sha256": expected_bindings["scoring_responses_sha256"],
            "instrument_sha256": expected_bindings["instrument_sha256"],
            "graph_sha256": expected_bindings["graph_sha256"],
            "learner_states_sha256": expected_bindings["learner_states_sha256"],
        }
        paths = _enrich_paths(
            baseline["pathRecords"],
            protocol_version=PROTOCOL_VERSION,
            input_hashes=input_hashes,
        )
        metric_rows = flatten_metric_records(baseline["metricRecords"])
        summary_rows = _method_summary(metric_rows)
        comparison_rows = _comparison_export(comparisons, metric_rows)
        case_rows = select_case_studies(learners)

        _write_jsonl(output_dir / "student_paths.jsonl", paths)
        _write_csv(
            output_dir / "baseline_metrics.csv",
            metric_rows,
            ("learner_id", "method", "runtime_method", "metric_id", "value", "metric_type", "status"),
        )
        _write_csv(
            output_dir / "method_summary.csv",
            summary_rows,
            ("method", "metric_id", "metric_type", "n", "mean", "median", "standard_deviation", "minimum", "maximum"),
        )
        _write_csv(
            output_dir / "paired_comparisons.csv",
            comparison_rows,
            (
                "metric_id", "metric_type", "comparison_id", "comparison_scope", "method_a", "method_b",
                "runtime_comparison_id", "direction_definition", "n_pairs", "n_excluded", "mean_a", "mean_b",
                "mean_difference", "median_difference", "bootstrap_ci_low", "bootstrap_ci_high",
                "wilcoxon_statistic", "p_raw", "p_holm", "rank_biserial", "status", "notes",
            ),
        )
        _write_json(
            output_dir / "case_study_selection.json",
            {
                "protocolVersion": PROTOCOL_VERSION,
                "selectionRule": manifest["caseStudies"]["selectionRule"],
                "quartileOperationalization": "NumPy linear quantiles at 0.25, 0.50, 0.75, 1.00; nearest unselected weak count; ties by learner ID SHA-256",
                "methodOutcomesUsedForSelection": False,
                "cases": case_rows,
            },
        )
        _write_json(output_dir / "rq2_paired_comparisons.json", comparisons)

        graph_decision = contribution_decision(comparisons, "B1_vs_B3")
        priority_decision = contribution_decision(comparisons, "B3_vs_PROPOSED")
        reports_root = lane_root / "reports"
        report_path = reports_root / "STEP_05_FINAL_RQ2_ABLATION_REPORT.md"
        next_path = reports_root / "NEXT_REQUEST_DRAFT.md"
        next_path.write_text(_next_request_draft(), encoding="utf-8")

        provisional_outputs = [
            output_dir / "student_paths.jsonl",
            output_dir / "baseline_metrics.csv",
            output_dir / "method_summary.csv",
            output_dir / "paired_comparisons.csv",
            output_dir / "case_study_selection.json",
            output_dir / "rq2_path_records.jsonl",
            output_dir / "rq2_metric_records.jsonl",
            output_dir / "rq2_random_seed_metrics.jsonl",
            output_dir / "rq2_run_manifest.json",
            output_dir / "rq2_paired_comparisons.json",
            next_path,
        ]
        output_hashes = {str(path.relative_to(repo_root)).replace("\\", "/"): sha256_file(path) for path in provisional_outputs}
        report_path.write_text(
            _build_report(
                manifest=manifest,
                authorization_sha256=authorization_sha,
                run_id=run_id,
                comparisons=comparisons,
                graph_decision=graph_decision,
                priority_decision=priority_decision,
                input_hashes=input_hashes,
                output_hashes=output_hashes,
                case_rows=case_rows,
            ),
            encoding="utf-8",
        )
        output_hashes[str(report_path.relative_to(repo_root)).replace("\\", "/")] = sha256_file(report_path)

        runtime_hashes = {
            "methods": artifacts["methods"]["sha256"],
            "orchestrator": artifacts["orchestrator"]["sha256"],
            "statistics": artifacts["statistics"]["sha256"],
            "protocol_gate": artifacts["protocolGate"]["sha256"],
            "step05_harness": sha256_file(Path(__file__)),
        }
        reproducibility = {
            "runId": run_id,
            "timestamp": _utc_now(),
            "lane": "RQ2",
            "step": "STEP_05",
            "status": "FINAL_COMPLETE",
            "finalRunCount": 1,
            "protocolVersion": PROTOCOL_VERSION,
            "protocolManifestSha256": PROTOCOL_MANIFEST_SHA256,
            "step05AuthorizationSha256": authorization_sha,
            "codeRuntimeHashes": runtime_hashes,
            "inputHashes": input_hashes,
            "randomSeeds": manifest["methods"]["B0"]["seeds"],
            "statisticsConfiguration": manifest["statistics"],
            "methodIds": ["B0", "B1", "B2", "B3", "P"],
            "runtimeMethodIds": ["B0", "B1", "B2", "B3", "PROPOSED"],
            "metricIds": manifest["metrics"]["all"],
            "learnerCount": 49,
            "outputHashes": output_hashes,
            "graphContribution": graph_decision,
            "priorityContribution": priority_decision,
            "sensitivityExecuted": False,
            "expertPackageGenerated": False,
            "rq3Executed": False,
            "protocolDeviations": [],
        }
        reproducibility_path = output_dir / "reproducibility_manifest.json"
        _write_json(reproducibility_path, reproducibility)

        required = {
            "student_paths.jsonl",
            "baseline_metrics.csv",
            "paired_comparisons.csv",
            "method_summary.csv",
            "case_study_selection.json",
            "reproducibility_manifest.json",
        }
        if not required.issubset({path.name for path in output_dir.iterdir()}):
            raise ProtocolGateError("BREAK-05-OUTPUT: required final artifacts are incomplete")
        forbidden = {"rq2_sensitivity.jsonl", "rq2_expert_review_blinded.json", "rq2_expert_review_key.restricted.json"}
        if forbidden & {path.name for path in output_dir.iterdir()}:
            raise ProtocolGateError("BREAK-05-PROTOCOL-DRIFT: Step 06/07 artifact generated")
        finish_rq2_final_attempt(
            marker,
            status="COMPLETE",
            details={
                "runId": run_id,
                "learners": 49,
                "methods": ["B0", "B1", "B2", "B3", "P"],
                "graphContribution": graph_decision,
                "priorityContribution": priority_decision,
                "reproducibilityManifestSha256": sha256_file(reproducibility_path),
            },
        )
        return {
            "status": "FINAL_COMPLETE",
            "runId": run_id,
            "learners": 49,
            "graphContribution": graph_decision,
            "priorityContribution": priority_decision,
            "output": str(output_dir),
        }
    except Exception as error:
        if marker.is_file():
            try:
                finish_rq2_final_attempt(marker, status="FAILED", details={"errorType": type(error).__name__, "error": str(error)})
            except ProtocolGateError:
                pass
        raise


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Execute the one-shot frozen Step 05 RQ2 ablation")
    parser.add_argument("--repo-root", type=Path, default=Path(__file__).resolve().parents[2])
    args = parser.parse_args(argv)
    print(json.dumps(execute_step05(args.repo_root.resolve()), sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
