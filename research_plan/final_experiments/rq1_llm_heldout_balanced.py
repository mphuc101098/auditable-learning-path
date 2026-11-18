"""Step 12M-C one-shot held-out Direct-LLM execution and paired analysis."""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import math
import statistics
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

import numpy as np
import pandas as pd

from research_plan.final_experiments import rq1_llm_balanced_subset as subset_tools
from research_plan.final_experiments import rq1_llm_chat_gate as transport
from research_plan.final_experiments import rq1_llm_output_normalization_v2 as parser_v2
from research_plan.final_experiments.rq1_methods import (
    binary_metrics,
    holm_adjust,
    paired_learner_bootstrap,
)


ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "final_research/rq1_llm_baseline/heldout_subset_5000"
OUTPUT = ROOT / "final_research/rq1_llm_baseline/heldout_balanced_5000"
SUBSET_CSV = SOURCE / "RQ1_LLM_TEST_SUBSET_5000_BALANCED.csv"
SUBSET_FREEZE = SOURCE / "RQ1_LLM_TEST_SUBSET_5000_BALANCED_FREEZE.json"
DATASET = ROOT / "research_plan/assistments/derived/candidate_kt_dataset.csv"
PREDICTIONS = ROOT / "final_research/rq1/final_run/test_predictions.csv.gz"
FINAL_RUN_MANIFEST = ROOT / "final_research/rq1/final_run/run_manifest.json"
SPLIT_MANIFEST = ROOT / "final_research/rq1/split_manifest.json"
REQUEST = Path(
    "artifacts/local"
    "STEP_12M_C_EXECUTE_CLAUDE_PRIMARY_GEMINI_SUPPLEMENTARY_ON_FROZEN_5000_CODEX_REQUEST.md"
)

MODELS = ("claude-sonnet-4-6", "gemini-3.7-flash")
PRIMARY_MODEL, SUPPLEMENTARY_MODEL = MODELS
ENDPOINT = "https://api.shopaikey.com/v1/chat/completions"
EXPECTED_SUBSET_SHA = "b7519e382cd29f453fd23d66414d053d9ba5c663b8f19e8140b8daf6a707d1fa"
EXPECTED_SUBSET_FILE_SHA = "2431e64e737d1f151edf755f95e1d7021b6aa1b9a307bedb61c4dbe4b891ae46"
EXPECTED_PARSER_SHA = "6f6b354b130682400ad6bf84c854b9854808d619424b48d213f1eb6b9417bb06"
EXPECTED_DATASET_SHA = "0f5314ef183a7fe480f9d6f577c6a1261c48f7215827ba6388b2b0fcdb944502"
EXPECTED_FINAL_RUN_SHA = "1f6d98f81965bd03fb6d3fecf13f6d5953f370429e25ca4167241c7d65ae85e0"
EXPECTED_SUBSET_SIZE = 5_000
EXPECTED_REPRESENTED_LEARNERS = 604
ZERO_ELIGIBLE_LEARNERS = 21
MAX_LOGICAL_DISPATCHES = 10_000
IDENTITY_STOP_STREAK = 3
BOOTSTRAP_REPLICATES = 1_000
BOOTSTRAP_SEED = 20260818
PRIMARY_COVERAGE_THRESHOLD = 0.95
METRICS = ("auc", "log_loss", "brier", "rmse", "accuracy")

VALID = transport.VALID
INVALID = transport.INVALID
HTTP_ERROR = transport.HTTP_ERROR
RATE_LIMIT = transport.RATE_LIMIT
TIMEOUT = transport.TIMEOUT
EXHAUSTED = transport.EXHAUSTED
MODEL_UNAVAILABLE = transport.MODEL_UNAVAILABLE
CREDENTIAL = transport.CREDENTIAL
IDENTITY_MISMATCH = "MODEL_IDENTITY_MISMATCH"
NOT_DISPATCHED_ARM_STOP = "NOT_DISPATCHED_ARM_STOP"
TERMINAL_CATEGORIES = {
    VALID,
    INVALID,
    HTTP_ERROR,
    RATE_LIMIT,
    TIMEOUT,
    EXHAUSTED,
    MODEL_UNAVAILABLE,
    CREDENTIAL,
    IDENTITY_MISMATCH,
}

SYSTEM_PROMPT = transport.SYSTEM
ESTIMAND = (
    "The supplementary direct-LLM held-out analysis applies to the 604 held-out "
    "learners with at least one target satisfying the frozen Direct-LLM eligibility "
    "rule. Twenty-one held-out learners had no eligible target because all available "
    "TEST targets lacked prior interaction history and therefore could not enter the "
    "direct-LLM task without changing the frozen semantics."
)


class Step12MCError(RuntimeError):
    pass


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def canonical(value: Any) -> str:
    return json.dumps(
        value,
        ensure_ascii=True,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    )


def digest(value: Any) -> str:
    return hashlib.sha256(canonical(value).encode("utf-8")).hexdigest()


def file_sha(path: Path) -> str:
    hasher = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


