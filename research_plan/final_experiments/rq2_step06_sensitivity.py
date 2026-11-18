"""Collision-safe, one-shot Step 06 wrapper around the frozen RQ2 sensitivity runtime."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import platform
import statistics
from datetime import datetime, timezone
from pathlib import Path
from typing import Mapping, Sequence

import numpy as np
import scipy

from research_plan.final_experiments.protocol_gate import ProtocolGateError


PROTOCOL_VERSION = "rq2-2.0.0-verified-real"
PROTOCOL_MANIFEST_SHA256 = "5f965f054090b4d73a20935c93aaca8e79c7ba8ba651c33cdb5f466b4ffa96d2"
STEP05_AUTHORIZATION_SHA256 = "a8bcd0bfd1dfe0034f968f25df7c3dcf4f1c181f8e6510dff3f9ae9f41453b45"
STEP05_RUN_ID = "rq2-step05-20260831T111227Z"
AUTHORIZATION_SCOPE = "RQ2_PRIORITY_PATH_SENSITIVITY_ONLY"
SENSITIVITY_GRID = (0.0, 0.175, 0.35, 0.525, 0.70)
REFERENCE_ALPHA = 0.35
SENSITIVITY_METRICS = (
    "spearman",
    "jaccard_at_5",
    "path_order_stability",
    "concept_path_length",
    "need_alignment_at_5",
    "prerequisite_coverage",
)


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def validate_grid(grid: Sequence[float], reference_alpha: float) -> None:
    if tuple(float(value) for value in grid) != SENSITIVITY_GRID:
        raise ProtocolGateError("BREAK-06-GRID: sensitivity grid differs from the frozen grid")
    if float(reference_alpha) != REFERENCE_ALPHA:
        raise ProtocolGateError("BREAK-06-REFERENCE: reference alpha must be 0.35")


def validate_step06_authorization(
    path: Path,
    *,
    expected_protocol_version: str,
    expected_manifest_sha256: str,
    expected_step05_authorization_sha256: str,
    expected_step05_run_id: str,
    expected_step05_output_hashes: Mapping[str, str],
) -> dict[str, object]:
    if not path.is_file():
        raise ProtocolGateError(f"BREAK-06-GATE: authorization is missing: {path}")
    authorization = json.loads(path.read_text(encoding="utf-8"))
    expected = {
        "status": "AUTHORIZED",
        "authorized_step": "STEP_06",
        "protocol_version": expected_protocol_version,
        "protocol_manifest_sha256": expected_manifest_sha256,
        "step05_authorization_sha256": expected_step05_authorization_sha256,
        "step05_final_run_id": expected_step05_run_id,
        "authorization_scope": AUTHORIZATION_SCOPE,
    }
    for field, value in expected.items():
        if authorization.get(field) != value:
            raise ProtocolGateError(f"BREAK-06-GATE: authorization mismatch for {field}")
    if authorization.get("expert_package_authorized") is not False:
        raise ProtocolGateError("BREAK-06-GATE: expert package must remain unauthorized")
    if authorization.get("rq3_authorized") is not False:
        raise ProtocolGateError("BREAK-06-GATE: RQ3 must remain unauthorized")
    if authorization.get("step05_output_hashes") != dict(expected_step05_output_hashes):
        raise ProtocolGateError("BREAK-06-INPUT: STEP 05 output fingerprint binding mismatch")
    return authorization


def begin_step06_attempt(lane_root: Path, *, authorization_sha256: str) -> Path:
    lane_root.mkdir(parents=True, exist_ok=True)
    marker = lane_root / "SENSITIVITY_RUN_ATTEMPT.json"
    payload = {
        "lane": "RQ2",
        "step": "STEP_06",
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
        raise ProtocolGateError(f"STEP 06 sensitivity attempt already exists and cannot be rerun: {marker}") from error
    return marker


def finish_step06_attempt(
    marker: Path,
    *,
    status: str,
    details: Mapping[str, object] | None = None,
) -> None:
    normalized = status.strip().upper()
    if normalized not in {"COMPLETE", "FAILED"}:
        raise ValueError("sensitivity status must be COMPLETE or FAILED")
    payload = json.loads(marker.read_text(encoding="utf-8"))
    if payload.get("status") != "STARTED":
        raise ProtocolGateError("STEP 06 attempt is not in STARTED state")
    payload["status"] = normalized
    payload["finishedAt"] = _utc_now()
    payload["details"] = dict(details or {})
    marker.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def learner_metric_rows(raw_rows: Sequence[Mapping[str, object]]) -> list[dict[str, object]]:
    reference: dict[tuple[str, str], object] = {}
    for row in raw_rows:
        if float(row["weight"]) == REFERENCE_ALPHA:
            for metric_id in SENSITIVITY_METRICS:
                reference[(str(row["learnerId"]), metric_id)] = row.get(metric_id)
    output: list[dict[str, object]] = []
    for row in raw_rows:
        learner_id = str(row["learnerId"])
        alpha = float(row["weight"])
        for metric_id in SENSITIVITY_METRICS:
            value = row.get(metric_id)
            reference_value = reference.get((learner_id, metric_id))
            valid = isinstance(value, int | float) and isinstance(reference_value, int | float)
            output.append(
                {
                    "learner_id": learner_id,
                    "alpha": alpha,
                    "reference_alpha": REFERENCE_ALPHA,
                    "metric_id": metric_id,
                    "value": value,
                    "reference_value": reference_value,
                    "difference": float(value) - float(reference_value) if valid else None,
                    "status": "OK" if valid else "NA",
                }
            )
    return output


def robustness_decision(alpha_summaries: Sequence[Mapping[str, object]]) -> str:
    """Conservative descriptive rule fixed before reading Step 06 outcomes."""

    if not alpha_summaries:
        return "SENSITIVE"
    robust = all(
        float(row["spearman"]) >= 0.90
        and float(row["jaccard_at_5"]) >= 0.90
        and float(row["path_order_stability"]) >= 0.90
        and abs(float(row["need_alignment_at_5_difference"])) <= 0.05
        and abs(float(row["concept_path_length_difference"])) <= 0.50
        and abs(float(row["prerequisite_coverage_difference"])) <= 0.05
        for row in alpha_summaries
    )
    if robust:
        return "ROBUST"
    partial = all(
        float(row["spearman"]) >= 0.70
        and float(row["jaccard_at_5"]) >= 0.70
        and float(row["path_order_stability"]) >= 0.70
        and abs(float(row["need_alignment_at_5_difference"])) <= 0.10
        and abs(float(row["concept_path_length_difference"])) <= 1.00
        and abs(float(row["prerequisite_coverage_difference"])) <= 0.10
        for row in alpha_summaries
    )
    return "PARTIALLY_ROBUST" if partial else "SENSITIVE"


def _write_json(path: Path, value: object) -> None:
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _write_csv(path: Path, rows: Sequence[Mapping[str, object]], fields: Sequence[str]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(fields), extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow({field: "" if row.get(field) is None else row.get(field) for field in fields})


def _artifact_path(repo_root: Path, artifact: Mapping[str, object]) -> Path:
    raw = artifact.get("path")
    if not isinstance(raw, str):
        raise ProtocolGateError("BREAK-06-INPUT: artifact path is missing")
    path = Path(raw)
    return path if path.is_absolute() else repo_root / path


def _verify_step05_outputs(repo_root: Path, output_hashes: Mapping[str, str]) -> None:
    for raw_path, expected in output_hashes.items():
        path = repo_root / raw_path
        if not path.is_file() or sha256_file(path) != expected:
            raise ProtocolGateError(f"BREAK-06-INPUT: STEP 05 output drift: {raw_path}")


def _summary_rows(metric_rows: Sequence[Mapping[str, object]]) -> list[dict[str, object]]:
    grouped: dict[tuple[float, str], list[Mapping[str, object]]] = {}
    for row in metric_rows:
        grouped.setdefault((float(row["alpha"]), str(row["metric_id"])), []).append(row)
    output: list[dict[str, object]] = []
    for (alpha, metric_id), rows in sorted(grouped.items()):
        valid = [row for row in rows if row["status"] == "OK"]
        values = [float(row["value"]) for row in valid]
        reference_values = [float(row["reference_value"]) for row in valid]
        differences = [float(row["difference"]) for row in valid]
        output.append(
            {
                "alpha": alpha,
                "reference_alpha": REFERENCE_ALPHA,
                "metric_id": metric_id,
                "n_valid": len(valid),
                "n_total": len(rows),
                "mean": statistics.fmean(values) if values else None,
                "median": statistics.median(values) if values else None,
                "standard_deviation": statistics.stdev(values) if len(values) > 1 else (0.0 if values else None),
                "minimum": min(values) if values else None,
                "maximum": max(values) if values else None,
                "reference_mean": statistics.fmean(reference_values) if reference_values else None,
                "reference_median": statistics.median(reference_values) if reference_values else None,
                "mean_difference": statistics.fmean(differences) if differences else None,
                "median_difference": statistics.median(differences) if differences else None,
                "mean_absolute_difference": statistics.fmean(abs(value) for value in differences) if differences else None,
                "status": "OK" if values else "NA",
            }
        )
    return output


def _alpha_decision_inputs(summary_rows: Sequence[Mapping[str, object]]) -> list[dict[str, object]]:
    index = {
        (float(row["alpha"]), str(row["metric_id"])): row
        for row in summary_rows
        if row["status"] == "OK"
    }
    output: list[dict[str, object]] = []
    for alpha in SENSITIVITY_GRID:
        if alpha == REFERENCE_ALPHA:
            continue
        required = {
            metric: index.get((alpha, metric))
            for metric in SENSITIVITY_METRICS
        }
        if any(value is None for value in required.values()):
            raise ProtocolGateError(f"BREAK-06-OUTPUT: incomplete cohort summary for alpha={alpha}")
        output.append(
            {
                "alpha": alpha,
                "spearman": required["spearman"]["mean"],
                "jaccard_at_5": required["jaccard_at_5"]["mean"],
                "path_order_stability": required["path_order_stability"]["mean"],
                "need_alignment_at_5_difference": required["need_alignment_at_5"]["mean_difference"],
                "concept_path_length_difference": required["concept_path_length"]["mean_difference"],
                "prerequisite_coverage_difference": required["prerequisite_coverage"]["mean_difference"],
            }
        )
    return output


def _path_stability_rows(raw_rows: Sequence[Mapping[str, object]]) -> list[dict[str, object]]:
    return [
        {
            "learner_id": row["learnerId"],
            "alpha": row["weight"],
            "reference_alpha": row["referenceWeight"],
            "spearman": row["spearman"],
            "jaccard_at_5": row["jaccard_at_5"],
            "path_order_stability": row["path_order_stability"],
            "path_length": row["concept_path_length"],
            "path_json": json.dumps(row["path"], separators=(",", ":")),
            "status": "OK",
        }
        for row in raw_rows
    ]


def _summary_table(rows: Sequence[Mapping[str, object]], metric_id: str) -> str:
    selected = [row for row in rows if row["metric_id"] == metric_id]
    lines = [
        "| Alpha | N | Mean | Median | Mean difference vs 0.35 | SD |",
        "|---:|---:|---:|---:|---:|---:|",
    ]
    for row in selected:
        def fmt(value: object) -> str:
            return "NA" if value is None else f"{float(value):.6f}"

        lines.append(
            f"| {float(row['alpha']):g} | {row['n_valid']} | {fmt(row['mean'])} | "
            f"{fmt(row['median'])} | {fmt(row['mean_difference'])} | {fmt(row['standard_deviation'])} |"
        )
    return "\n".join(lines)


def _report_text(
    *,
    authorization_sha: str,
    step05_repro_sha: str,
    input_hashes: Mapping[str, str],
    summary_rows: Sequence[Mapping[str, object]],
    robustness: str,
    output_hashes: Mapping[str, str],
) -> str:
    hashes = "\n".join(f"- `{name}`: `{value}`" for name, value in sorted(input_hashes.items()))
    outputs = "\n".join(f"- `{name}`: `{value}`" for name, value in sorted(output_hashes.items()))
    qualification = {
        "ROBUST": "SUPPORTED and robust across the pre-specified alpha grid.",
        "PARTIALLY_ROBUST": "SUPPORTED with moderate path-order or metric sensitivity across the pre-specified grid.",
        "SENSITIVE": "SUPPORTED at the frozen alpha, but alternate-alpha behavior is sensitivity-dependent.",
    }[robustness]
    return f"""# Step 06 RQ2 Priority / Path Sensitivity Report

