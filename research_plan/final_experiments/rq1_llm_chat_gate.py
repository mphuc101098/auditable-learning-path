"""One-shot validation gate using ShopAIKey OpenAI Chat Completions.

This additive lane never reads held-out TEST rows for inference and never
rewrites historical Step 12L artifacts. A dispatch receipt is frozen before
network I/O, so an interrupted call cannot be replayed silently.
"""
from __future__ import annotations

import argparse
import copy
import csv
import hashlib
import json
import math
import os
import re
import ssl
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

MODELS = (
    "gemini-3.7-flash", "gpt-5.4-xhigh",
    "claude-sonnet-4-6", "deepseek-v4-flash",
)
CREDENTIAL = "CREDENTIAL_ERROR"
HTTP_ERROR = "PROVIDER_HTTP_ERROR"
MODEL_UNAVAILABLE = "MODEL_UNAVAILABLE"
RATE_LIMIT = "RATE_LIMIT_ERROR"
TIMEOUT = "CLIENT_TIMEOUT_AFTER_DISPATCH"
EXHAUSTED = "OUTPUT_EXHAUSTED_NO_TEXT"
INVALID = "SUCCESS_SCHEMA_INVALID"
VALID = "VALID_PROBABILITY"
CATEGORIES = (CREDENTIAL, HTTP_ERROR, MODEL_UNAVAILABLE, RATE_LIMIT,
              TIMEOUT, EXHAUSTED, INVALID, VALID)

ENDPOINT = "https://api.shopaikey.com/v1/chat/completions"
SAMPLE_SHA = "5332acf96d301587bb424162c8c8f13372b3303d8b12a414ff18c2b3116c048d"
OUTPUT = Path("final_research/rq1_llm_baseline/multimodel_chat_completions_gate")
REQUEST = Path("artifacts/local")
HISTORICAL = Path("final_research/rq1_llm_baseline/multimodel_validation")
REPORT = "STEP_12L_X_CHAT_COMPLETIONS_GATE_REPORT.md"
SYSTEM = """You are performing a probability-estimation task.

Using only the historical learner interactions and the target skill supplied by
the user, estimate the probability that the learner answers the target
interaction correctly.

Return exactly one JSON object and nothing else:

{"probability_correct": NUMBER}

NUMBER must be between 0 and 1.
Do not explain your reasoning.
Do not output any additional fields."""


class GateError(RuntimeError):
    pass


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):  # noqa: ANN001
        raise GateError("API_REDIRECT_REJECTED")


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def canonical(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"), allow_nan=False)


def digest(value: Any) -> str:
    return hashlib.sha256(canonical(value).encode()).hexdigest()


def file_sha(path: Path) -> str:
    hasher = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


def read_json(path: Path) -> Any:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2,
                                    allow_nan=False) + "\n", encoding="utf-8")
    temporary.replace(path)


def freeze_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with path.open("x", encoding="utf-8") as stream:
            stream.write(json.dumps(value, ensure_ascii=False, indent=2,
                                    allow_nan=False) + "\n")
    except FileExistsError as exc:
        raise GateError(f"FREEZE_ALREADY_EXISTS:{path.name}") from exc


def chat_body(model: str, system: str, user: str) -> dict[str, Any]:
    if model not in MODELS:
        raise GateError("UNAPPROVED_MODEL")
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


def _pairs(rows: list[tuple[str, Any]]) -> dict[str, Any]:
    result = {}
    for key, value in rows:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def _technical(status: int | None, text: str) -> str | None:
    lowered = text.lower()
    if status in (401, 403) or any(word in lowered for word in
                                   ("invalid api key", "unauthorized", "authentication failed")):
        return CREDENTIAL
    if status == 429 or "rate limit" in lowered or "too many requests" in lowered:
        return RATE_LIMIT
    if status in (400, 404, 422) and any(word in lowered for word in
        ("model not found", "model_not_found", "model unavailable", "unknown model", "does not exist")):
        return MODEL_UNAVAILABLE
    return None


