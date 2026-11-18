"""Step 12M offline full-TEST feasibility and pre-test arm planning.

This module performs no network operation and never materializes held-out
target-level evidence. It writes aggregate prompt-length and operational
projections only.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import statistics
from collections import Counter
from pathlib import Path
from typing import Any

from research_plan.final_experiments import rq1_llm_chat_gate as base
from research_plan.final_experiments import rq1_llm_multimodel_v3 as v3
from research_plan.final_experiments import rq1_llm_pilot as pilot


OUTPUT = Path("final_research/rq1_llm_baseline/pretest_feasibility_step12m")
SOURCE = Path("final_research/rq1_llm_baseline/multimodel_validation_v3")
REQUEST = Path(
    "artifacts/local"
    "STEP_12M_FULL_TEST_FEASIBILITY_AND_ARM_SELECTION_CODEX_REQUEST.md"
)
REPORT = "STEP_12M_FULL_TEST_FEASIBILITY_AND_ARM_SELECTION_REPORT.md"
TEST_TARGETS = 47_921
TEST_LEARNERS = 625
PROJECTION_LABEL = "OPERATIONAL PROJECTION FROM 100-CASE VALIDATION - NOT A GUARANTEE"
FAILURE_FIELDS = (
    base.CREDENTIAL,
    base.HTTP_ERROR,
    base.MODEL_UNAVAILABLE,
    base.RATE_LIMIT,
    base.TIMEOUT,
    base.EXHAUSTED,
    base.INVALID,
)


class FeasibilityError(RuntimeError):
    pass


def _number(value: str | None) -> float | None:
    if value is None or value == "":
        return None
    return float(value)


def _quantile(values: list[int], q: float) -> float:
    ordered = sorted(values)
    position = (len(ordered) - 1) * q
    lower, upper = math.floor(position), math.ceil(position)
    if lower == upper:
        return float(ordered[lower])
    return ordered[lower] + (ordered[upper] - ordered[lower]) * (position - lower)


def _distribution(values: list[int]) -> dict[str, Any]:
    if not values:
        raise FeasibilityError("EMPTY_DISTRIBUTION")
    return {
        "n": len(values),
        "min": min(values),
        "p25": _quantile(values, 0.25),
        "median": _quantile(values, 0.5),
        "p75": _quantile(values, 0.75),
        "p95": _quantile(values, 0.95),
        "max": max(values),
        "mean": statistics.mean(values),
        "total": sum(values),
    }


def aggregate_test_prompt_proxy(root: Path) -> dict[str, Any]:
    """Compute exact prompt character counts without persisting TEST rows.

    Outcome values are not read by this calculation. Historical binary values
    are one character in either state, so the canonical line length is exact
    with a constant placeholder.
    """
    frame, audit = pilot.audit_assets(root)
    history_lengths: list[int] = []
    prompt_chars: list[int] = []
    system_chars = len(base.SYSTEM)
    header_chars = len("Historical interactions:")
    target_label_chars = len("Target skill:")
    for _, learner in frame.groupby("student_id", sort=True):
        learner = learner.sort_values("interaction_order")
        prior_count = 0
        prior_line_chars = 0
        for _, event in learner.groupby("event_sequence_index", sort=False):
            event = event.sort_values("interaction_order")
            for row in event.itertuples():
                # Lines are: header, N history lines, blank, target label, target skill.
                line_count = prior_count + 4
                user_chars = (
                    header_chars
                    + prior_line_chars
                    + target_label_chars
                    + len(base._skill(int(row.skill_id)))
                    + (line_count - 1)  # newline separators
                )
                history_lengths.append(prior_count)
                prompt_chars.append(system_chars + user_chars)
            for row in event.itertuples():
                prior_count += 1
                prior_line_chars += len(
                    f"{prior_count}. skill={base._skill(int(row.skill_id))}, correct=0"
                )
    if len(prompt_chars) != TEST_TARGETS or frame.student_id.nunique() != TEST_LEARNERS:
        raise FeasibilityError("FROZEN_TEST_PROXY_COUNTS_MISMATCH")
    return {
        "method": (
            "exact canonical system+user character count; no chat-envelope/tokenizer overhead; "
            "historical outcome values not read because binary values have equal string length"
        ),
        "provider_independent": True,
        "target_level_artifacts_persisted": False,
        "target_outcomes_used_for_projection_or_selection": False,
        "test_targets": TEST_TARGETS,
        "test_learners": TEST_LEARNERS,
        "history_length": _distribution(history_lengths),
        "prompt_characters": _distribution(prompt_chars),
        "dataset_sha256": audit["dataset_sha256"],
        "frozen_bkt_predictions_sha256": audit["frozen_bkt_predictions_sha256"],
    }


def load_validation_observations(root: Path) -> dict[str, dict[str, Any]]:
    cases, _ = base.load_cases(root)
    chars = {case["case_id"]: len(case["system"]) + len(case["user"]) for case in cases}
    output: dict[str, dict[str, Any]] = {}
    for model in v3.MODELS_V3:
        path = root / SOURCE / f"{model}_predictions.csv"
        with path.open(encoding="utf-8", newline="") as stream:
            rows = list(csv.DictReader(stream))
        if len(rows) != 100:
            raise FeasibilityError(f"VALIDATION_ROW_COUNT_INVALID:{model}")
        failures = Counter(row["category"] for row in rows if row["category"] != base.VALID)
        valid = sum(row["category"] == base.VALID for row in rows)
        latencies = [_number(row["latency_ms"]) for row in rows]
        latencies = [value for value in latencies if value is not None]
        with_usage = [row for row in rows if _number(row["input_tokens"]) is not None]
        input_tokens = sum(int(float(row["input_tokens"])) for row in with_usage)
        prompt_chars_with_usage = sum(chars[row["case_id"]] for row in with_usage)
        output_tokens = sum(int(float(row["output_tokens"])) for row in rows
                            if _number(row["output_tokens"]) is not None)
        reported = {row["reported_model"] for row in rows if row["reported_model"]}
        output[model] = {
            "attempted": len(rows),
            "valid": valid,
            "reliability": valid / len(rows),
            "mean_latency_ms": statistics.mean(latencies),
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "prompt_chars_with_usage": prompt_chars_with_usage,
            "usage_observed_rows": len(with_usage),
            "failures": dict(sorted(failures.items())),
            "schema_failure_rate": failures.get(base.INVALID, 0) / len(rows),
            "identity_exact": all(value == model for value in reported) and bool(reported),
            "reported_models": sorted(reported),
        }
    return output


def project_model(model: str, validation: dict[str, Any], test_targets: int,
                  test_prompt_chars: int) -> dict[str, Any]:
    attempted = validation["attempted"]
    ratio = validation["input_tokens"] / validation["prompt_chars_with_usage"]
    projected_input = round(test_prompt_chars * ratio)
    projected_output = round(validation["output_tokens"] / attempted * test_targets)
    row: dict[str, Any] = {
        "scope": "single_model",
        "model_or_suite": model,
        "models": model,
        "projection_label": PROJECTION_LABEL,
        "validation_attempted": attempted,
        "validation_valid": validation["valid"],
        "validation_reliability": validation["valid"] / attempted,
        "input_token_per_prompt_character_ratio": ratio,
        "input_token_ratio_observed_rows": validation.get("usage_observed_rows", attempted),
        "projected_base_dispatches": test_targets,
        "projected_input_tokens": projected_input,
        "projected_output_tokens": projected_output,
        "projected_total_tokens": projected_input + projected_output,
        "projected_serial_seconds": validation["mean_latency_ms"] / 1000 * test_targets,
        "projected_first_shot_valid": round(validation["valid"] / attempted * test_targets),
        "estimated_cost": "NOT_COMPUTED",
        "cost_reason": "no frozen trustworthy gateway price source",
        "schema_failure_rate": validation.get(
            "schema_failure_rate", validation.get("failures", {}).get(base.INVALID, 0) / attempted
        ),
        "identity_exact": validation.get("identity_exact", True),
    }
    row["projected_serial_hours"] = row["projected_serial_seconds"] / 3600
    row["projected_serial_days"] = row["projected_serial_hours"] / 24
    for category in FAILURE_FIELDS:
        observed = validation["failures"].get(category, 0)
        row[f"projected_failure_{category}"] = round(observed / attempted * test_targets)
    return row


def combine_projection(name: str, rows: list[dict[str, Any]]) -> dict[str, Any]:
    combined = {
        "scope": "combined_suite",
        "model_or_suite": name,
        "models": "+".join(row.get("models", row.get("model_or_suite", "")) for row in rows),
        "projection_label": PROJECTION_LABEL,
        "validation_attempted": sum(row.get("validation_attempted", 0) for row in rows),
        "validation_valid": sum(row.get("validation_valid", 0) for row in rows),
        "validation_reliability": None,
        "input_token_per_prompt_character_ratio": None,
        "input_token_ratio_observed_rows": sum(row.get("input_token_ratio_observed_rows", 0)
                                                for row in rows),
        "projected_base_dispatches": sum(row["projected_base_dispatches"] for row in rows),
        "projected_input_tokens": sum(row["projected_input_tokens"] for row in rows),
        "projected_output_tokens": sum(row["projected_output_tokens"] for row in rows),
        "projected_total_tokens": sum(row["projected_total_tokens"] for row in rows),
        "projected_serial_seconds": sum(row["projected_serial_seconds"] for row in rows),
        "projected_first_shot_valid": sum(row["projected_first_shot_valid"] for row in rows),
        "estimated_cost": "NOT_COMPUTED",
        "cost_reason": "no frozen trustworthy gateway price source",
        "schema_failure_rate": None,
        "identity_exact": all(row.get("identity_exact", False) for row in rows),
    }
    combined["projected_serial_hours"] = combined["projected_serial_seconds"] / 3600
    combined["projected_serial_days"] = combined["projected_serial_hours"] / 24
    for category in FAILURE_FIELDS:
        key = f"projected_failure_{category}"
        combined[key] = sum(row.get(key, 0) for row in rows)
    return combined


def rank_by_technical_criteria(rows: list[dict[str, Any]]) -> list[str]:
    """Rank by pre-test technical fields only; predictive metrics are absent."""
    ordered = sorted(
        rows,
        key=lambda row: (
            -float(row["validation_reliability"]),
            float(row["schema_failure_rate"]),
            not bool(row["identity_exact"]),
            int(row["projected_total_tokens"]),
            row["model"],
        ),
    )
    return [row["model"] for row in ordered]


def _write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    fields = list(rows[0])
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def _integer(value: Any) -> str:
    return f"{int(round(float(value))):,}"


def _projection_table(rows: list[dict[str, Any]]) -> str:
    lines = [
        "| Model/suite | Validation reliability | Calls | Input tokens | Output tokens | Total tokens | Serial days | Expected valid | Expected failures | Cost |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |",
    ]
    for row in rows:
        reliability = row.get("validation_reliability")
        reliability_text = "N/A" if reliability is None else f"{float(reliability):.3f}"
        failures = row["projected_base_dispatches"] - row["projected_first_shot_valid"]
        lines.append(
            f"| {row['model_or_suite']} | {reliability_text} | "
            f"{_integer(row['projected_base_dispatches'])} | "
            f"{_integer(row['projected_input_tokens'])} | {_integer(row['projected_output_tokens'])} | "
            f"{_integer(row['projected_total_tokens'])} | {row['projected_serial_days']:.2f} | "
            f"{_integer(row['projected_first_shot_valid'])} | {_integer(failures)} | "
            f"{row['estimated_cost']} |"
        )
    return "\n".join(lines)


def generate(root: Path) -> dict[str, Any]:
    root = Path(root)
    directory = root / OUTPUT
    directory.mkdir(parents=True, exist_ok=True)
    source_manifest = base.read_json(root / SOURCE / "MULTIMODEL_V3_EXECUTION_MANIFEST.json")
    if source_manifest.get("status") != "COMPLETE_VALIDATION" or source_manifest.get("gate_status") != "PASS":
        raise FeasibilityError("V3_VALIDATION_NOT_COMPLETE")
    if source_manifest.get("test_exposure") != {"learners": 0, "interactions": 0}:
        raise FeasibilityError("PREEXISTING_TEST_EXPOSURE_INVALID")
    proxy = aggregate_test_prompt_proxy(root)
    validation = load_validation_observations(root)
    model_rows = [
        project_model(model, validation[model], TEST_TARGETS,
                      proxy["prompt_characters"]["total"])
        for model in v3.MODELS_V3
    ]
    for row in model_rows:
        row["model"] = row["model_or_suite"]
    by_model = {row["model"]: row for row in model_rows}
    all_four = combine_projection("ALL_FOUR", model_rows)
    stable_pair = combine_projection(
        "GEMINI_PLUS_CLAUDE",
        [by_model["gemini-3.7-flash"], by_model["claude-sonnet-4-6"]],
    )
    csv_rows = model_rows + [all_four, stable_pair]
    _write_csv(directory / "FULL_TEST_OPERATIONAL_PROJECTION.csv", csv_rows)
    base.write_json(directory / "OFFLINE_TEST_INPUT_LENGTH_AUDIT.json", {
        "created_at": base.now(),
        "status": "PASS_OFFLINE_AGGREGATE_ONLY",
        "new_learner_inference_calls": 0,
        "test_external_exposure": {"learners": 0, "interactions": 0},
        "aggregate_proxy": proxy,
    })
    projection_md = (
        "# Full-Test Operational Projection\n\n"
        f"**{PROJECTION_LABEL}**\n\n"
        "No API call occurred. Projected input tokens use the actual aggregate canonical TEST "
        "prompt-character burden and each model's observed validation token/character ratio. "
        "Output tokens, reliability, failures, and latency extrapolate the 100-case validation. "
        "Gateway tokenizer, output, latency, and failure behavior may change; this is not a guarantee.\n\n"
        + _projection_table(csv_rows)
        + "\n\n## Offline TEST input-length proxy\n\n"
        f"- Targets: {TEST_TARGETS:,}; learners: {TEST_LEARNERS:,}.\n"
        f"- History length mean/median/p95/max: {proxy['history_length']['mean']:.2f} / "
        f"{proxy['history_length']['median']:.0f} / {proxy['history_length']['p95']:.0f} / "
        f"{proxy['history_length']['max']}.\n"
        f"- Prompt characters mean/median/p95/max: {proxy['prompt_characters']['mean']:.2f} / "
        f"{proxy['prompt_characters']['median']:.0f} / {proxy['prompt_characters']['p95']:.0f} / "
        f"{proxy['prompt_characters']['max']}.\n"
        "- No target-level row, learner ID, skill ID, history, prediction, or outcome was persisted.\n"
        "- Cost: NOT_COMPUTED; no frozen trustworthy gateway price source exists.\n"
    )
    (directory / "FULL_TEST_OPERATIONAL_PROJECTION.md").write_text(projection_md, encoding="utf-8")
    (directory / "VALIDATION_FAILURE_MECHANISM_AUDIT.md").write_text(
        "# Validation Failure Mechanism Audit\n\n"
        "No repair, rerun, or predictive interpretation was applied.\n\n"
        "| Model | Observed mechanism | Assessment |\n"
        "| --- | --- | --- |\n"
        "| Gemini 3.7 Flash | 1/100 provider HTTP error | Rare provider issue in this validation; not a guarantee of future stability. |\n"
        "| GPT-5.4 | 86/100 schema-invalid; 2/100 provider HTTP errors | Systematic schema incompatibility under frozen Parser V2 and a major first-shot reliability limitation. |\n"
        "| Claude Sonnet 4.6 | 0/100 failures | Stable schema/provider behavior observed; finite validation cannot prove zero future failures. |\n"
        "| DeepSeek V4 Flash | 24/100 output exhausted; 1/100 provider HTTP error | Systematic output-budget exhaustion under the frozen 2048-token protocol and a major reliability limitation. |\n\n"
        "These are operational classifications, not evidence that one model is a better knowledge tracer.\n",
        encoding="utf-8",
    )
    options = (
        "# Pre-Test Arm-Selection Options\n\n"
        "Validation predictive metrics are not used for arm selection. A proposed first-shot "
        "reliability criterion of >=95% is a post-validation feasibility rule and requires explicit "
        "human approval before TEST.\n\n"
        "## Option A - All four\n\n"
        "Maximum model-family coverage and operational evidence, but 191,684 projected calls, "
        "unknown cost, severe GPT schema missingness, substantial DeepSeek exhaustion, and weak "
        "common-row feasibility. Not recommended as the confirmatory design.\n\n"
        "## Option B - Technically stable arms\n\n"
        "Gemini 3.7 Flash plus Claude Sonnet 4.6. Selection is based only on 99%/100% first-shot "
        "reliability, exact returned identity, and stable Parser-V2 compatibility. This requires "
        "95,842 projected calls and remains expensive with unknown price.\n\n"
        "## Option C - One primary general-purpose LLM\n\n"
        "Use the deterministic technical rule: maximize first-shot reliability; then minimize schema "
        "failure rate; require exact identity; then minimize projected token burden. This proposes "
        "Claude Sonnet 4.6 without consulting validation AUC/LogLoss. It minimizes multiplicity but "
        "provides no cross-model robustness arm.\n\n"
        "## Option D - Primary plus supplementary\n\n"
        "Proposed primary: Claude Sonnet 4.6, based on 100% observed first-shot reliability, exact "
        "identity, and zero schema failures. Proposed supplementary robustness arm: Gemini 3.7 Flash, "
        "based on 99% reliability, exact identity, stable schema, and lower projected token burden. "
        "GPT-5.4 and DeepSeek remain validation-only operational evidence under the current protocol.\n\n"
        "## Recommendation\n\n"
        "**Recommend Option D for human consideration. RECOMMENDATION ONLY, NOT AUTHORIZATION.**\n"
        "The human reviewer must choose the final option and explicitly authorize any external TEST transmission.\n"
    )
    (directory / "PRETEST_ARM_SELECTION_OPTIONS.md").write_text(options, encoding="utf-8")
    (directory / "PRETEST_ARM_SELECTION_DECISION_TEMPLATE.md").write_text(
        "# Pre-Test Arm-Selection Decision Template\n\n"
        "Decision date: ____________________\n\nReviewer: ____________________\n\n"
        "Selected design (choose one):\n\n"
        "- [ ] Option A - all four\n- [ ] Option B - Gemini + Claude\n"
        "- [ ] Option C - one primary; model: ____________________\n"
        "- [ ] Option D - primary: __________ supplementary: __________\n"
        "- [ ] No held-out LLM TEST execution\n\n"
        "Approve post-validation technical feasibility threshold >=95% first-shot coverage: [ ] YES [ ] NO\n\n"
        "Authorize de-identified TEST transmission to api.shopaikey.com: [ ] YES [ ] NO\n\n"
        "Authorized model IDs: ______________________________________________\n\n"
        "Maximum calls authorized: ______________\n\n"
        "Cost/budget approval or hard stop: __________________________________\n\n"
        "I confirm selection did not use validation predictive scores: [ ] YES\n\n"
        "Signature/record: _________________________________________________\n",
        encoding="utf-8",
    )
    (directory / "PRETEST_MISSINGNESS_AND_RELIABILITY_POLICY_DRAFT.md").write_text(
        "# Pre-Test Missingness and Reliability Policy Draft\n\n"
        "DRAFT REQUIRING HUMAN APPROVAL BEFORE TEST.\n\n"
        "- One `(model, canonical TEST case)` permits at most one outbound dispatch.\n"
        "- No retry, parser change, manual repair, fallback, or imputation.\n"
        "- Every success/failure is immutably cached; uncertain dispatch outcomes are terminal failures.\n"
        "- Reliability is valid first-shot predictions divided by all 47,921 frozen TEST targets.\n"
        "- Each LLM is compared with frozen BKT only on that arm's identical valid paired rows.\n"
        "- Proposed primary-coverage gate: >=95% first-shot valid coverage. This is an explicit "
        "post-validation feasibility criterion, not a result inferred after TEST, and requires human approval.\n"
        "- If primary coverage is below 95%, predictive metrics are supplementary/descriptive only; "
        "no confirmatory direct-LLM claim is made.\n"
        "- Cross-arm common-row inference requires >=95% of all frozen targets; otherwise it is descriptive only.\n"
        "- Missingness is reported by category, learner/history-length strata, and model, without outcome-based repair.\n",
        encoding="utf-8",
    )
    (directory / "PRETEST_CONFIRMATORY_ANALYSIS_PLAN_DRAFT.md").write_text(
        "# Pre-Test Confirmatory Analysis Plan Draft\n\n"
        "DRAFT REQUIRING HUMAN APPROVAL BEFORE TEST. No confirmatory statistic is computed here.\n\n"
        "1. Freeze the human-selected primary arm, optional supplementary arm, endpoint, prompt, Parser V2, "
        "sample universe, one-shot cache rule, and >=95% coverage gate before any TEST call.\n"
        "2. Generate and freeze LLM predictions without exposing target outcomes to the inference adapter.\n"
        "3. Score only after prediction cache closure. The proposed primary estimand is paired mean log-loss "
        "difference (LLM minus frozen BKT) on primary-arm valid rows, conditional on the coverage gate.\n"
        "4. Report Brier, RMSE, AUC, and accuracy as prespecified secondary metrics; report first-shot reliability "
        "and failure composition separately as operational endpoints.\n"
        "5. Use learner-cluster bootstrap intervals with 1,000 frozen resamples. If more than one confirmatory "
        "arm is approved, predeclare a Holm correction family before execution.\n"
        "6. No imputation. Arm-specific paired rows are primary; cross-arm common rows are confirmatory only "
        "when they satisfy the preapproved >=95% coverage rule.\n"
        "7. Claims remain limited to this frozen dataset, protocol, endpoint, and model IDs; no pedagogical, "
        "causal, latent-mastery, cross-domain, or universal-superiority claim is allowed.\n",
        encoding="utf-8",
    )
    (directory / "TEST_BLINDNESS_AUDIT.md").write_text(
        "# TEST Blindness Audit\n\n"
        "Status: PASS.\n\n"
        "- New learner inference calls: 0.\n"
        "- TEST external exposure: 0 learners / 0 interactions.\n"
        "- No API credential or endpoint client was loaded by the Step 12M generator.\n"
        "- Frozen TEST assets were used only for aggregate history-length and canonical prompt-character counts.\n"
        "- Target outcomes were not used for projection, failure analysis, recommendation, or arm ranking.\n"
        "- No target-level learner ID, interaction ID, skill ID, history, BKT prediction, or outcome was persisted.\n"
        "- Arm recommendation used only first-shot reliability, schema compatibility, exact identity, and "
        "operational burden. Validation AUC/LogLoss/Brier/RMSE/Accuracy were not ranking inputs.\n"
        "- Original frozen BKT, RQ1 protocol, predictions, and historical V3 cache were not modified.\n",
        encoding="utf-8",
    )
    technical_rank = rank_by_technical_criteria([
        {
            "model": model,
            "validation_reliability": row["validation_reliability"],
            "schema_failure_rate": row["schema_failure_rate"],
            "identity_exact": row["identity_exact"],
            "projected_total_tokens": row["projected_total_tokens"],
        }
        for model, row in by_model.items()
    ])
    report = (
        "# Step 12M Full-Test Feasibility and Arm-Selection Report\n\n"
        "Status = `COMPLETE_OFFLINE_WAITING_HUMAN_DECISION`\n\n"
        "New learner inference calls = 0\n\n"
        "TEST exposure = 0 learners / 0 interactions\n\n"
        f"**{PROJECTION_LABEL}**\n\n"
        + _projection_table(csv_rows)
        + "\n\n"
        "Projected first-shot failures are recorded by observed category in the CSV. Cost is NOT_COMPUTED "
        "because no trustworthy frozen gateway price source exists. Input-token projections use actual local "
        "TEST prompt-character burden; other behavior is extrapolated from validation.\n\n"
        "Validation metrics used to select winner = NO\n\n"
        "- Option A all four: documented; highest coverage breadth and highest workload/missingness risk.\n"
        "- Option B technically stable arms: Gemini + Claude; based on reliability/schema only.\n"
        "- Option C one primary arm: deterministic technical rule proposes Claude.\n"
        "- Option D primary + supplementary: Claude primary, Gemini supplementary; GPT/DeepSeek validation-only.\n\n"
        "Recommended scientific option = Option D\n\n"
        "RECOMMENDATION ONLY, NOT AUTHORIZATION\n\n"
        f"Technical-only ordering = {', '.join(technical_rank)}\n\n"
        "Human decision required = YES\n\n"
        "Original RQ1 unchanged = YES\n\n"
        "No held-out LLM inference is authorized by this report.\n\n"
        "HUMAN VERIFY REQUIRED: YES\n"
    )
    (directory / REPORT).write_text(report, encoding="utf-8")
    manifest = {
        "version": "step12m-pretest-feasibility-1.0.0",
        "created_at": base.now(),
        "status": "COMPLETE_OFFLINE_WAITING_HUMAN_DECISION",
        "official_request_sha256": base.file_sha(REQUEST),
        "source_v3_manifest_sha256": base.file_sha(root / SOURCE / "MULTIMODEL_V3_EXECUTION_MANIFEST.json"),
        "source_v3_report_sha256": base.file_sha(root / SOURCE / v3.REPORT),
        "parser_v2_sha256": v3.PARSER_SHA,
        "new_learner_inference_calls": 0,
        "test_exposure": {"learners": 0, "interactions": 0},
        "test_targets_projected": TEST_TARGETS,
        "test_learners": TEST_LEARNERS,
        "projection_label": PROJECTION_LABEL,
        "recommended_option": "OPTION_D_RECOMMENDATION_ONLY",
        "validation_predictive_metrics_used_for_selection": False,
        "human_decision_required": True,
        "original_rq1_unchanged": True,
        "offline_test_proxy": proxy,
        "projections": csv_rows,
    }
    base.write_json(directory / "STEP_12M_EXECUTION_MANIFEST.json", manifest)
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", default=str(Path(__file__).resolve().parents[2]))
    args = parser.parse_args()
    manifest = generate(Path(args.root).resolve())
    print(base.canonical({
        "status": manifest["status"],
        "new_learner_inference_calls": manifest["new_learner_inference_calls"],
        "test_exposure": manifest["test_exposure"],
        "recommended_option": manifest["recommended_option"],
    }))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