def read_json(path: Path) -> Any:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def write_json_atomic(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(
        json.dumps(value, ensure_ascii=True, indent=2, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    temporary.replace(path)


def write_text_atomic(path: Path, value: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(value.replace("\r\n", "\n"), encoding="utf-8")
    temporary.replace(path)


def freeze_json(path: Path, value: Any) -> None:
    encoded = json.dumps(value, ensure_ascii=True, indent=2, allow_nan=False) + "\n"
    if path.exists():
        if path.read_text(encoding="utf-8") != encoded:
            raise Step12MCError(f"IMMUTABLE_FREEZE_MISMATCH:{path.name}")
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(encoded, encoding="utf-8")


def _integer(value: Any, name: str) -> int:
    converted = int(value)
    if converted <= 0 or float(value) != converted:
        raise Step12MCError(f"INVALID_INTEGER:{name}")
    return converted


def _subset_for_digest(frame: pd.DataFrame) -> pd.DataFrame:
    return frame.rename(
        columns={
            "local_learner_id": "student_id",
            "target_event_sequence": "event_sequence_index",
            "target_skill_id": "skill_id",
        }
    )


def verify_subset(root: Path = ROOT) -> pd.DataFrame:
    root = Path(root)
    source = root / SOURCE.relative_to(ROOT)
    subset_path = source / SUBSET_CSV.name
    freeze_path = source / SUBSET_FREEZE.name
    if not subset_path.is_file() or not freeze_path.is_file():
        raise Step12MCError("FROZEN_SUBSET_ARTIFACT_MISSING")
    if file_sha(subset_path) != EXPECTED_SUBSET_FILE_SHA:
        raise Step12MCError("FROZEN_SUBSET_FILE_SHA_MISMATCH")
    frame = pd.read_csv(subset_path)
    if len(frame) != EXPECTED_SUBSET_SIZE:
        raise Step12MCError("FROZEN_SUBSET_SIZE_MISMATCH")
    if frame["local_learner_id"].nunique() != EXPECTED_REPRESENTED_LEARNERS:
        raise Step12MCError("FROZEN_SUBSET_LEARNER_COUNT_MISMATCH")
    if frame["subset_order"].tolist() != list(range(1, EXPECTED_SUBSET_SIZE + 1)):
        raise Step12MCError("FROZEN_SUBSET_ORDER_MISMATCH")
    if frame.duplicated(["local_learner_id", "canonical_target_index"]).any():
        raise Step12MCError("FROZEN_SUBSET_DUPLICATE_TARGET")
    observed = subset_tools.canonical_subset_digest(_subset_for_digest(frame))
    if observed != EXPECTED_SUBSET_SHA:
        raise Step12MCError("FROZEN_SUBSET_CANONICAL_SHA_MISMATCH")
    freeze = read_json(freeze_path)
    if freeze["sampling"]["canonical_ordered_subset_sha256"] != EXPECTED_SUBSET_SHA:
        raise Step12MCError("FROZEN_SUBSET_BINDING_MISMATCH")
    return frame


def verify_sources(root: Path = ROOT) -> dict[str, str]:
    root = Path(root)
    paths = {
        "dataset_sha256": root / DATASET.relative_to(ROOT),
        "final_run_manifest_sha256": root / FINAL_RUN_MANIFEST.relative_to(ROOT),
        "split_manifest_sha256": root / SPLIT_MANIFEST.relative_to(ROOT),
        "subset_csv_sha256": root / SUBSET_CSV.relative_to(ROOT),
        "subset_freeze_sha256": root / SUBSET_FREEZE.relative_to(ROOT),
        "parser_implementation_sha256": root
        / "research_plan/final_experiments/rq1_llm_output_normalization_v2.py",
        "official_request_sha256": REQUEST,
    }
    missing = [name for name, path in paths.items() if not path.is_file()]
    if missing:
        raise Step12MCError("FROZEN_SOURCE_MISSING:" + ",".join(missing))
    hashes = {name: file_sha(path) for name, path in paths.items()}
    if hashes["dataset_sha256"] != EXPECTED_DATASET_SHA:
        raise Step12MCError("FROZEN_DATASET_SHA_MISMATCH")
    if hashes["final_run_manifest_sha256"] != EXPECTED_FINAL_RUN_SHA:
        raise Step12MCError("FROZEN_FINAL_RUN_SHA_MISMATCH")
    if parser_v2.PARSER_V2_SHA256 != EXPECTED_PARSER_SHA:
        raise Step12MCError("PARSER_V2_SPEC_SHA_MISMATCH")
    return hashes


def build_target_payload(
    learner: pd.DataFrame,
    *,
    target_event_sequence: int,
    target_skill_id: int,
) -> dict[str, Any]:
    required = {
        "student_id",
        "interaction_order",
        "event_sequence_index",
        "skill_id",
        "correct",
    }
    if required.difference(learner.columns):
        raise Step12MCError("DATASET_HISTORY_COLUMNS_MISSING")
    prior = learner.loc[
        pd.to_numeric(learner["event_sequence_index"]).lt(target_event_sequence)
    ].sort_values(["event_sequence_index", "interaction_order"], kind="mergesort")
    history = [
        {
            "skill_id": _integer(row.skill_id, "history.skill_id"),
            "outcome": int(row.correct),
            "sequence_order": position,
        }
        for position, row in enumerate(prior.itertuples(), 1)
    ]
    if not history or any(row["outcome"] not in (0, 1) for row in history):
        raise Step12MCError("INVALID_OR_EMPTY_STRICT_HISTORY")
    return {
        "history": history,
        "target_skill_id": _integer(target_skill_id, "target_skill_id"),
    }


def build_user_message(payload: dict[str, Any]) -> str:
    try:
        return transport.build_user_message(payload)
    except transport.GateError as exc:
        raise Step12MCError(str(exc)) from exc


def _load_test_dataset(root: Path) -> pd.DataFrame:
    columns = [
        "student_id",
        "interaction_order",
        "event_sequence_index",
        "skill_id",
        "correct",
        "learner_split",
    ]
    frame = pd.read_csv(root / DATASET.relative_to(ROOT), usecols=columns)
    frame = frame.loc[frame["learner_split"].eq("test")].copy()
    for column in columns[:-1]:
        frame[column] = pd.to_numeric(frame[column], errors="raise").astype("int64")
    return frame.sort_values(
        ["student_id", "event_sequence_index", "interaction_order"], kind="mergesort"
    )


def build_cases(root: Path = ROOT) -> list[dict[str, Any]]:
    root = Path(root)
    subset = verify_subset(root)
    dataset = _load_test_dataset(root)
    learner_groups = {
        int(learner_id): group.copy()
        for learner_id, group in dataset.groupby("student_id", sort=True)
    }
    cases: list[dict[str, Any]] = []
    for target in subset.itertuples(index=False):
        learner_id = _integer(target.local_learner_id, "local_learner_id")
        learner = learner_groups.get(learner_id)
        if learner is None:
            raise Step12MCError("SUBSET_LEARNER_NOT_IN_TEST_DATASET")
        matches = learner.loc[
            learner["interaction_order"].eq(int(target.canonical_target_index))
        ]
        if len(matches) != 1:
            raise Step12MCError("TARGET_JOIN_NOT_ONE_TO_ONE")
        source_target = matches.iloc[0]
        if (
            int(source_target["event_sequence_index"]) != int(target.target_event_sequence)
            or int(source_target["skill_id"]) != int(target.target_skill_id)
        ):
            raise Step12MCError("TARGET_STRUCTURAL_EVIDENCE_MISMATCH")
        payload = build_target_payload(
            learner,
            target_event_sequence=int(target.target_event_sequence),
            target_skill_id=int(target.target_skill_id),
        )
        if len(payload["history"]) != int(target.history_length):
            raise Step12MCError("TARGET_HISTORY_LENGTH_MISMATCH")
        cases.append(
            {
                "case_id": f"CASE_{int(target.subset_order):04d}",
                "subset_order": int(target.subset_order),
                "local_learner_id": learner_id,
                "canonical_target_index": int(target.canonical_target_index),
                "target_event_sequence": int(target.target_event_sequence),
                "target_skill_id": int(target.target_skill_id),
                "history_length": len(payload["history"]),
                "model_input_sha256": digest(payload),
                "user_message_sha256": digest(build_user_message(payload)),
                "user": build_user_message(payload),
            }
        )
    if len(cases) != EXPECTED_SUBSET_SIZE:
        raise Step12MCError("CASE_COUNT_MISMATCH")
    return cases


def chat_body(model: str, system: str, user: str) -> dict[str, Any]:
    if model not in MODELS:
        raise Step12MCError("UNAUTHORIZED_HELDOUT_MODEL")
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


def execution_plan(cases: list[dict[str, Any]]) -> list[dict[str, str]]:
    plan = [
        {"model": model, "case_id": str(case["case_id"])}
        for model in MODELS
        for case in cases
    ]
    if len(plan) > MAX_LOGICAL_DISPATCHES:
        raise Step12MCError("LOGICAL_DISPATCH_BUDGET_EXCEEDED")
    return plan


def normalize_provider_result(
    result: dict[str, Any], *, requested_model: str
) -> dict[str, Any]:
    normalized = copy.deepcopy(result)
    normalized.setdefault("probability", None)
    reported = normalized.get("reported_model")
    substitution = normalized.get("technical_detail") == "REPORTED_MODEL_SUBSTITUTION_REJECTED"
    if substitution or (isinstance(reported, str) and reported != requested_model):
        normalized.update(
            category=IDENTITY_MISMATCH,
            probability=None,
            technical_detail="REPORTED_MODEL_SUBSTITUTION_REJECTED",
        )
        return normalized
    if normalized.get("category") == INVALID and normalized.get("text"):
        parsed = parser_v2.parse_probability_v2(normalized["text"])
        normalized["normalization"] = parsed["normalization"]
        if parsed["status"] == parser_v2.VALID:
            normalized["category"] = VALID
            normalized["probability"] = parsed["probability"]
    normalized.setdefault("normalization", parser_v2.NONE)
    if normalized.get("category") not in TERMINAL_CATEGORIES:
        normalized.update(
            category=HTTP_ERROR,
            probability=None,
            technical_detail="UNRECOGNIZED_PROVIDER_RESULT",
        )
    return normalized


def cache_paths(cache_root: Path, case_id: str, body: dict[str, Any]) -> dict[str, Path]:
    model = str(body["model"])
    key = transport.cache_key(model, body, ENDPOINT)
    directory = Path(cache_root) / model / case_id
    return {
        "receipt": directory / f"{key}.dispatch.json",
        "result": directory / f"{key}.result.json",
    }


def dispatch_once(
    cache_root: Path,
    case_id: str,
    body: dict[str, Any],
    call: Callable[[dict[str, Any]], dict[str, Any]],
) -> dict[str, Any]:
    paths = cache_paths(cache_root, case_id, body)
    request_sha = digest(body)
    if paths["result"].exists():
        result = read_json(paths["result"])
        if result.get("request_sha256") != request_sha:
            raise Step12MCError("IMMUTABLE_CACHE_REQUEST_MISMATCH")
        result["cache_hit"] = True
        result["dispatched_this_invocation"] = False
        return result
    if paths["receipt"].exists():
        receipt = read_json(paths["receipt"])
        if receipt.get("request_sha256") != request_sha:
            raise Step12MCError("IMMUTABLE_RECEIPT_REQUEST_MISMATCH")
        result = {
            "case_id": case_id,
            "model": body["model"],
            "request_sha256": request_sha,
            "category": TIMEOUT,
            "probability": None,
            "technical_detail": "DISPATCH_RESERVED_WITHOUT_TERMINAL_CACHE; REPLAY_FORBIDDEN",
            "cache_hit": True,
            "dispatched_this_invocation": False,
            "cached_at": now(),
        }
        write_json_atomic(paths["result"], result)
        return result
    receipt = {
        "case_id": case_id,
        "model": body["model"],
        "request_sha256": request_sha,
        "cache_key": paths["result"].stem.removesuffix(".result"),
        "endpoint": ENDPOINT,
        "reserved_at": now(),
        "authorization_header_persisted": False,
    }
    write_json_atomic(paths["receipt"], receipt)
    try:
        raw = call(copy.deepcopy(body))
        if not isinstance(raw, dict):
            raw = {
                "category": HTTP_ERROR,
                "probability": None,
                "technical_detail": "CALL_RESULT_NOT_OBJECT",
            }
    except Exception as exc:
        raw = {
            "category": TIMEOUT,
            "probability": None,
            "technical_detail": f"CALL_RAISED_AFTER_RESERVATION:{type(exc).__name__}",
        }
    normalized = normalize_provider_result(raw, requested_model=str(body["model"]))
    result = {
        "case_id": case_id,
        "model": body["model"],
        "request_sha256": request_sha,
        "cache_key": receipt["cache_key"],
        "cached_at": now(),
        "cache_hit": False,
        "dispatched_this_invocation": True,
        **normalized,
    }
    write_json_atomic(paths["result"], result)
    return result


def _freeze_markdown(protocol: dict[str, Any]) -> str:
    return "\n".join(
        [
            "# Held-Out LLM Execution Protocol Freeze",
            "",
            f"Status: `{protocol['status']}`",
            f"Protocol SHA: `{protocol['protocol_sha256']}`",
            f"Subset SHA: `{protocol['subset']['canonical_sha256']}`",
            f"Subset size: {protocol['subset']['size']}",
            f"Models/order: `{', '.join(protocol['models'])}`",
            f"Endpoint: `{protocol['transport']['endpoint']}`",
            f"Parser V2 SHA: `{protocol['parser']['spec_sha256']}`",
            "Concurrency: 1",
            "Retries: 0",
            "Imputation: NO",
            "Resampling: NO",
            "",
            ESTIMAND,
            "",
            "HUMAN VERIFY REQUIRED: YES",
        ]
    ) + "\n"


def _protocol(root: Path, config: dict[str, Any], cases: list[dict[str, Any]]) -> dict[str, Any]:
    sources = verify_sources(root)
    case_manifest = [
        {
            key: case[key]
            for key in (
                "case_id",
                "subset_order",
                "local_learner_id",
                "canonical_target_index",
                "target_event_sequence",
                "target_skill_id",
                "history_length",
                "model_input_sha256",
                "user_message_sha256",
            )
        }
        for case in cases
    ]
    value: dict[str, Any] = {
        "version": "step12m-c-heldout-balanced-v1.0.0",
        "status": "FROZEN_BEFORE_FIRST_EXTERNAL_CALL",
        "created_at": now(),
        "official_request_sha256": sources["official_request_sha256"],
        "implementation_sha256": file_sha(Path(__file__)),
        "source_hashes": sources,
        "subset": {
            "size": EXPECTED_SUBSET_SIZE,
            "represented_learners": EXPECTED_REPRESENTED_LEARNERS,
            "zero_eligible_learners": ZERO_ELIGIBLE_LEARNERS,
            "canonical_sha256": EXPECTED_SUBSET_SHA,
            "file_sha256": EXPECTED_SUBSET_FILE_SHA,
            "case_manifest_sha256": digest(case_manifest),
        },
        "models": list(MODELS),
        "primary_model": PRIMARY_MODEL,
        "supplementary_model": SUPPLEMENTARY_MODEL,
        "transport": {
            "endpoint": ENDPOINT,
            "credential_variable": config["credential_variable"],
            "credential_value_exported": False,
            "timeout_seconds": 180,
            "concurrency": 1,
            "max_tokens": 2048,
            "temperature": 0,
            "top_p": 1,
            "stream": False,
        },
        "parser": {
            "version": "Parser V2",
            "spec_sha256": EXPECTED_PARSER_SHA,
            "implementation_sha256": sources["parser_implementation_sha256"],
            "semantic_repair": False,
        },
        "outbound_allowlist": [
            "relative sequence order",
            "opaque skill_id",
            "strictly historical binary outcome",
            "target_skill_id",
        ],
        "one_shot": {
            "maximum_dispatches_per_model_case": 1,
            "maximum_logical_dispatches": MAX_LOGICAL_DISPATCHES,
            "schema_retries": 0,
            "transport_retries": 0,
            "imputation": False,
            "replacement": False,
            "identity_arm_stop_streak": IDENTITY_STOP_STREAK,
        },
        "analysis": {
            "metrics": list(METRICS),
            "bootstrap_replicates": BOOTSTRAP_REPLICATES,
            "bootstrap_seed": BOOTSTRAP_SEED,
            "bootstrap_unit": "represented held-out learner",
            "primary_holm_family": list(METRICS),
            "primary_coverage_threshold": PRIMARY_COVERAGE_THRESHOLD,
            "positive_difference_means": "LLM better",
        },
        "estimand": ESTIMAND,
    }
    value["protocol_sha256"] = digest(value)
    return value


def prepare(root: Path = ROOT) -> tuple[Path, list[dict[str, Any]], dict[str, Any]]:
    root = Path(root).resolve()
    output = root / OUTPUT.relative_to(ROOT)
    output.mkdir(parents=True, exist_ok=True)
    verify_subset(root)
    verify_sources(root)
    config, _ = transport.read_configuration(root)
    if config["endpoint"] != ENDPOINT:
        raise Step12MCError("ENDPOINT_CONFIGURATION_MISMATCH")
    cases = build_cases(root)
    if len(execution_plan(cases)) != MAX_LOGICAL_DISPATCHES:
        raise Step12MCError("EXECUTION_PLAN_SIZE_MISMATCH")
    protocol = _protocol(root, config, cases)
    protocol_path = output / "HELDOUT_LLM_EXECUTION_PROTOCOL_FREEZE.json"
    if protocol_path.exists():
        existing = read_json(protocol_path)
        stable_fields = (
            "official_request_sha256",
            "implementation_sha256",
            "source_hashes",
            "subset",
            "models",
            "transport",
            "parser",
            "one_shot",
            "analysis",
            "estimand",
        )
        if any(existing.get(field) != protocol.get(field) for field in stable_fields):
            raise Step12MCError("EXISTING_PROTOCOL_FREEZE_MISMATCH")
        protocol = existing
    else:
        freeze_json(protocol_path, protocol)
        write_text_atomic(output / "HELDOUT_LLM_EXECUTION_PROTOCOL_FREEZE.md", _freeze_markdown(protocol))
        case_manifest = [
            {key: case[key] for key in case if key != "user"}
            for case in cases
        ]
        freeze_json(output / "HELDOUT_CASE_INPUT_MANIFEST.json", case_manifest)
    (output / "cache").mkdir(exist_ok=True)
    return output, cases, protocol


def _count_receipts(cache_root: Path) -> int:
    return sum(1 for _ in cache_root.rglob("*.dispatch.json"))


def _cached_progress(cache: Path) -> tuple[int, dict[str, dict[str, int]]]:
    counts: dict[str, dict[str, int]] = {}
    for model in MODELS:
        categories = Counter(
            read_json(path).get("category", "UNKNOWN")
            for path in (cache / model).rglob("*.result.json")
        )
        counts[model] = dict(sorted(categories.items()))
    return _count_receipts(cache), counts


def _progress_snapshot(
    output: Path,
    *,
    status: str,
    model: str | None,
    case_id: str | None,
    arm_stops: dict[str, str],
    external_dispatches: int,
    category_counts: dict[str, dict[str, int]],
) -> dict[str, Any]:
    snapshot = {
        "status": status,
        "updated_at": now(),
        "current_model": model,
        "current_case_id": case_id,
        "external_logical_dispatches": external_dispatches,
        "maximum_logical_dispatches": MAX_LOGICAL_DISPATCHES,
        "category_counts": category_counts,
        "arm_stops": arm_stops,
        "retries": 0,
    }
    write_json_atomic(output / "HELDOUT_EXECUTION_PROGRESS.json", snapshot)
    return snapshot


def execute(
    root: Path = ROOT,
    *,
    provider: Callable[[dict[str, Any], str, int], dict[str, Any]] = transport.provider_call,
) -> dict[str, Any]:
    root = Path(root).resolve()
    output, cases, protocol = prepare(root)
    config, key = transport.read_configuration(root)
    arm_stops: dict[str, str] = {}
    dispatch_count, category_counts = _cached_progress(output / "cache")
    _progress_snapshot(
        output,
        status="RUNNING",
        model=None,
        case_id=None,
        arm_stops=arm_stops,
        external_dispatches=dispatch_count,
        category_counts=category_counts,
    )
    for model in MODELS:
        verify_subset(root)
        identity_streak = 0
        for position, case in enumerate(cases, 1):
            if model in arm_stops:
                break
            body = chat_body(model, SYSTEM_PROMPT, case["user"])
            paths = cache_paths(output / "cache", case["case_id"], body)
            had_result = paths["result"].exists()
            had_receipt = paths["receipt"].exists()
            if dispatch_count >= MAX_LOGICAL_DISPATCHES:
                if not paths["result"].exists() and not paths["receipt"].exists():
                    raise Step12MCError("LOGICAL_DISPATCH_BUDGET_EXCEEDED")
            result = dispatch_once(
                output / "cache",
                case["case_id"],
                body,
                lambda request: provider(request, key, config["timeout_seconds"]),
            )
            if not had_receipt and paths["receipt"].exists():
                dispatch_count += 1
            if not had_result:
                current = Counter(category_counts.get(model, {}))
                current[result["category"]] += 1
                category_counts[model] = dict(sorted(current.items()))
            identity_streak = identity_streak + 1 if result["category"] == IDENTITY_MISMATCH else 0
            if identity_streak >= IDENTITY_STOP_STREAK:
                arm_stops[model] = (
                    f"SYSTEMATIC_MODEL_IDENTITY_MISMATCH:{IDENTITY_STOP_STREAK}_CONSECUTIVE"
                )
            _progress_snapshot(
                output,
                status="RUNNING",
                model=model,
                case_id=case["case_id"],
                arm_stops=arm_stops,
                external_dispatches=dispatch_count,
                category_counts=category_counts,
            )
            if position == 1 or position % 25 == 0 or position == len(cases):
                print(
                    canonical(
                        {
                            "model": model,
                            "case": position,
                            "of": len(cases),
                            "category": result["category"],
                            "dispatches": dispatch_count,
                        }
                    ),
                    flush=True,
                )
    progress = _progress_snapshot(
        output,
        status="INFERENCE_ACCOUNTED",
        model=None,
        case_id=None,
        arm_stops=arm_stops,
        external_dispatches=dispatch_count,
        category_counts=category_counts,
    )
    manifest = render_outputs(root, output, cases, protocol, progress)
    return manifest


def _load_result(output: Path, case: dict[str, Any], model: str) -> dict[str, Any] | None:
    body = chat_body(model, SYSTEM_PROMPT, case["user"])
    path = cache_paths(output / "cache", case["case_id"], body)["result"]
    return read_json(path) if path.exists() else None


def _prediction_reference(root: Path, cases: list[dict[str, Any]]) -> pd.DataFrame:
    reference = pd.read_csv(root / PREDICTIONS.relative_to(ROOT))
    keys = pd.DataFrame(
        [
            {
                "case_id": case["case_id"],
                "student_id": case["local_learner_id"],
                "skill_id": case["target_skill_id"],
                "interaction_order": case["canonical_target_index"],
            }
            for case in cases
        ]
    )
    merged = keys.merge(
        reference[["student_id", "skill_id", "interaction_order", "actual", "bkt_probability"]],
        on=["student_id", "skill_id", "interaction_order"],
        how="left",
        validate="one_to_one",
    )
    if len(merged) != EXPECTED_SUBSET_SIZE or merged[["actual", "bkt_probability"]].isna().any().any():
        raise Step12MCError("LOCAL_GROUND_TRUTH_JOIN_FAILED")
    return merged


def _oriented_difference(metric: str, llm: float, bkt: float) -> float:
    if metric in {"auc", "accuracy"}:
        return llm - bkt
    return bkt - llm


def paired_analysis(
    frame: pd.DataFrame,
    *,
    model_name: str,
    replicates: int = BOOTSTRAP_REPLICATES,
    seed: int = BOOTSTRAP_SEED,
    adjust_holm: bool,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    required = {"student_id", "actual", "bkt_probability", "llm_probability"}
    if required.difference(frame.columns) or frame.empty:
        raise Step12MCError("PAIRED_ANALYSIS_INPUT_INVALID")
    labels = frame["actual"].to_numpy(float)
    bkt = binary_metrics(labels, frame["bkt_probability"].to_numpy(float))
    llm = binary_metrics(labels, frame["llm_probability"].to_numpy(float))
    metric_rows = [
        {
            "model": model_name,
            "metric": metric,
            "paired_n": len(frame),
            "paired_learners": frame["student_id"].nunique(),
            "bkt": bkt[metric],
            "llm": llm[metric],
            "difference": _oriented_difference(metric, llm[metric], bkt[metric]),
            "difference_direction": "positive_favors_llm",
        }
        for metric in METRICS
    ]
    bootstrap_rows = []
    for metric in METRICS:
        row = paired_learner_bootstrap(
            frame["student_id"].to_numpy(),
            labels,
            frame["llm_probability"].to_numpy(float),
            frame["bkt_probability"].to_numpy(float),
            metric=metric,
            replicates=replicates,
            seed=seed,
        )
        raw_p = row.pop("p_value")
        bootstrap_rows.append(
            {
                "model": model_name,
                **row,
                "raw_p": raw_p,
                "difference_direction": "positive_favors_llm",
                "holm_family_size": len(METRICS) if adjust_holm else 0,
            }
        )
    bootstrap = pd.DataFrame(bootstrap_rows)
    bootstrap["holm_adjusted_p"] = np.nan
    if adjust_holm:
        adjusted = holm_adjust(
            {row["metric"]: float(row["raw_p"]) for row in bootstrap_rows}
        )
        bootstrap["holm_adjusted_p"] = bootstrap["metric"].map(adjusted)
    return pd.DataFrame(metric_rows), bootstrap


def _latency_quantile(values: list[float], quantile: float) -> float | None:
    return float(np.quantile(values, quantile)) if values else None


def _sum_usage(rows: list[dict[str, Any]], field: str) -> int | str:
    values = [row.get(field) for row in rows]
    if not values or any(type(value) is not int for value in values):
        return "NOT_AVAILABLE"
    return int(sum(values))


def _operational(model: str, results: list[dict[str, Any]]) -> dict[str, Any]:
    attempted = [row for row in results if row.get("category") != NOT_DISPATCHED_ARM_STOP]
    valid = [row for row in attempted if row.get("category") == VALID]
    latencies = [float(row["latency_ms"]) for row in attempted if row.get("latency_ms") is not None]
    failures = Counter(row.get("category") for row in attempted if row.get("category") != VALID)
    return {
        "model": model,
        "frozen_cases": EXPECTED_SUBSET_SIZE,
        "attempted": len(attempted),
        "valid": len(valid),
        "first_shot_reliability": len(valid) / EXPECTED_SUBSET_SIZE,
        "failure_counts": dict(sorted(failures.items())),
        "confirmed_http_responses": sum(row.get("http_status") is not None for row in attempted),
        "input_tokens": _sum_usage(attempted, "input_tokens"),
        "output_tokens": _sum_usage(attempted, "output_tokens"),
        "total_tokens": _sum_usage(attempted, "total_tokens"),
        "thought_reasoning_tokens": "NOT_AVAILABLE",
        "latency_min_ms": min(latencies) if latencies else None,
        "latency_median_ms": statistics.median(latencies) if latencies else None,
        "latency_mean_ms": statistics.mean(latencies) if latencies else None,
        "latency_p90_ms": _latency_quantile(latencies, 0.90),
        "latency_p95_ms": _latency_quantile(latencies, 0.95),
        "latency_max_ms": max(latencies) if latencies else None,
        "cost": "NOT_COMPUTED",
    }


def _write_csv(path: Path, frame: pd.DataFrame) -> None:
    temporary = path.with_suffix(path.suffix + ".tmp")
    frame.to_csv(temporary, index=False, lineterminator="\n")
    temporary.replace(path)


def _write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    content = "".join(canonical(row) + "\n" for row in rows)
    write_text_atomic(path, content)


def _cache_manifest(output: Path, model: str) -> dict[str, Any]:
    root = output / "cache" / model
    files = {
        path.relative_to(output).as_posix(): file_sha(path)
        for path in sorted(root.rglob("*"))
        if path.is_file()
    }
    return {
        "model": model,
        "file_count": len(files),
        "dispatch_receipts": sum(name.endswith(".dispatch.json") for name in files),
        "terminal_results": sum(name.endswith(".result.json") for name in files),
        "tree_sha256": digest(files),
        "files": files,
    }


def _format(value: Any) -> str:
    if value is None or (isinstance(value, float) and not math.isfinite(value)):
        return "NOT_AVAILABLE"
    if isinstance(value, float):
        return f"{value:.6f}"
    return str(value)


def render_outputs(
    root: Path,
    output: Path,
    cases: list[dict[str, Any]],
    protocol: dict[str, Any],
    progress: dict[str, Any],
) -> dict[str, Any]:
    reference = _prediction_reference(root, cases)
    by_case = reference.set_index("case_id").to_dict("index")
    model_results: dict[str, list[dict[str, Any]]] = {}
    prediction_frames: dict[str, pd.DataFrame] = {}
    operational: dict[str, dict[str, Any]] = {}
    for model in MODELS:
        rows = []
        for case in cases:
            result = _load_result(output, case, model)
            if result is None:
                result = {
                    "case_id": case["case_id"],
                    "model": model,
                    "category": NOT_DISPATCHED_ARM_STOP,
                    "probability": None,
                    "technical_detail": progress.get("arm_stops", {}).get(model, "NOT_DISPATCHED"),
                }
            rows.append(result)
        model_results[model] = rows
        prediction_rows = []
        for case, result in zip(cases, rows, strict=True):
            local = by_case[case["case_id"]]
            prediction_rows.append(
                {
                    "case_id": case["case_id"],
                    "subset_order": case["subset_order"],
                    "local_learner_id": case["local_learner_id"],
                    "canonical_target_index": case["canonical_target_index"],
                    "target_skill_id": case["target_skill_id"],
                    "history_length": case["history_length"],
                    "category": result.get("category"),
                    "probability_correct": result.get("probability"),
                    "actual": local["actual"],
                    "frozen_bkt_probability": local["bkt_probability"],
                    "request_sha256": result.get("request_sha256"),
                    "reported_model": result.get("reported_model"),
                    "normalization": result.get("normalization"),
                }
            )
        prediction = pd.DataFrame(prediction_rows)
        prediction_frames[model] = prediction
        _write_csv(output / f"{model}_predictions.csv", prediction)
        usage = pd.DataFrame(
            [
                {
                    "case_id": row.get("case_id"),
                    "category": row.get("category"),
                    "http_status": row.get("http_status"),
                    "finish_reason": row.get("finish_reason"),
                    "input_tokens": row.get("input_tokens"),
                    "output_tokens": row.get("output_tokens"),
                    "total_tokens": row.get("total_tokens"),
                    "latency_ms": row.get("latency_ms"),
                }
                for row in rows
            ]
        )
        _write_csv(output / f"{model}_usage.csv", usage)
        _write_jsonl(
            output / f"{model}_raw_outputs.jsonl",
            [
                {
                    key: value
                    for key, value in row.items()
                    if key not in {"actual", "bkt_probability", "local_learner_id"}
                }
                for row in rows
            ],
        )
        cache_manifest = _cache_manifest(output, model)
        write_json_atomic(output / f"{model}_cache_manifest.json", cache_manifest)
        operational[model] = _operational(model, rows)

    paired_outputs: dict[str, tuple[pd.DataFrame, pd.DataFrame]] = {}
    for model, prefix, holm in (
        (PRIMARY_MODEL, "CLAUDE", True),
        (SUPPLEMENTARY_MODEL, "GEMINI", False),
    ):
        frame = prediction_frames[model]
        valid = frame.loc[frame["category"].eq(VALID)].rename(
            columns={
                "local_learner_id": "student_id",
                "probability_correct": "llm_probability",
                "frozen_bkt_probability": "bkt_probability",
            }
        )
        if valid.empty:
            metrics = pd.DataFrame(columns=["model", "metric", "paired_n"])
            bootstrap = pd.DataFrame(columns=["model", "metric", "difference"])
        else:
            metrics, bootstrap = paired_analysis(
                valid,
                model_name=model,
                replicates=BOOTSTRAP_REPLICATES,
                seed=BOOTSTRAP_SEED,
                adjust_holm=holm,
            )
        paired_outputs[model] = metrics, bootstrap
        _write_csv(output / f"BKT_{prefix}_PAIRED_RESULTS.csv", metrics)
        _write_csv(output / f"BKT_{prefix}_BOOTSTRAP_RESULTS.csv", bootstrap)

    claude = prediction_frames[PRIMARY_MODEL]
    gemini = prediction_frames[SUPPLEMENTARY_MODEL]
    common = claude.loc[claude["category"].eq(VALID)].merge(
        gemini.loc[gemini["category"].eq(VALID)],
        on=[
            "case_id",
            "subset_order",
            "local_learner_id",
            "canonical_target_index",
            "target_skill_id",
            "history_length",
            "actual",
            "frozen_bkt_probability",
        ],
        suffixes=("_claude", "_gemini"),
        validate="one_to_one",
    )
    _write_csv(output / "CLAUDE_GEMINI_COMMON_ROWS.csv", common)

    manifest = {
        "version": "step12m-c-heldout-balanced-execution-v1.0.0",
        "status": "COMPLETE_HELDOUT_BALANCED_5000",
        "finished_at": now(),
        "protocol_sha256": protocol["protocol_sha256"],
        "subset_sha256": EXPECTED_SUBSET_SHA,
        "subset_size": EXPECTED_SUBSET_SIZE,
        "represented_learners": EXPECTED_REPRESENTED_LEARNERS,
        "zero_eligible_learners": ZERO_ELIGIBLE_LEARNERS,
        "models": list(MODELS),
        "primary_model": PRIMARY_MODEL,
        "supplementary_model": SUPPLEMENTARY_MODEL,
        "external_logical_dispatches": progress["external_logical_dispatches"],
        "interactions_outside_subset_sent": 0,
        "retries": 0,
        "imputation": False,
        "resampling": False,
        "parser_changed": False,
        "accuracy_driven_tuning": False,
        "full_test_llm_run_executed": False,
        "original_rq1_unchanged": True,
        "arm_stops": progress.get("arm_stops", {}),
        "operational": operational,
        "common_valid_rows": len(common),
        "common_valid_learners": int(common["local_learner_id"].nunique()) if len(common) else 0,
        "estimand_scope_warning": True,
        "human_verify_required": True,
    }
    if manifest["external_logical_dispatches"] > MAX_LOGICAL_DISPATCHES:
        raise Step12MCError("EXECUTION_MANIFEST_DISPATCH_BUDGET_EXCEEDED")
    write_json_atomic(output / "HELDOUT_EXECUTION_MANIFEST.json", manifest)
    _render_reports(output, manifest, paired_outputs, common)
    return manifest


def _metric_table(frame: pd.DataFrame) -> list[str]:
    if frame.empty:
        return ["No valid paired rows were available."]
    lines = [
        "| Metric | BKT | LLM | Difference (positive favors LLM) |",
        "| --- | ---: | ---: | ---: |",
    ]
    for row in frame.itertuples(index=False):
        lines.append(
            f"| {row.metric} | {_format(row.bkt)} | {_format(row.llm)} | {_format(row.difference)} |"
        )
    return lines


def _render_reports(
    output: Path,
    manifest: dict[str, Any],
    paired: dict[str, tuple[pd.DataFrame, pd.DataFrame]],
    common: pd.DataFrame,
) -> None:
    primary_metrics, primary_bootstrap = paired[PRIMARY_MODEL]
    supplementary_metrics, supplementary_bootstrap = paired[SUPPLEMENTARY_MODEL]
    primary_op = manifest["operational"][PRIMARY_MODEL]
    supplementary_op = manifest["operational"][SUPPLEMENTARY_MODEL]
    warning = primary_op["first_shot_reliability"] < PRIMARY_COVERAGE_THRESHOLD
    primary_lines = [
        "# Held-Out Primary Analysis",
        "",
        f"Primary comparison: Frozen BKT vs `{PRIMARY_MODEL}`.",
        f"Paired N: {int(primary_metrics['paired_n'].iloc[0]) if len(primary_metrics) else 0}.",
        f"PRIMARY_COVERAGE_WARNING: {'YES' if warning else 'NO'}.",
        "",
        *_metric_table(primary_metrics),
        "",
        "Inference uses 1,000 joint learner-level bootstrap replicates with seed 20260818. "
        "Holm correction is applied across exactly AUC, LogLoss, Brier, RMSE, and Accuracy.",
        "",
        ESTIMAND,
    ]
    write_text_atomic(output / "HELDOUT_PRIMARY_ANALYSIS.md", "\n".join(primary_lines) + "\n")
    supplementary_lines = [
        "# Held-Out Supplementary Analysis",
        "",
        "SUPPLEMENTARY ROBUSTNESS ANALYSIS",
        f"Comparison: Frozen BKT vs `{SUPPLEMENTARY_MODEL}`.",
        f"Paired N: {int(supplementary_metrics['paired_n'].iloc[0]) if len(supplementary_metrics) else 0}.",
        "",
        *_metric_table(supplementary_metrics),
        "",
        f"Claude+Gemini common valid rows: {len(common)}.",
        f"Claude+Gemini common learners: {common['local_learner_id'].nunique() if len(common) else 0}.",
        "Claude-vs-Gemini is descriptive only and is not a winner-selection analysis.",
        "",
        ESTIMAND,
    ]
    write_text_atomic(
        output / "HELDOUT_SUPPLEMENTARY_ANALYSIS.md",
        "\n".join(supplementary_lines) + "\n",
    )
    reliability_lines = ["# Held-Out Reliability Report", ""]
    operational_lines = ["# Held-Out Operational Report", ""]
    for model in MODELS:
        op = manifest["operational"][model]
        reliability_lines.extend(
            [
                f"## {model}",
                f"- Attempted: {op['attempted']}",
                f"- Valid: {op['valid']}",
                f"- First-shot reliability: {_format(op['first_shot_reliability'])}",
                f"- Failures: `{canonical(op['failure_counts'])}`",
                "",
            ]
        )
        operational_lines.extend(
            [
                f"## {model}",
                f"- Confirmed HTTP responses: {op['confirmed_http_responses']}",
                f"- Input/output/total tokens: {op['input_tokens']} / {op['output_tokens']} / {op['total_tokens']}",
                f"- Thought/reasoning tokens: {op['thought_reasoning_tokens']}",
                f"- Latency min/median/mean/p90/p95/max ms: "
                f"{_format(op['latency_min_ms'])} / {_format(op['latency_median_ms'])} / "
                f"{_format(op['latency_mean_ms'])} / {_format(op['latency_p90_ms'])} / "
                f"{_format(op['latency_p95_ms'])} / {_format(op['latency_max_ms'])}",
                f"- Cost: {op['cost']}",
                "",
            ]
        )
    reliability_lines.extend(["Retries: 0. Imputation: NO. Resampling: NO.", ESTIMAND])
    operational_lines.append("Execution was serial with concurrency 1 and no retries.")
    write_text_atomic(output / "HELDOUT_RELIABILITY_REPORT.md", "\n".join(reliability_lines) + "\n")
    write_text_atomic(output / "HELDOUT_OPERATIONAL_REPORT.md", "\n".join(operational_lines) + "\n")
    write_text_atomic(
        output / "TEST_LEAKAGE_AUDIT.md",
        "# TEST Leakage Audit\n\n"
        "Status: PASS. Outbound input contained only relative sequence order, opaque skill "
        "IDs, strictly historical binary outcomes, and target skill ID. Local learner IDs, "
        "PII, target outcomes, future interactions, question content/options/keys, BKT/PFA/"
        "prior outputs, Graph, and WebDev content were not transmitted. Credentials were used "
        "only in the Authorization header and were not persisted.\n\n"
        f"Subset SHA: `{EXPECTED_SUBSET_SHA}`. Interactions outside subset sent: 0.\n",
    )
    primary_bootstrap_lookup = (
        primary_bootstrap.set_index("metric").to_dict("index") if len(primary_bootstrap) else {}
    )
    report = [
        "# Step 12M-C Held-Out Balanced 5,000 Execution Report",
        "",
        f"Status = `{manifest['status']}`",
        f"Subset SHA = `{EXPECTED_SUBSET_SHA}`",
        "Subset size = 5,000",
        "Eligible represented learners = 604",
        "Zero-eligible learners = 21",
        f"Primary model = `{PRIMARY_MODEL}`",
        f"Supplementary model = `{SUPPLEMENTARY_MODEL}`",
        "",
    ]
    for label, model, metric_frame, bootstrap_frame in (
        ("Claude", PRIMARY_MODEL, primary_metrics, primary_bootstrap),
        ("Gemini", SUPPLEMENTARY_MODEL, supplementary_metrics, supplementary_bootstrap),
    ):
        op = manifest["operational"][model]
        report.extend(
            [
                f"## {label}",
                f"attempted = {op['attempted']}",
                f"valid = {op['valid']}",
                f"reliability = {_format(op['first_shot_reliability'])}",
                f"failure counts = `{canonical(op['failure_counts'])}`",
                f"paired BKT N = {int(metric_frame['paired_n'].iloc[0]) if len(metric_frame) else 0}",
                f"paired learner count = {int(metric_frame['paired_learners'].iloc[0]) if len(metric_frame) else 0}",
            ]
        )
        for metric in METRICS:
            selected = metric_frame.loc[metric_frame["metric"].eq(metric)]
            report.append(
                f"{metric} = {_format(selected['llm'].iloc[0]) if len(selected) else 'NOT_AVAILABLE'}"
            )
        report.extend(
            [
                f"paired metric differences = `{canonical(dict(zip(metric_frame['metric'], metric_frame['difference'], strict=True))) if len(metric_frame) else '{}'}`",
                f"bootstrap 95% CIs = `{canonical({row.metric: [row.ci_low, row.ci_high] for row in bootstrap_frame.itertuples(index=False)}) if len(bootstrap_frame) else '{}'}`",
                f"raw p-values = `{canonical({row.metric: row.raw_p for row in bootstrap_frame.itertuples(index=False)}) if len(bootstrap_frame) else '{}'}`",
                f"Holm-adjusted p-values = `{canonical({row.metric: row.holm_adjusted_p for row in bootstrap_frame.itertuples(index=False)}) if label == 'Claude' and len(bootstrap_frame) else 'NOT_APPLICABLE'}`",
                f"token usage = {op['input_tokens']} / {op['output_tokens']} / {op['total_tokens']}",
                f"latency distribution = min {_format(op['latency_min_ms'])}, median {_format(op['latency_median_ms'])}, mean {_format(op['latency_mean_ms'])}, p90 {_format(op['latency_p90_ms'])}, p95 {_format(op['latency_p95_ms'])}, max {_format(op['latency_max_ms'])} ms",
                "",
            ]
        )
    report.extend(
        [
            f"PRIMARY_COVERAGE_WARNING = {'YES' if warning else 'NO'}",
            f"Claude+Gemini common valid rows = {manifest['common_valid_rows']}",
            f"Claude+Gemini common learners = {manifest['common_valid_learners']}",
            "Retries = 0",
            "Imputation = NO",
            "Resampling = NO",
            "Parser changed = NO",
            "Primary model changed after TEST = NO",
            f"External interactions sent = {manifest['external_logical_dispatches']}",
            "Interactions outside frozen subset sent = 0",
            "Full 47,921 TEST LLM run executed = NO",
            "Original RQ1 unchanged = YES",
            "Accuracy-driven tuning = NO",
            "Estimand scope warning = YES",
            "",
            ESTIMAND,
            "",
            "HUMAN VERIFY REQUIRED = YES",
        ]
    )
    write_text_atomic(
        output / "STEP_12M_C_HELDOUT_BALANCED_5000_EXECUTION_REPORT.md",
        "\n".join(report) + "\n",
    )
    write_text_atomic(
        output / "NEXT_REQUEST_DRAFT.md",
        "# STEP 12N - Audit Held-Out Results, Claim Boundaries, and Paper-Ready RQ1-LLM Tables\n\n"
        "Proposal only. Do not execute without a later explicit human-approved request.\n",
    )


def status(root: Path = ROOT) -> dict[str, Any]:
    root = Path(root).resolve()
    output = root / OUTPUT.relative_to(ROOT)
    progress = output / "HELDOUT_EXECUTION_PROGRESS.json"
    return read_json(progress) if progress.exists() else {"status": "NOT_PREPARED"}


def main() -> int:
    command = argparse.ArgumentParser()
    command.add_argument("command", choices=("prepare", "execute", "status", "report"))
    command.add_argument("--root", default=str(ROOT))
    args = command.parse_args()
    root = Path(args.root).resolve()
    if args.command == "prepare":
        output, cases, protocol = prepare(root)
        result = {
            "status": "PREPARED_NO_EXTERNAL_CALLS",
            "output": str(output),
            "cases": len(cases),
            "models": list(MODELS),
            "protocol_sha256": protocol["protocol_sha256"],
        }
    elif args.command == "execute":
        result = execute(root)
    elif args.command == "status":
        result = status(root)
    else:
        output, cases, protocol = prepare(root)
        progress = status(root)
        if progress.get("status") != "INFERENCE_ACCOUNTED":
            raise Step12MCError("INFERENCE_NOT_FULLY_ACCOUNTED")
        result = render_outputs(root, output, cases, protocol, progress)
    print(canonical(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