def classify_response(raw: Any, http_status: int | None,
                      requested_model: str) -> dict[str, Any]:
    result = {
        "category": HTTP_ERROR, "probability": None,
        "http_status": http_status, "requested_model": requested_model,
        "reported_model": None, "finish_reason": None,
        "input_tokens": None, "output_tokens": None, "total_tokens": None,
        "text": "",
    }
    if not isinstance(raw, dict):
        return result
    category = _technical(http_status, canonical(raw.get("error")))
    if category:
        result["category"] = category
        return result
    if http_status is None or not 200 <= http_status < 300:
        return result
    reported = raw.get("model")
    result["reported_model"] = reported if isinstance(reported, str) else None
    if result["reported_model"] is not None and result["reported_model"] != requested_model:
        result["technical_detail"] = "REPORTED_MODEL_SUBSTITUTION_REJECTED"
        return result
    usage = raw.get("usage") if isinstance(raw.get("usage"), dict) else {}
    for output, field in (("input_tokens", "prompt_tokens"),
                          ("output_tokens", "completion_tokens"),
                          ("total_tokens", "total_tokens")):
        value = usage.get(field)
        result[output] = value if type(value) is int and value >= 0 else None
    choices = raw.get("choices")
    if not isinstance(choices, list) or not choices or not isinstance(choices[0], dict):
        result["category"] = _technical(http_status, canonical(raw)) or HTTP_ERROR
        return result
    choice = choices[0]
    result["finish_reason"] = choice.get("finish_reason")
    message = choice.get("message")
    content = message.get("content") if isinstance(message, dict) else None
    result["text"] = content if isinstance(content, str) else ""
    if not result["text"].strip():
        if str(result["finish_reason"]).lower() in ("length", "max_tokens"):
            result["category"] = EXHAUSTED
        return result
    try:
        payload = json.loads(result["text"], object_pairs_hook=_pairs)
        if not isinstance(payload, dict) or set(payload) != {"probability_correct"}:
            raise ValueError("invalid output object")
        probability = payload["probability_correct"]
        if type(probability) not in (int, float) or not math.isfinite(probability):
            raise ValueError("invalid probability")
        if not 0 <= probability <= 1:
            raise ValueError("probability outside range")
    except (TypeError, ValueError, json.JSONDecodeError):
        result["category"] = INVALID
        return result
    result.update(category=VALID, probability=float(probability))
    return result


def cache_key(model: str, body: dict[str, Any], endpoint: str = ENDPOINT) -> str:
    messages = body.get("messages", [])
    generation = {key: body.get(key) for key in
                  ("max_tokens", "temperature", "top_p", "stream")}
    return digest({
        "model_id": model,
        "endpoint": endpoint,
        "prompt_sha": digest(messages[0].get("content") if messages else None),
        "case_input_sha": digest(messages[1].get("content") if len(messages) > 1 else None),
        "generation_config_sha": digest(generation),
    })


def _segment(value: str) -> str:
    result = re.sub(r"[^A-Za-z0-9._-]", "_", value)
    if not result or result in (".", ".."):
        raise GateError("INVALID_CACHE_SEGMENT")
    return result


def dispatch_once(cache_root: Path, case_id: str, model: str,
                  body: dict[str, Any],
                  call: Callable[[dict[str, Any]], dict[str, Any]]) -> dict[str, Any]:
    key = cache_key(model, body)
    directory = Path(cache_root) / _segment(model) / _segment(case_id)
    final = directory / f"{key}.result.json"
    receipt = directory / f"{key}.dispatch.json"
    if final.exists():
        result = read_json(final)
        result["cache_hit"] = True
        return result
    if receipt.exists():
        return {"case_id": case_id, "model": model, "cache_key": key,
                "request_sha256": digest(body), "category": TIMEOUT,
                "probability": None, "cache_hit": True,
                "technical_detail": "DISPATCH_RESERVED_WITHOUT_TERMINAL_CACHE; REPLAY_FORBIDDEN"}
    freeze_json(receipt, {
        "case_id": case_id, "model": model, "cache_key": key,
        "request_sha256": digest(body), "reserved_at": now(),
        "endpoint": ENDPOINT, "authorization_header_persisted": False,
    })
    try:
        outcome = call(copy.deepcopy(body))
        if not isinstance(outcome, dict) or outcome.get("category") not in CATEGORIES:
            outcome = {"category": HTTP_ERROR, "probability": None,
                       "technical_detail": "CALL_RESULT_INVALID"}
    except Exception as exc:  # Reservation forbids an automatic replay.
        outcome = {"category": TIMEOUT, "probability": None,
                   "technical_detail": f"CALL_RAISED_AFTER_RESERVATION:{type(exc).__name__}"}
    result = {"case_id": case_id, "model": model, "cache_key": key,
              "request_sha256": digest(body), "cached_at": now(),
              "cache_hit": True, **outcome}
    freeze_json(final, result)
    return result