## Status

`PASS / FINAL_COMPLETE`

## Requested Task

Evaluate robustness of the frozen Priority method over exactly five pre-specified alpha values without tuning or replacing alpha 0.35.

## Authorization Binding

- Protocol version: `{PROTOCOL_VERSION}`
- Protocol manifest SHA-256: `{PROTOCOL_MANIFEST_SHA256}`
- STEP 05 authorization SHA-256: `{STEP05_AUTHORIZATION_SHA256}`
- STEP 05 run ID: `{STEP05_RUN_ID}`
- STEP 05 reproducibility manifest SHA-256: `{step05_repro_sha}`
- STEP 06 authorization SHA-256: `{authorization_sha}`
- Scope: `{AUTHORIZATION_SCOPE}`

## Inputs Used + SHA-256

{hashes}

## Frozen STEP 05 Result Preserved

Graph contribution remains `MIXED`. Priority contribution at alpha 0.35 remains `SUPPORTED`. STEP 05 files and p-values were not recomputed or rewritten. Exact machine p-values remain in the immutable paired-comparison artifact; thesis prose must use an inequality rather than `p = 0` when rounded display shows `0.000000`.

## Sensitivity Grid

Exactly `0`, `0.175`, `0.35`, `0.525`, and `0.70`; reference alpha is `0.35`. No additional weight was evaluated.

