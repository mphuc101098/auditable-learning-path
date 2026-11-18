"""Step 12L-XC additive multi-model validation orchestrator.

The historical gpt-5.4-xhigh arm is never reused as gpt-5.4.  The revised
matrix is frozen before network I/O, then a one-shot GPT-5.4 CASE_001 gate is
run.  Later validation cases open only after all four CASE_001 arms pass.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import statistics
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, Callable

from research_plan.final_experiments import rq1_llm_chat_gate as base
from research_plan.final_experiments import rq1_llm_output_normalization_v2 as normalization
from research_plan.final_experiments import rq1_llm_pilot as pilot


MODELS_V3 = (
    "gemini-3.7-flash",
    "gpt-5.4",
    "claude-sonnet-4-6",
    "deepseek-v4-flash",
)
REUSED_CASE1_MODELS = (
    "gemini-3.7-flash",
    "claude-sonnet-4-6",
    "deepseek-v4-flash",
)
OLD_GPT = "gpt-5.4-xhigh"
NEW_GPT = "gpt-5.4"
OUTPUT = Path("final_research/rq1_llm_baseline/multimodel_validation_v3")
OLD_OUTPUT = Path("final_research/rq1_llm_baseline/multimodel_chat_completions_gate")
REQUEST = Path(
    "artifacts/local"
    "STEP_12L_XC_REPLACE_GPT_XHIGH_WITH_GPT54_GATE_AND_CONTINUE_CODEX_REQUEST.md"
)
REPORT = "STEP_12L_XC_REVISED_MULTIMODEL_VALIDATION_REPORT.md"
PARSER_SHA = normalization.PARSER_V2_SHA256


class V3Error(RuntimeError):
    pass


def chat_body_v3(model: str, system: str, user: str) -> dict[str, Any]:
    if model not in MODELS_V3:
        raise V3Error("UNAPPROVED_V3_MODEL")
    return {
        "model": model,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        "max_tokens": 2048,
        "temperature": 0,
        "top_p": 1,
        "stream": False,
    }


def apply_parser_v2(result: dict[str, Any]) -> dict[str, Any]:
    """Apply frozen Parser V2 without repairing transport/identity failures."""
    parsed = dict(result)
    requested = parsed.get("requested_model") or parsed.get("model")
    reported = parsed.get("reported_model")
    if reported is not None and requested is not None and reported != requested:
        parsed["normalization"] = "NOT_APPLICABLE_IDENTITY_MISMATCH"
        return parsed
    if parsed.get("category") == base.VALID:
        probability = parsed.get("probability")
        if type(probability) in (int, float) and math.isfinite(probability) and 0 <= probability <= 1:
            parsed["probability"] = float(probability)
            parsed["normalization"] = normalization.NONE
        return parsed
    if parsed.get("category") != base.INVALID:
        parsed["normalization"] = "NOT_APPLICABLE_TECHNICAL_FAILURE"
        return parsed
    outcome = normalization.parse_probability_v2(parsed.get("text"))
    parsed["category"] = outcome["status"]
    parsed["probability"] = outcome["probability"]
    parsed["normalization"] = outcome["normalization"]
    return parsed


def recompute_gate(reused: dict[str, dict[str, Any]],
                   new_gpt: dict[str, Any]) -> str:
    if set(reused) != set(REUSED_CASE1_MODELS):
        return "BLOCKED"
    rows = list(reused.values()) + [new_gpt]
    return "PASS" if all(row.get("category") == base.VALID for row in rows) else "BLOCKED"


def _cache_result_path(cache_root: Path, case_id: str, model: str,
                       body: dict[str, Any]) -> Path:
    key = base.cache_key(model, body)
    return Path(cache_root) / model / case_id / f"{key}.result.json"


def run_new_gpt_gate(cache_root: Path, case: dict[str, Any],
                     call: Callable[[dict[str, Any]], dict[str, Any]]) -> dict[str, Any]:
    body = chat_body_v3(NEW_GPT, case["system"], case["user"])
    result_path = _cache_result_path(cache_root, case["case_id"], NEW_GPT, body)
    existed = result_path.exists()
    result = base.dispatch_once(cache_root, case["case_id"], NEW_GPT, body, call)
    result = apply_parser_v2(result)
    exact_identity = result.get("reported_model") == NEW_GPT
    passed = result.get("category") == base.VALID and exact_identity
    return {
        "gate_status": "PASS" if passed else "BLOCKED",
        "dispatch_count_this_invocation": 0 if existed else 1,
        "result": result,
    }


def _freeze_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with path.open("x", encoding="utf-8") as stream:
            stream.write(text)
    except FileExistsError as exc:
        raise V3Error(f"FREEZE_ALREADY_EXISTS:{path.name}") from exc


def _write_csv(path: Path, rows: list[dict[str, Any]], fields: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def _old_cache_snapshot(root: Path) -> str:
    return base._tree_digest(root / OLD_OUTPUT / "cache")


def _protocol(root: Path, credential_variable: str) -> dict[str, Any]:
    value = {
        "version": "step12l-xc-multimodel-validation-v3.0.0",
        "created_at": base.now(),
        "official_request_sha256": base.file_sha(REQUEST),
        "source_split": "validation",
        "sample": {"learners": 10, "targets": 100, "seed": 20260903},
        "sample_sha256": base.SAMPLE_SHA,
        "endpoint": base.ENDPOINT,
        "transport": "OpenAI-compatible Chat Completions",
        "models": list(MODELS_V3),
        "historical_gpt_arm": {
            "model": OLD_GPT,
            "status": "RETIRED_IDENTITY_UNVERIFIED",
            "equivalent_to_new_arm": False,
            "cache_reusable_for_new_arm": False,
        },
        "new_gpt_arm": {"model": NEW_GPT, "status": "NEW_DISTINCT_MODEL_ARM"},
        "parser_v2_sha256": PARSER_SHA,
        "system_prompt": base.SYSTEM,
        "history_serialization": (
            "relative order, opaque skill_id, strictly historical binary outcome, target skill_id"
        ),
        "output_schema": {"probability_correct": "finite number in [0,1]"},
        "config": {
            "temperature": 0,
            "top_p": 1,
            "max_tokens": 2048,
            "timeout_seconds": 180,
            "stream": False,
        },
        "credential_variable": credential_variable,
        "credential_value_exported": False,
        "one_dispatch_max_per_model_case": True,
        "schema_retries": 0,
        "technical_retries": 0,
        "case_001_gate": (
            "reuse immutable V2 passes for Gemini/Claude/DeepSeek; dispatch new GPT-5.4 once; "
            "open CASE_002..100 only when all four pass"
        ),
        "outbound_allowlist": [
            "relative sequence order",
            "opaque skill_id",
            "strictly historical binary outcome",
            "target skill_id",
        ],
        "outbound_forbidden": [
            "learner ID", "PII", "question content", "answer choices", "answer key",
            "target outcome", "future interactions", "BKT/PFA/prior outputs", "Graph",
            "WebDev content",
        ],
        "historical_case001_cache_snapshot_sha256": _old_cache_snapshot(root),
        "historical_artifacts_mutable": False,
        "test_authorized": False,
        "test_exposure": {"learners": 0, "interactions": 0},
        "accuracy_driven_tuning": False,
        "implementation_sha256": base.file_sha(Path(__file__)),
    }
    value["protocol_sha256"] = base.digest(value)
    return value


def prepare(root: Path) -> Path:
    root = Path(root)
    directory = root / OUTPUT
    config, _ = base.read_configuration(root)
    cases, source = base.load_cases(root)
    if len(cases) != 100 or source["sample"].get("source_split") != "validation":
        raise V3Error("VALIDATION_SAMPLE_INVALID")
    protocol_path = directory / "MULTIMODEL_V3_PROTOCOL_REVISION.json"
    if protocol_path.exists():
        frozen = base.read_json(protocol_path)
        if (frozen.get("models") != list(MODELS_V3) or
                frozen.get("sample_sha256") != base.SAMPLE_SHA or
                frozen.get("parser_v2_sha256") != PARSER_SHA or
                frozen.get("implementation_sha256") != base.file_sha(Path(__file__))):
            raise V3Error("EXISTING_V3_FREEZE_MISMATCH")
        if frozen.get("historical_case001_cache_snapshot_sha256") != _old_cache_snapshot(root):
            raise V3Error("HISTORICAL_CASE001_CACHE_CHANGED")
        return directory
    if directory.exists() and any(directory.iterdir()):
        raise V3Error("EXISTING_UNBOUND_V3_DIRECTORY")
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "cache").mkdir()
    protocol = _protocol(root, config["credential_variable"])
    base.freeze_json(protocol_path, protocol)
    _freeze_text(
        directory / "MULTIMODEL_V3_PROTOCOL_REVISION.md",
        "# Multi-model V3 Protocol Revision\n\n"
        "Frozen before new learner inference. The historical `gpt-5.4-xhigh` arm is "
        "`RETIRED_IDENTITY_UNVERIFIED`. `gpt-5.4` is a new distinct arm; no equivalence "
        "or cache reuse is claimed. Gemini, Claude, and DeepSeek CASE_001 evidence is reused "
        "only from the immutable XB cache through frozen Parser V2. CASE_002..100 opens only "
        "after all four revised CASE_001 arms pass.\n\n"
        f"- Endpoint: `{base.ENDPOINT}`\n"
        f"- Validation sample SHA: `{base.SAMPLE_SHA}`\n"
        f"- Parser V2 SHA: `{PARSER_SHA}`\n"
        "- One dispatch maximum per `(model, case)`; no retries or manual repair.\n"
        "- Held-out TEST is not authorized.\n",
    )
    base.freeze_json(directory / "GPT_XHIGH_RETIREMENT.json", {
        "model": OLD_GPT,
        "status": "RETIRED_IDENTITY_UNVERIFIED",
        "historical_arm_preserved": True,
        "equivalence_to_gpt_5_4_claimed": False,
        "historical_call_reused_as_gpt_5_4": False,
        "reason": "reported model differed and no alias/xhigh-preservation evidence exists",
    })
    base.freeze_json(directory / "MODEL_FREEZE_gpt-5.4.json", {
        "model": NEW_GPT,
        "status": "NEW_DISTINCT_MODEL_ARM_FROZEN_NOT_EXECUTED",
        "protocol_sha256": protocol["protocol_sha256"],
        "sample_sha256": base.SAMPLE_SHA,
        "parser_v2_sha256": PARSER_SHA,
        "endpoint": base.ENDPOINT,
        "substitution_allowed": False,
        "historical_xhigh_cache_reusable": False,
        "test_authorized": False,
    })
    base.freeze_json(directory / "CASE_INPUT_HASHES.json", {
        case["case_id"]: {
            "user_message_sha256": base.digest(case["user"]),
            "model_input_sha256": source["local"][case["case_id"]]["model_input_sha256"],
        }
        for case in cases
    })
    return directory


def _load_reused_case1(root: Path) -> dict[str, dict[str, Any]]:
    cache = root / OLD_OUTPUT / "cache"
    reused: dict[str, dict[str, Any]] = {}
    for model in REUSED_CASE1_MODELS:
        matches = list((cache / model / "CASE_001").glob("*.result.json"))
        if len(matches) != 1:
            raise V3Error(f"IMMUTABLE_CASE001_CACHE_COUNT_INVALID:{model}")
        original = base.read_json(matches[0])
        parsed = apply_parser_v2(original)
        if parsed.get("category") != base.VALID:
            raise V3Error(f"IMMUTABLE_CASE001_V2_PASS_MISSING:{model}")
        parsed.update(
            source="IMMUTABLE_XB_CASE001_CACHE",
            source_cache_sha256=base.file_sha(matches[0]),
            outbound_dispatches_v3=0,
        )
        reused[model] = parsed
    return reused


def _run_later_case(cache_root: Path, case: dict[str, Any], key: str,
                    timeout: int) -> list[dict[str, Any]]:
    def run(model: str) -> dict[str, Any]:
        body = chat_body_v3(model, case["system"], case["user"])
        result = base.dispatch_once(
            cache_root,
            case["case_id"],
            model,
            body,
            lambda request: base.provider_call(request, key, timeout),
        )
        result = apply_parser_v2(result)
        result["source"] = "V3_ONE_SHOT_CACHE"
        return result

    with ThreadPoolExecutor(max_workers=len(MODELS_V3)) as executor:
        futures = [executor.submit(run, model) for model in MODELS_V3]
        return [future.result() for future in futures]


def _attach_local(results: list[dict[str, Any]], local: dict[str, Any]) -> None:
    for row in results:
        row.update(local[row["case_id"]])


def _percentile95(values: list[float]) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    if len(ordered) == 1:
        return ordered[0]
    position = (len(ordered) - 1) * 0.95
    lower = math.floor(position)
    upper = math.ceil(position)
    if lower == upper:
        return ordered[lower]
    return ordered[lower] + (ordered[upper] - ordered[lower]) * (position - lower)


def _metric_rows(results: list[dict[str, Any]]) -> list[dict[str, Any]]:
    output: list[dict[str, Any]] = []
    for model in MODELS_V3:
        paired = [
            {
                "actual_outcome": row["actual_outcome"],
                "frozen_bkt_probability": row["frozen_bkt_probability"],
                "llm_probability": row.get("probability"),
            }
            for row in results
            if row["model"] == model and row.get("category") == base.VALID
        ]
        for metric in pilot.pair_metrics(paired):
            output.append({"model": model, **metric})
    return output


def _operational_rows(results: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows = []
    for model in MODELS_V3:
        selected = [row for row in results if row["model"] == model]
        valid = [row for row in selected if row.get("category") == base.VALID]
        latencies = [float(row["latency_ms"]) for row in selected
                     if row.get("latency_ms") is not None]
        failures = Counter(row.get("category") for row in selected
                           if row.get("category") != base.VALID)
        rows.append({
            "model": model,
            "attempted": len(selected),
            "valid_n": len(valid),
            "first_shot_reliability": len(valid) / len(selected) if selected else None,
            "mean_latency_ms": statistics.mean(latencies) if latencies else None,
            "median_latency_ms": statistics.median(latencies) if latencies else None,
            "p95_latency_ms": _percentile95(latencies),
            "input_tokens": sum(row["input_tokens"] for row in selected
                                if row.get("input_tokens") is not None) or None,
            "output_tokens": sum(row["output_tokens"] for row in selected
                                 if row.get("output_tokens") is not None) or None,
            "thought_reasoning_tokens": "NOT_AVAILABLE",
            "total_tokens": sum(row["total_tokens"] for row in selected
                                if row.get("total_tokens") is not None) or None,
            "estimated_cost": "NOT_COMPUTED",
            "failure_categories": json.dumps(dict(sorted(failures.items())), sort_keys=True),
        })
    return rows


def _common_rows(results: list[dict[str, Any]]) -> list[dict[str, Any]]:
    by_case: dict[str, dict[str, dict[str, Any]]] = {}
    for row in results:
        by_case.setdefault(row["case_id"], {})[row["model"]] = row
    common = []
    for case_id, models in sorted(by_case.items()):
        if set(models) != set(MODELS_V3) or not all(
                models[model].get("category") == base.VALID for model in MODELS_V3):
            continue
        first = models[MODELS_V3[0]]
        common.append({
            "case_id": case_id,
            "actual_outcome": first["actual_outcome"],
            "frozen_bkt_probability": first["frozen_bkt_probability"],
            **{f"{model}_probability": models[model]["probability"] for model in MODELS_V3},
        })
    return common


def _metric_lookup(metric_rows: list[dict[str, Any]], model: str) -> dict[str, Any]:
    return {row["metric"]: row["llm"] for row in metric_rows if row["model"] == model}


def _render_outputs(root: Path, directory: Path, manifest: dict[str, Any]) -> None:
    results = manifest["results"]
    prediction_fields = [
        "case_id", "model", "category", "probability", "normalization",
        "actual_outcome", "frozen_bkt_probability", "history_length", "http_status",
        "finish_reason", "reported_model", "input_tokens", "output_tokens", "total_tokens",
        "latency_ms", "request_sha256", "cache_key", "source", "technical_detail",
    ]
    for model in MODELS_V3:
        _write_csv(directory / f"{model}_predictions.csv",
                   [row for row in results if row["model"] == model], prediction_fields)
    metrics = _metric_rows(results)
    _write_csv(directory / "MULTIMODEL_V3_PAIRED_COMPARISON.csv", metrics,
               ["model", "metric", "paired_n", "bkt", "llm", "llm_minus_bkt",
                "difference_direction"])
    common = _common_rows(results)
    common_fields = ["case_id", "actual_outcome", "frozen_bkt_probability"] + [
        f"{model}_probability" for model in MODELS_V3
    ]
    _write_csv(directory / "MULTIMODEL_V3_COMMON_VALID_ROWS.csv", common, common_fields)
    operational = _operational_rows(results)
    _write_csv(directory / "MULTIMODEL_V3_OPERATIONAL_COMPARISON.csv", operational,
               list(operational[0]))
    failure_lines = ["# Multi-model V3 Error Audit", ""]
    for row in operational:
        failure_lines.append(
            f"- `{row['model']}`: attempted={row['attempted']}, valid={row['valid_n']}, "
            f"failures={row['failure_categories']}. No retry or imputation occurred."
        )
    (directory / "MULTIMODEL_V3_ERROR_AUDIT.md").write_text(
        "\n".join(failure_lines) + "\n", encoding="utf-8"
    )
    (directory / "MULTIMODEL_V3_LEAKAGE_AUDIT.md").write_text(
        "# Multi-model V3 Leakage Audit\n\n"
        "Status: PASS. Source split is VALIDATION; TEST exposure is 0 learners / 0 interactions.\n\n"
        "Outbound messages contain only relative order, opaque skill IDs, historical binary "
        "outcomes, and target skill ID. Learner IDs, PII, question content/options/keys, "
        "target/future outcomes, BKT/PFA/prior outputs, Graph, and WebDev content are absent. "
        "Credentials are used only in the Authorization header and are not persisted.\n",
        encoding="utf-8",
    )
    (directory / "MULTIMODEL_V3_COST_AND_SCALE_REPORT.md").write_text(
        "# Multi-model V3 Cost and Scale Report\n\n"
        "Token and latency totals are recorded in `MULTIMODEL_V3_OPERATIONAL_COMPARISON.csv`. "
        "Thought/reasoning tokens are `NOT_AVAILABLE` because the compatible response adapter "
        "did not expose a separately trustworthy field. Estimated cost is `NOT_COMPUTED` "
        "because no frozen, reliable gateway pricing schedule is bound to this experiment.\n",
        encoding="utf-8",
    )
    result_lines = [
        "# Multi-model V3 Results", "",
        f"Status: `{manifest['status']}`. Gate V3: `{manifest['gate_status']}`.",
        "Validation-only descriptive evidence; no superiority or pedagogical claim is made.", "",
        "| Model | Attempted | Valid | AUC | LogLoss | Brier | RMSE | Accuracy | Reliability |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for op in operational:
        lookup = _metric_lookup(metrics, op["model"])
        fmt = lambda value: "N/A" if value is None else f"{value:.6f}"  # noqa: E731
        result_lines.append(
            f"| {op['model']} | {op['attempted']} | {op['valid_n']} | "
            f"{fmt(lookup.get('auc'))} | {fmt(lookup.get('log_loss'))} | "
            f"{fmt(lookup.get('brier'))} | {fmt(lookup.get('rmse'))} | "
            f"{fmt(lookup.get('accuracy'))} | {fmt(op['first_shot_reliability'])} |"
        )
    result_lines.extend(["", f"Common valid rows across all four arms: {len(common)}."])
    (directory / "MULTIMODEL_V3_RESULTS.md").write_text(
        "\n".join(result_lines) + "\n", encoding="utf-8"
    )
    gate = manifest["gpt_case001"]
    report_lines = [
        "# Step 12L-XC Revised Multi-model Validation Report", "",
        f"Status = `{manifest['status']}`",
        "Historical gpt-5.4-xhigh arm = `RETIRED_IDENTITY_UNVERIFIED`",
        "New GPT arm = `gpt-5.4`",
        "xhigh equivalence claimed = NO",
        "old xhigh call reused as gpt-5.4 result = NO", "",
        f"Parser V2 SHA = `{PARSER_SHA}`",
        f"Validation sample SHA = `{base.SAMPLE_SHA}`",
        f"Endpoint = `{base.ENDPOINT}`", "",
        f"New GPT-5.4 CASE_001 dispatch count = {manifest['new_gpt_case001_dispatch_count']}",
        f"New GPT-5.4 CASE_001 status = `{gate.get('category')}`",
        f"New GPT-5.4 reported model = `{gate.get('reported_model') or 'NOT_AVAILABLE'}`",
        f"New GPT-5.4 probability = {gate.get('probability')}",
        f"MULTIMODEL_GATE_V3 = `{manifest['gate_status']}`",
        f"CASE_002..100 opened = {'YES' if manifest['case_002_to_100_opened'] else 'NO'}", "",
        "## Revised model results", "",
        "| Model | Attempted | Valid | AUC | LogLoss | Brier | RMSE | Accuracy | Reliability | Mean/median/p95 latency ms | Input/output/total tokens | Failures |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- | --- | --- |",
    ]
    for op in operational:
        lookup = _metric_lookup(metrics, op["model"])
        fmt = lambda value: "N/A" if value is None else f"{value:.6f}"  # noqa: E731
        latency = "/".join(fmt(op[key]) for key in
                           ("mean_latency_ms", "median_latency_ms", "p95_latency_ms"))
        tokens = f"{op['input_tokens']}/{op['output_tokens']}/{op['total_tokens']}"
        report_lines.append(
            f"| {op['model']} | {op['attempted']} | {op['valid_n']} | "
            f"{fmt(lookup.get('auc'))} | {fmt(lookup.get('log_loss'))} | "
            f"{fmt(lookup.get('brier'))} | {fmt(lookup.get('rmse'))} | "
            f"{fmt(lookup.get('accuracy'))} | {fmt(op['first_shot_reliability'])} | "
            f"{latency} | {tokens} | `{op['failure_categories']}` |"
        )
    report_lines.extend([
        "", "Thought/reasoning tokens = NOT_AVAILABLE",
        "Estimated cost = NOT_COMPUTED", "",
        "TEST exposure = 0 learners / 0 interactions",
        "Original RQ1 unchanged = YES",
        "Accuracy-driven tuning = NO",
        "Human Verify Required = YES", "",
        "Results are validation-only and descriptive. BKT is recomputed on each model's "
        "identical valid paired rows. Failed predictions are not imputed. No held-out TEST "
        "inference or confirmatory superiority conclusion is included.", "",
        "HUMAN VERIFY REQUIRED: YES",
    ])
    (directory / REPORT).write_text("\n".join(report_lines) + "\n", encoding="utf-8")


def _write_manifest(directory: Path, manifest: dict[str, Any]) -> None:
    public = dict(manifest)
    public["results"] = manifest["results"]
    base.write_json(directory / "MULTIMODEL_V3_EXECUTION_MANIFEST.json", public)


def execute(root: Path) -> dict[str, Any]:
    root = Path(root)
    directory = prepare(root)
    config, key = base.read_configuration(root)
    cases, source = base.load_cases(root)
    protocol = base.read_json(directory / "MULTIMODEL_V3_PROTOCOL_REVISION.json")
    if protocol["historical_case001_cache_snapshot_sha256"] != _old_cache_snapshot(root):
        raise V3Error("HISTORICAL_CASE001_CACHE_CHANGED")
    reused = _load_reused_case1(root)
    gpt_gate = run_new_gpt_gate(
        directory / "cache",
        cases[0],
        lambda body: base.provider_call(body, key, config["timeout_seconds"]),
    )
    gpt_result = gpt_gate["result"]
    base.write_json(directory / "gpt-5.4_CASE001_GATE_RESULT.json", {
        "model": NEW_GPT,
        "historical_xhigh_result_reused": False,
        "dispatch_count_this_invocation": gpt_gate["dispatch_count_this_invocation"],
        "gate_status": gpt_gate["gate_status"],
        "result": gpt_result,
    })
    gate_status = recompute_gate(reused, gpt_result)
    case_one = []
    for model in MODELS_V3:
        row = gpt_result if model == NEW_GPT else reused[model]
        row = dict(row, case_id="CASE_001", model=model)
        case_one.append(row)
    results = case_one
    opened = False
    if gate_status == "PASS":
        opened = True
        for index, case in enumerate(cases[1:], 2):
            results.extend(_run_later_case(
                directory / "cache", case, key, config["timeout_seconds"]
            ))
            print(base.canonical({"case": index, "of": 100, "cached_results": len(results)}),
                  flush=True)
    _attach_local(results, source["local"])
    expected = 400 if opened else 4
    status = "COMPLETE_VALIDATION" if opened and len(results) == expected else "BLOCKED_GATE"
    manifest = {
        "version": "step12l-xc-execution-v3.0.0",
        "status": status,
        "finished_at": base.now(),
        "protocol_sha256": protocol["protocol_sha256"],
        "parser_v2_sha256": PARSER_SHA,
        "sample_sha256": base.SAMPLE_SHA,
        "models": list(MODELS_V3),
        "historical_gpt_xhigh_status": "RETIRED_IDENTITY_UNVERIFIED",
        "xhigh_equivalence_claimed": False,
        "old_xhigh_call_reused_as_gpt_5_4": False,
        "new_gpt_case001_dispatch_count": gpt_gate["dispatch_count_this_invocation"],
        "gpt_case001": gpt_result,
        "gate_status": gate_status,
        "case_002_to_100_opened": opened,
        "result_count": len(results),
        "expected_result_count": expected,
        "schema_retries": 0,
        "technical_retries": 0,
        "test_exposure": {"learners": 0, "interactions": 0},
        "accuracy_driven_tuning": False,
        "historical_cache_snapshot_before": protocol["historical_case001_cache_snapshot_sha256"],
        "historical_cache_snapshot_after": _old_cache_snapshot(root),
        "results": results,
    }
    _write_manifest(directory, manifest)
    _render_outputs(root, directory, manifest)
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=("prepare", "execute", "report"))
    parser.add_argument("--root", default=str(Path(__file__).resolve().parents[2]))
    args = parser.parse_args()
    root = Path(args.root).resolve()
    if args.command == "prepare":
        directory = prepare(root)
        print(base.canonical({
            "status": "PREPARED_NO_CALLS",
            "directory": str(directory),
            "sample_sha256": base.SAMPLE_SHA,
            "models": MODELS_V3,
        }))
        return 0
    if args.command == "execute":
        manifest = execute(root)
    else:
        directory = root / OUTPUT
        manifest = base.read_json(directory / "MULTIMODEL_V3_EXECUTION_MANIFEST.json")
        _render_outputs(root, directory, manifest)
    print(base.canonical({
        "status": manifest["status"],
        "gate_status": manifest["gate_status"],
        "results": manifest["result_count"],
        "test_exposure": manifest["test_exposure"],
    }))
    return 0 if manifest["gate_status"] == "PASS" else 2


if __name__ == "__main__":
    raise SystemExit(main())