def run_cases(cache_root: Path, cases: list[dict[str, Any]],
              calls: dict[str, Callable[[dict[str, Any]], dict[str, Any]]]) -> dict[str, Any]:
    if not cases or cases[0].get("case_id") != "CASE_001":
        raise GateError("CASE_001_MUST_BE_FIRST")
    if set(calls) != set(MODELS):
        raise GateError("MODEL_CALL_MATRIX_MISMATCH")
    results = []
    first = cases[0]
    for model in MODELS:
        results.append(dispatch_once(cache_root, "CASE_001", model,
            chat_body(model, first["system"], first["user"]), calls[model]))
    if not all(row.get("category") == VALID for row in results):
        return {"gate_status": "BLOCKED", "results": results, "opened_cases": 1}
    for case in cases[1:]:
        for model in MODELS:
            results.append(dispatch_once(cache_root, case["case_id"], model,
                chat_body(model, case["system"], case["user"]), calls[model]))
    return {"gate_status": "PASS", "results": results, "opened_cases": len(cases)}


def _load_env(root: Path) -> None:
    allowed = {"SHOPAIKEY_API_KEY", "SHOPAIKEY_BASE_URL",
               "GEMINI_API_KEY", "GEMINI_BASE_URL"}
    path = root / ".env.local"
    if not path.is_file():
        return
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        if "=" not in line or line.lstrip().startswith("#"):
            continue
        name, value = line.split("=", 1)
        name, value = name.strip(), value.strip()
        if name not in allowed or os.environ.get(name):
            continue
        if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
            value = value[1:-1]
        if value:
            os.environ[name] = value


def read_configuration(root: Path) -> tuple[dict[str, Any], str]:
    _load_env(root)
    shop_key = os.environ.get("SHOPAIKEY_API_KEY", "").strip()
    legacy_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if shop_key and legacy_key and shop_key != legacy_key:
        raise GateError("AMBIGUOUS_CREDENTIAL_CONFIGURATION")
    key = shop_key or legacy_key
    if not key:
        raise GateError("SHOPAIKEY_API_KEY_MISSING")
    source = "SHOPAIKEY_API_KEY" if shop_key else "GEMINI_API_KEY"
    base = (os.environ.get("SHOPAIKEY_BASE_URL") or
            os.environ.get("GEMINI_BASE_URL") or
            "https://api.shopaikey.com").strip()
    parsed = urllib.parse.urlsplit(base)
    if (parsed.scheme != "https" or parsed.hostname != "api.shopaikey.com" or
            parsed.username or parsed.password or parsed.query or parsed.fragment):
        raise GateError("SHOPAIKEY_BASE_URL_INVALID")
    if parsed.path.rstrip("/") not in ("", "/v1"):
        raise GateError("SHOPAIKEY_BASE_PATH_INVALID")
    return {
        "endpoint": ENDPOINT, "endpoint_hostname": "api.shopaikey.com",
        "credential_variable": source, "credential_value_exported": False,
        "timeout_seconds": 180,
        "transport": "OpenAI-compatible Chat Completions",
    }, key