## Learner-Level Coverage

All five alphas were evaluated for the same 49 frozen learners. The reference path at alpha 0.35 matched each learner's immutable STEP 05 P path. Candidate concept sets were identical across alpha values.

## Path-Order Stability

{_summary_table(summary_rows, 'path_order_stability')}

## Jaccard@5 Stability

{_summary_table(summary_rows, 'jaccard_at_5')}

## Spearman Stability

{_summary_table(summary_rows, 'spearman')}

## NeedAlignment@5 Sensitivity

{_summary_table(summary_rows, 'need_alignment_at_5')}

## Path-Length Sensitivity

{_summary_table(summary_rows, 'concept_path_length')}

## Prerequisite-Coverage Sensitivity

{_summary_table(summary_rows, 'prerequisite_coverage')}

## Reference Alpha 0.35

Alpha 0.35 remains the frozen confirmatory setting. STEP 06 does not select, recommend, or promote a replacement alpha.

## Robustness Decision

`{robustness}`. The descriptive classification rule was fixed in tests before Step 06 outcomes: ROBUST requires all alternate-alpha cohort means for Spearman/Jaccard/order stability >=0.90, absolute NeedAlignment difference <=0.05, path-length difference <=0.50 and prerequisite-coverage difference <=0.05; PARTIALLY_ROBUST uses 0.70/0.10/1.00/0.10 bounds; otherwise SENSITIVE.