def provider_call(body: dict[str, Any], key: str,
                  timeout_seconds: int = 180) -> dict[str, Any]:
    request = urllib.request.Request(
        ENDPOINT, data=canonical(body).encode("utf-8"), method="POST",
        headers={"Authorization": f"Bearer {key}",
                 "Content-Type": "application/json", "Accept": "application/json"})
    started = time.perf_counter()
    status = None
    try:
        opener = urllib.request.build_opener(
            NoRedirect(), urllib.request.HTTPSHandler(context=ssl.create_default_context()))
        with opener.open(request, timeout=timeout_seconds) as response:
            status = response.status
            raw = json.loads(response.read().decode("utf-8"))
        result = classify_response(raw, status, body["model"])
    except urllib.error.HTTPError as exc:
        status = exc.code
        try:
            raw = json.loads(exc.read().decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            raw = {"error": {"message": "HTTP error body unavailable"}}
        result = classify_response(raw, status, body["model"])
    except (TimeoutError, urllib.error.URLError, OSError) as exc:
        result = {"category": TIMEOUT, "probability": None,
                  "http_status": status,
                  "technical_detail": f"NETWORK_OUTCOME_UNCERTAIN:{type(exc).__name__}"}
    except (ValueError, TypeError, json.JSONDecodeError):
        result = {"category": HTTP_ERROR, "probability": None,
                  "http_status": status, "technical_detail": "API_ENVELOPE_INVALID"}
    result.update(latency_ms=round((time.perf_counter() - started) * 1000, 3),
                  endpoint=ENDPOINT, credential_persisted=False)
    return result


def _skill(value: int) -> str:
    return f"S{int(value):02d}"


def build_user_message(payload: dict[str, Any]) -> str:
    if set(payload) != {"history", "target_skill_id"} or not isinstance(payload["history"], list):
        raise GateError("OUTBOUND_INPUT_ALLOWLIST_VIOLATION")
    lines = ["Historical interactions:"]
    for position, row in enumerate(payload["history"], 1):
        if set(row) != {"skill_id", "outcome", "sequence_order"} or row["outcome"] not in (0, 1):
            raise GateError("OUTBOUND_HISTORY_ALLOWLIST_VIOLATION")
        lines.append(f"{position}. skill={_skill(row['skill_id'])}, correct={int(row['outcome'])}")
    lines.extend(("", "Target skill:", _skill(payload["target_skill_id"])))
    return "\n".join(lines)


def load_cases(root: Path) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    from research_plan.final_experiments import rq1_llm_env_pilot as old
    from research_plan.final_experiments import rq1_llm_pilot as core

    frame, sample, membership = old.load_frozen_inputs(root)
    if sample.get("source_split") != "validation" or core.digest(sample["rows"]) != SAMPLE_SHA:
        raise GateError("FROZEN_VALIDATION_SAMPLE_CHANGED")
    old.parent.assert_validation_only(frame, sample["rows"], membership)
    cases, local = [], {}
    for index, row in enumerate(sample["rows"], 1):
        payload = core.target_payload(frame, row)
        if core.digest(payload) != row["model_input_sha256"]:
            raise GateError("FROZEN_MODEL_INPUT_CHANGED")
        case_id = f"CASE_{index:03d}"
        cases.append({"case_id": case_id, "system": SYSTEM,
                      "user": build_user_message(payload)})
        local[case_id] = {
            "target_interaction_id": row["target_interaction_id"],
            "actual_outcome": row["actual_outcome"],
            "frozen_bkt_probability": row["frozen_bkt_probability"],
            "model_input_sha256": row["model_input_sha256"],
            "history_length": row["history_length"],
        }
    if len(cases) != 100:
        raise GateError("FROZEN_CASE_COUNT_CHANGED")
    return cases, {"sample": sample, "local": local}


def _tree_digest(directory: Path) -> str:
    if not directory.is_dir():
        raise GateError("HISTORICAL_DIRECTORY_MISSING")
    hashes = {path.relative_to(directory).as_posix(): file_sha(path)
              for path in sorted(directory.rglob("*")) if path.is_file()}
    return digest(hashes)


def prepare(root: Path) -> Path:
    root = Path(root)
    directory = root / OUTPUT
    config, _ = read_configuration(root)
    cases, source = load_cases(root)
    protocol_path = directory / "CHAT_COMPLETIONS_PROTOCOL_FREEZE.json"
    if protocol_path.exists():
        protocol = read_json(protocol_path)
        if (protocol.get("sample_sha256") != SAMPLE_SHA or
                protocol.get("models") != list(MODELS) or
                protocol.get("endpoint") != ENDPOINT):
            raise GateError("EXISTING_CHAT_FREEZE_MISMATCH")
        return directory
    if directory.exists() and any(directory.iterdir()):
        raise GateError("EXISTING_UNBOUND_CHAT_GATE_DIRECTORY")
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "cache").mkdir()
    (directory / "HUMAN_REQUEST.md").write_bytes(REQUEST.read_bytes())
    sample_path = root / "final_research/rq1_llm_baseline/pilot_validation_v2/PILOT_SAMPLE_FREEZE.json"
    historical_sample = root / HISTORICAL / "PILOT_SAMPLE_FREEZE.json"
    if file_sha(sample_path) != file_sha(historical_sample):
        raise GateError("HISTORICAL_SAMPLE_COPY_MISMATCH")
    (directory / "PILOT_SAMPLE_FREEZE.json").write_bytes(sample_path.read_bytes())
    prompt = {"system_prompt": SYSTEM,
              "user_serialization": "relative order, opaque skill ID, historical outcome, target skill",
              "output_schema": {"probability_correct": "number in [0,1]"}}
    protocol = {
        "version": "step12l-chat-completions-gate-1.0.0",
        "created_at": now(), "official_request_sha256": file_sha(REQUEST),
        "sample_sha256": SAMPLE_SHA, "source_split": "validation",
        "sample": {"learners": 10, "targets": 100, "seed": 20260903},
        "models": list(MODELS), "endpoint": ENDPOINT,
        "transport": config["transport"],
        "credential_variable": config["credential_variable"],
        "credential_value_exported": False,
        "prompt_sha256": digest(prompt),
        "config": {"temperature": 0, "top_p": 1, "max_tokens": 2048,
                   "stream": False, "timeout_seconds": 180},
        "one_dispatch_max_per_model_case": True,
        "schema_retry_limit": 0, "technical_retry_limit": 0,
        "case_001_gate": "all four valid opens CASE_002..CASE_100; otherwise block",
        "outbound_allowlist": ["relative sequence order", "opaque skill_id",
                               "strictly historical binary outcome", "target skill_id"],
        "outbound_forbidden": ["learner ID", "PII", "target/future outcome",
                               "question content/key", "BKT/PFA output", "Graph", "WebDev content"],
        "test_authorized": False,
        "test_exposure": {"learners": 0, "interactions": 0},
        "historical_wrong_transport_preserved": True,
        "historical_wrong_transport_sha256": _tree_digest(root / HISTORICAL),
        "implementation_sha256": file_sha(Path(__file__)),
        **prompt,
    }
    protocol["protocol_sha256"] = digest(protocol)
    freeze_json(protocol_path, protocol)
    for model in MODELS:
        freeze_json(directory / f"MODEL_FREEZE_{model}.json", {
            "model": model, "sample_sha256": SAMPLE_SHA,
            "protocol_sha256": protocol["protocol_sha256"], "endpoint": ENDPOINT,
            "status": "FROZEN_NOT_EXECUTED", "substitution_allowed": False,
            "test_authorized": False,
        })
    freeze_json(directory / "CASE_INPUT_HASHES.json", {
        case["case_id"]: {"user_message_sha256": digest(case["user"]),
                          "model_input_sha256": source["local"][case["case_id"]]["model_input_sha256"]}
        for case in cases
    })
    freeze_json(directory / "PREEXECUTION_AUDIT.json", {
        "status": "PASS", "checked_at": now(), "source_split": "validation",
        "sample_sha256": SAMPLE_SHA, "case_count": 100, "learner_count": 10,
        "test_rows_loaded_for_inference": 0,
        "test_exposure": {"learners": 0, "interactions": 0},
        "forbidden_fields_in_outbound_bodies": 0, "credential_exported": False,
    })
    return directory