## Relationship to STEP 05 Priority Contribution

{qualification} This robustness result does not enter the STEP 05 Holm family and does not alter the confirmatory result.

## Negative / Null Findings

All alternate-alpha differences and `NA` values are retained. No unfavorable result was removed and no post-hoc best alpha was selected.

## Claim Boundary

This analysis addresses path-order and metric robustness only. It does not establish learning effectiveness, causal gain, an optimal pedagogical alpha, classroom superiority or cross-domain generalization.

## Reproducibility

{outputs}

## Validation / Tests

Authorization, immutable STEP 05 fingerprints, exact grid/reference, one-shot behavior, reference-path parity, candidate-set parity, output row counts and hashes were checked fail-closed.

## Protocol Deviations

No analytic deviation. The Step 06 next-request draft uses `reports/step06/NEXT_REQUEST_DRAFT.md` because the root `reports/NEXT_REQUEST_DRAFT.md` is an immutable SHA-bound STEP 05 artifact.

## Break Conditions Triggered

`NONE`

## Research Impact

The analysis qualifies the frozen Priority finding with pre-specified robustness evidence while preserving the original confirmatory comparison.

## Human Verify Required

`NO` for execution. Artifacts must be audited before Step 07 authorization.

## Final Gate Status

`PASS / STEP_06_COMPLETE / STEP_07_NOT_AUTHORIZED`

## Recommended Next Step

Audit the Step 06 artifacts, then decide whether to authorize Step 07 blinded expert path evaluation.

## Files To Return For Analysis

- `STEP_06_RQ2_SENSITIVITY_REPORT.md`
- `priority_weight_sensitivity_summary.csv`
- `priority_weight_path_stability.csv`
- `sensitivity_manifest.json`
- `reports/step06/NEXT_REQUEST_DRAFT.md`
- `priority_weight_sensitivity_learner.csv`
"""


def _next_request() -> str:
    return """# Next Request Draft