def _write_csv(path: Path, rows: list[dict[str, Any]], fields: list[str]) -> None:
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def _summaries(results: list[dict[str, Any]]) -> list[dict[str, Any]]:
    summaries = []
    for model in MODELS:
        rows = [row for row in results if row["model"] == model]
        valid = [row for row in rows if row["category"] == VALID]
        latency = [float(row["latency_ms"]) for row in rows
                   if row.get("latency_ms") is not None]
        failures = [row["category"] for row in rows if row["category"] != VALID]
        summaries.append({
            "model": model, "attempted": len(rows), "valid": len(valid),
            "valid_rate": len(valid) / len(rows) if rows else None,
            "terminal_category": failures[-1] if failures else (VALID if rows else None),
            "mean_latency_ms": sum(latency) / len(latency) if latency else None,
            "reported_models": sorted({row["reported_model"] for row in rows
                                       if row.get("reported_model")}),
            "input_tokens": sum(row["input_tokens"] for row in rows
                                if row.get("input_tokens") is not None) or None,
            "output_tokens": sum(row["output_tokens"] for row in rows
                                 if row.get("output_tokens") is not None) or None,
            "total_tokens": sum(row["total_tokens"] for row in rows
                                if row.get("total_tokens") is not None) or None,
        })
    return summaries