## Proposed Step

`STEP 07 — BLINDED EXPERT PATH-EVALUATION PACKAGE`

## Current Authorization

`NOT AUTHORIZED`

Before execution, audit the immutable Step 06 sensitivity artifacts and issue a separate authorization bound to protocol version `rq2-2.0.0-verified-real`, the protocol manifest SHA, the Step 05 run ID, and the Step 06 sensitivity manifest SHA.

Step 07 may generate only the already frozen blinded package for 15 representative cases and two independent WebDev experts. It must not run RQ3 or make educational-effectiveness claims.
"""


def execute_step06(repo_root: Path) -> dict[str, object]:
    from research_plan.final_experiments.protocol_gate import validate_rq2_freeze_binding
    from research_plan.final_experiments.rq2_orchestrator import _load_hard_graph
    from research_plan.final_experiments.rq2_sensitivity import (
        DEFAULT_PRIORITY_WEIGHT,
        SENSITIVITY_WEIGHTS,
        run_priority_sensitivity,
    )

    lane_root = repo_root / "final_research" / "rq2"
    manifest_path = lane_root / "rq2_protocol_manifest.json"
    step05_authorization_path = lane_root / "STEP_05_AUTHORIZATION.json"
    step05_repro_path = lane_root / "final_run" / "reproducibility_manifest.json"
    step05_marker_path = lane_root / "FINAL_RUN_ATTEMPT.json"
    step06_authorization_path = lane_root / "STEP_06_AUTHORIZATION.json"
    if sha256_file(manifest_path) != PROTOCOL_MANIFEST_SHA256:
        raise ProtocolGateError("BREAK-06-INPUT: protocol manifest drift")
    if sha256_file(step05_authorization_path) != STEP05_AUTHORIZATION_SHA256:
        raise ProtocolGateError("BREAK-06-INPUT: STEP 05 authorization drift")
    step05_repro = json.loads(step05_repro_path.read_text(encoding="utf-8"))
    step05_marker = json.loads(step05_marker_path.read_text(encoding="utf-8"))
    if step05_repro.get("runId") != STEP05_RUN_ID or step05_repro.get("status") != "FINAL_COMPLETE":
        raise ProtocolGateError("BREAK-06-INPUT: STEP 05 reproducibility identity mismatch")
    if step05_marker.get("status") != "COMPLETE" or step05_marker.get("details", {}).get("runId") != STEP05_RUN_ID:
        raise ProtocolGateError("BREAK-06-INPUT: STEP 05 one-shot marker mismatch")
    step05_output_hashes = step05_repro.get("outputHashes")
    if not isinstance(step05_output_hashes, dict):
        raise ProtocolGateError("BREAK-06-INPUT: STEP 05 output hashes missing")
    _verify_step05_outputs(repo_root, step05_output_hashes)
    validate_step06_authorization(
        step06_authorization_path,
        expected_protocol_version=PROTOCOL_VERSION,
        expected_manifest_sha256=PROTOCOL_MANIFEST_SHA256,
        expected_step05_authorization_sha256=STEP05_AUTHORIZATION_SHA256,
        expected_step05_run_id=STEP05_RUN_ID,
        expected_step05_output_hashes=step05_output_hashes,
    )
    validate_rq2_freeze_binding(repo_root / "final_research")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    validate_grid(manifest["sensitivity"]["weights"], manifest["sensitivity"]["referenceWeight"])
    validate_grid(SENSITIVITY_WEIGHTS, DEFAULT_PRIORITY_WEIGHT)

    output_dir = lane_root / "sensitivity"
    if output_dir.exists():
        raise ProtocolGateError(f"BREAK-06-OUTPUT: sensitivity output already exists: {output_dir}")
    authorization_sha = sha256_file(step06_authorization_path)
    marker = begin_step06_attempt(lane_root, authorization_sha256=authorization_sha)
    try:
        artifacts = manifest["freezeBinding"]["artifacts"]
        learner_path = _artifact_path(repo_root, artifacts["learnerStateArtifact"])
        graph_path = _artifact_path(repo_root, artifacts["graph"])
        learner_payload = json.loads(learner_path.read_text(encoding="utf-8"))
        learners = learner_payload.get("learners") if isinstance(learner_payload, dict) else None
        if not isinstance(learners, list) or len(learners) != 49:
            raise ProtocolGateError("BREAK-06-INPUT: expected 49 frozen learners")
        graph = _load_hard_graph(graph_path)
        raw_rows = run_priority_sensitivity(learners, graph)
        if len(raw_rows) != 49 * len(SENSITIVITY_GRID):
            raise ProtocolGateError("BREAK-06-OUTPUT: expected 245 learner/alpha rows")
        by_learner: dict[str, list[Mapping[str, object]]] = {}
        for row in raw_rows:
            by_learner.setdefault(str(row["learnerId"]), []).append(row)
        if any({float(row["weight"]) for row in rows} != set(SENSITIVITY_GRID) for rows in by_learner.values()):
            raise ProtocolGateError("BREAK-06-GRID: learner alpha coverage differs")

        step05_paths = [
            json.loads(line)
            for line in (lane_root / "final_run" / "student_paths.jsonl").read_text(encoding="utf-8").splitlines()
        ]
        step05_reference = {
            str(row["learnerId"]): list(row["path"])
            for row in step05_paths
            if row.get("methodId") == "P"
        }
        for learner_id, rows in by_learner.items():
            reference_row = next(row for row in rows if float(row["weight"]) == REFERENCE_ALPHA)
            if list(reference_row["path"]) != step05_reference.get(learner_id):
                raise ProtocolGateError(f"BREAK-06-PROTOCOL-DRIFT: alpha 0.35 path differs for {learner_id}")
            reference_set = set(reference_row["path"])
            for row in rows:
                path = list(row["path"])
                if len(path) > 28 or len(path) != len(set(path)) or set(path) != reference_set:
                    raise ProtocolGateError(f"BREAK-06-PROTOCOL-DRIFT: candidate/path contract differs for {learner_id}")

        metric_rows = learner_metric_rows(raw_rows)
        summary_rows = _summary_rows(metric_rows)
        path_rows = _path_stability_rows(raw_rows)
        decision_inputs = _alpha_decision_inputs(summary_rows)
        robustness = robustness_decision(decision_inputs)

        output_dir.mkdir(parents=False, exist_ok=False)
        learner_csv = output_dir / "priority_weight_sensitivity_learner.csv"
        summary_csv = output_dir / "priority_weight_sensitivity_summary.csv"
        stability_csv = output_dir / "priority_weight_path_stability.csv"
        _write_csv(
            learner_csv,
            metric_rows,
            ("learner_id", "alpha", "reference_alpha", "metric_id", "value", "reference_value", "difference", "status"),
        )
        _write_csv(
            summary_csv,
            summary_rows,
            (
                "alpha", "reference_alpha", "metric_id", "n_valid", "n_total", "mean", "median",
                "standard_deviation", "minimum", "maximum", "reference_mean", "reference_median",
                "mean_difference", "median_difference", "mean_absolute_difference", "status",
            ),
        )
        _write_csv(
            stability_csv,
            path_rows,
            ("learner_id", "alpha", "reference_alpha", "spearman", "jaccard_at_5", "path_order_stability", "path_length", "path_json", "status"),
        )

        reports_root = lane_root / "reports"
        next_root = reports_root / "step06"
        next_root.mkdir(parents=True, exist_ok=False)
        next_path = next_root / "NEXT_REQUEST_DRAFT.md"
        next_path.write_text(_next_request(), encoding="utf-8")
        report_path = reports_root / "STEP_06_RQ2_SENSITIVITY_REPORT.md"
        input_hashes = {
            "protocol_manifest_sha256": PROTOCOL_MANIFEST_SHA256,
            "step05_authorization_sha256": STEP05_AUTHORIZATION_SHA256,
            "step05_reproducibility_manifest_sha256": sha256_file(step05_repro_path),
            "learner_states_sha256": artifacts["learnerStateArtifact"]["sha256"],
            "graph_sha256": artifacts["graph"]["sha256"],
            "method_runtime_sha256": artifacts["methods"]["sha256"],
            "sensitivity_runtime_sha256": artifacts["sensitivity"]["sha256"],
        }
        provisional = [learner_csv, summary_csv, stability_csv, next_path]
        output_hashes = {
            str(path.relative_to(repo_root)).replace("\\", "/"): sha256_file(path)
            for path in provisional
        }
        report_path.write_text(
            _report_text(
                authorization_sha=authorization_sha,
                step05_repro_sha=input_hashes["step05_reproducibility_manifest_sha256"],
                input_hashes=input_hashes,
                summary_rows=summary_rows,
                robustness=robustness,
                output_hashes=output_hashes,
            ),
            encoding="utf-8",
        )
        output_hashes[str(report_path.relative_to(repo_root)).replace("\\", "/")] = sha256_file(report_path)

        sensitivity_manifest = {
            "runId": f"rq2-step06-{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}",
            "timestamp": _utc_now(),
            "lane": "RQ2",
            "step": "STEP_06",
            "status": "FINAL_COMPLETE",
            "protocolVersion": PROTOCOL_VERSION,
            "protocolManifestSha256": PROTOCOL_MANIFEST_SHA256,
            "step05FinalRunId": STEP05_RUN_ID,
            "step05AuthorizationSha256": STEP05_AUTHORIZATION_SHA256,
            "step05ReproducibilityManifestSha256": input_hashes["step05_reproducibility_manifest_sha256"],
            "step05OutputHashes": step05_output_hashes,
            "step06AuthorizationSha256": authorization_sha,
            "inputHashes": input_hashes,
            "codeRuntimeHashes": {
                "methods": artifacts["methods"]["sha256"],
                "sensitivity": artifacts["sensitivity"]["sha256"],
                "step06Harness": sha256_file(Path(__file__)),
            },
            "alphaGrid": list(SENSITIVITY_GRID),
            "referenceAlpha": REFERENCE_ALPHA,
            "learnerCount": 49,
            "learnerAlphaRows": len(raw_rows),
            "onlyAlphaVaried": True,
            "referencePathParityWithStep05": True,
            "candidateSetParityAcrossAlpha": True,
            "robustnessDecision": robustness,
            "step05PriorityContribution": "SUPPORTED",
            "graphContribution": "MIXED",
            "newBestAlphaSelected": False,
            "expertPackageGenerated": False,
            "rq3Executed": False,
            "outputHashes": output_hashes,
            "pathCollisionResolution": {
                "immutableStep05Path": "final_research/rq2/reports/NEXT_REQUEST_DRAFT.md",
                "step06Path": "final_research/rq2/reports/step06/NEXT_REQUEST_DRAFT.md",
                "reason": "preserve SHA-bound Step 05 artifact",
            },
            "protocolDeviations": [],
        }
        sensitivity_manifest_path = output_dir / "sensitivity_manifest.json"
        _write_json(sensitivity_manifest_path, sensitivity_manifest)

        required = {learner_csv, summary_csv, stability_csv, sensitivity_manifest_path, report_path, next_path}
        if any(not path.is_file() or path.stat().st_size == 0 for path in required):
            raise ProtocolGateError("BREAK-06-OUTPUT: required artifact missing or empty")
        forbidden = {
            lane_root / "sensitivity" / "rq2_expert_review_blinded.json",
            lane_root / "sensitivity" / "rq2_expert_review_key.restricted.json",
        }
        if any(path.exists() for path in forbidden):
            raise ProtocolGateError("BREAK-06-PROTOCOL-DRIFT: expert artifact generated")
        finish_step06_attempt(
            marker,
            status="COMPLETE",
            details={
                "runId": sensitivity_manifest["runId"],
                "learners": 49,
                "grid": list(SENSITIVITY_GRID),
                "referenceAlpha": REFERENCE_ALPHA,
                "robustness": robustness,
                "sensitivityManifestSha256": sha256_file(sensitivity_manifest_path),
            },
        )
        return {
            "status": "FINAL_COMPLETE",
            "runId": sensitivity_manifest["runId"],
            "learners": 49,
            "robustness": robustness,
            "output": str(output_dir),
        }
    except Exception as error:
        if marker.is_file():
            try:
                finish_step06_attempt(
                    marker,
                    status="FAILED",
                    details={"errorType": type(error).__name__, "error": str(error)},
                )
            except ProtocolGateError:
                pass
        raise


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run the one-shot frozen Step 06 sensitivity analysis")
    parser.add_argument("--repo-root", type=Path, default=Path(__file__).resolve().parents[2])
    args = parser.parse_args(argv)
    print(json.dumps(execute_step06(args.repo_root.resolve()), sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