def render_outputs(directory: Path, manifest: dict[str, Any]) -> None:
    results = manifest["results"]
    fields = ["case_id", "model", "category", "probability", "actual_outcome",
              "frozen_bkt_probability", "history_length", "http_status",
              "finish_reason", "reported_model", "input_tokens", "output_tokens",
              "total_tokens", "latency_ms", "request_sha256", "cache_key",
              "technical_detail"]
    _write_csv(directory / "CHAT_COMPLETIONS_PREDICTIONS.csv", results, fields)
    for model in MODELS:
        _write_csv(directory / f"PREDICTIONS_{model}.csv",
                   [row for row in results if row["model"] == model], fields)
    summaries = _summaries(results)
    _write_csv(directory / "MODEL_OPERATIONAL_SUMMARY.csv", summaries,
               list(summaries[0]))
    case_one = [row for row in results if row["case_id"] == "CASE_001"]
    write_json(directory / "CASE_001_GATE_RESULT.json", {
        "gate_status": manifest["gate_status"],
        "all_four_valid": all(row["category"] == VALID for row in case_one),
        "results": case_one,
        "case_002_to_100_opened": manifest["opened_cases"] > 1,
    })
    (directory / "LEAKAGE_AND_TRANSPORT_AUDIT.md").write_text(
        "# Leakage and Transport Audit\n\n"
        "Status: PASS. Source split: VALIDATION. Held-out TEST exposure: 0 learners / 0 interactions.\n\n"
        "Every request used `POST https://api.shopaikey.com/v1/chat/completions`, Bearer auth, "
        "`max_tokens=2048`, temperature 0, top_p 1, and stream false. Persisted payload evidence "
        "contains only relative sequence order, opaque skill IDs, historical binary outcomes, and "
        "target skill ID. No credential, learner identifier, target outcome, future event, question "
        "content, BKT/PFA output, Graph data, or WebDev content was transmitted.\n",
        encoding="utf-8")
    lines = [
        "# Step 12L-X Chat Completions Gate Report", "",
        f"Status = {manifest['status']}",
        f"MULTIMODEL_GATE = {manifest['gate_status']}",
        "HUMAN VERIFY REQUIRED = YES", "", "## Corrected transport", "",
        "This additive run uses ShopAIKey OpenAI-compatible Chat Completions. Historical "
        "`generateContent` artifacts remain immutable and are transport-history only, not "
        "model-performance evidence.", "",
        f"Validation sample SHA = `{SAMPLE_SHA}`",
        "Validation sample = 10 learners / 100 targets / seed 20260903",
        f"Endpoint = `{ENDPOINT}`", "Token parameter = `max_tokens=2048`",
        "One outbound dispatch maximum per `(model, case)` = YES",
        "Technical/schema retries = 0 / 0",
        "Held-out TEST exposure = 0 learners / 0 interactions",
        "Original RQ1 = CLOSED_IMMUTABLE", "", "## CASE_001 gate", "",
    ]
    for row in case_one:
        lines.append(f"- `{row['model']}`: `{row['category']}`; probability={row.get('probability')}; "
                     f"HTTP={row.get('http_status')}; reported_model={row.get('reported_model') or 'NOT_AVAILABLE'}")
    lines.extend(["", f"CASE_002..CASE_100 opened = {'YES' if manifest['opened_cases'] > 1 else 'NO'}",
                  "", "## Operational summary", "",
                  "| Model | Attempted | Valid | Valid rate | Terminal category | Mean latency ms |",
                  "| --- | ---: | ---: | ---: | --- | ---: |"])
    for row in summaries:
        rate = f"{row['valid_rate']:.3f}" if row["valid_rate"] is not None else "N/A"
        latency = f"{row['mean_latency_ms']:.3f}" if row["mean_latency_ms"] is not None else "N/A"
        lines.append(f"| {row['model']} | {row['attempted']} | {row['valid']} | {rate} | "
                     f"{row['terminal_category']} | {latency} |")
    lines.extend(["", "## Interpretation boundary", "",
                  "This is a validation-only transport and feasibility check comparing frozen "
                  "fitted BKT with zero-shot general-purpose LLM inference. Failed outputs are "
                  "not imputed. No held-out TEST call, confirmatory superiority claim, pedagogical "
                  "claim, or model substitution is permitted.", "",
                  "HUMAN VERIFY REQUIRED: YES"])
    (directory / REPORT).write_text("\n".join(lines) + "\n", encoding="utf-8")


def package(directory: Path, manifest: dict[str, Any]) -> None:
    archive_path = directory / "STEP_12L_X_CHAT_COMPLETIONS_GATE_PACKAGE.zip"
    if archive_path.exists():
        archive_path.unlink()
    manifest_path = directory / "ARTIFACT_MANIFEST.json"
    members = [path for path in sorted(directory.rglob("*"))
               if path.is_file() and path not in (archive_path, manifest_path)]
    hashes = {path.relative_to(directory).as_posix(): file_sha(path) for path in members}
    write_json(manifest_path, {
        "created_at": now(), "sample_sha256": SAMPLE_SHA,
        "gate_status": manifest["gate_status"],
        "test_exposure": {"learners": 0, "interactions": 0},
        "artifact_sha256": hashes,
    })
    members.append(manifest_path)
    with zipfile.ZipFile(archive_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for path in members:
            archive.write(path, path.relative_to(directory).as_posix())


def execute(root: Path) -> dict[str, Any]:
    root = Path(root)
    directory = prepare(root)
    config, key = read_configuration(root)
    cases, source = load_cases(root)
    calls = {model: (lambda body, secret=key:
                     provider_call(body, secret, config["timeout_seconds"]))
             for model in MODELS}
    outcome = run_cases(directory / "cache", cases, calls)
    results = outcome["results"]
    for row in results:
        row.update(source["local"][row["case_id"]])
    manifest = {
        "status": "COMPLETE" if outcome["gate_status"] == "PASS" and len(results) == 400 else "BLOCKED",
        "gate_status": outcome["gate_status"], "finished_at": now(),
        "opened_cases": outcome["opened_cases"],
        "outbound_dispatches": len(results),
        "expected_dispatches": 400 if outcome["gate_status"] == "PASS" else 4,
        "sample_sha256": SAMPLE_SHA,
        "test_exposure": {"learners": 0, "interactions": 0},
        "technical_retries": 0, "schema_retries": 0,
        "model_substitutions": 0, "credential_exported": False,
        "results": results,
    }
    write_json(directory / "GATE_EXECUTION_MANIFEST.json", manifest)
    render_outputs(directory, manifest)
    package(directory, manifest)
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=("prepare", "execute", "report"))
    parser.add_argument("--root", default=str(Path(__file__).resolve().parents[2]))
    args = parser.parse_args()
    root = Path(args.root).resolve()
    if args.command == "prepare":
        directory = prepare(root)
        print(canonical({"status": "PREPARED_NO_CALLS", "directory": str(directory),
                         "sample_sha256": SAMPLE_SHA}))
    elif args.command == "execute":
        manifest = execute(root)
        print(canonical({"status": manifest["status"],
                         "gate_status": manifest["gate_status"],
                         "dispatches": manifest["outbound_dispatches"],
                         "test_exposure": manifest["test_exposure"]}))
    else:
        directory = root / OUTPUT
        manifest = read_json(directory / "GATE_EXECUTION_MANIFEST.json")
        render_outputs(directory, manifest)
        package(directory, manifest)
        print(canonical({"status": "REPORT_RENDERED",
                         "gate_status": manifest["gate_status"]}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
