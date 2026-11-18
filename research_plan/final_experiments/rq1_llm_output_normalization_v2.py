"""Prospective model-agnostic output normalization for Step 12L-XB.

The parser accepts bare strict JSON or the identical JSON inside exactly one
Markdown fence. It performs no numeric extraction, prose removal, conversion,
or model-specific repair.
"""
from __future__ import annotations

import hashlib
import json
import math
from typing import Any

VALID = "VALID_PROBABILITY"
INVALID = "SUCCESS_SCHEMA_INVALID"
NONE = "NONE"
FENCE = "SINGLE_CODE_FENCE_REMOVAL"

PARSER_SPEC = {
    "version": "output-normalization-v2.0.0",
    "accepted_forms": [
        "bare JSON object",
        "one exact Markdown fence labelled json containing only the JSON object",
        "one exact unlabelled Markdown fence containing only the JSON object",
    ],
    "allowed_transformation": FENCE,
    "json_schema": {
        "type": "object",
        "required": ["probability_correct"],
        "additionalProperties": False,
        "probability_correct": "finite number in [0,1] excluding bool",
    },
    "forbidden": [
        "prose removal", "multiple object selection", "regex numeric recovery",
        "percentage conversion", "fraction evaluation", "reasoning extraction",
        "manual editing", "LLM repair", "model-specific parsing",
    ],
}


def canonical(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"), allow_nan=False)


PARSER_V2_SHA256 = hashlib.sha256(canonical(PARSER_SPEC).encode()).hexdigest()


def _unique_pairs(rows: list[tuple[str, Any]]) -> dict[str, Any]:
    result = {}
    for key, value in rows:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def _unwrap_exact_single_fence(text: str) -> tuple[str, str]:
    stripped = text.strip()
    lines = stripped.splitlines()
    if not lines or not lines[0].startswith("```"):
        return stripped, NONE
    if lines[0] not in ("```", "```json") or len(lines) < 3 or lines[-1] != "```":
        raise ValueError("invalid fence")
    inner_lines = lines[1:-1]
    if any("```" in line for line in inner_lines):
        raise ValueError("nested or multiple fence")
    return "\n".join(inner_lines).strip(), FENCE


def parse_probability_v2(text: Any) -> dict[str, Any]:
    result = {"status": INVALID, "probability": None, "normalization": NONE}
    if not isinstance(text, str):
        return result
    try:
        normalized, normalization = _unwrap_exact_single_fence(text)
        payload = json.loads(normalized, object_pairs_hook=_unique_pairs)
        if not isinstance(payload, dict) or set(payload) != {"probability_correct"}:
            raise ValueError("invalid object schema")
        probability = payload["probability_correct"]
        if type(probability) not in (int, float) or not math.isfinite(probability):
            raise ValueError("invalid probability type")
        if not 0 <= probability <= 1:
            raise ValueError("probability outside range")
    except (TypeError, ValueError, json.JSONDecodeError):
        return result
    return {"status": VALID, "probability": float(probability),
            "normalization": normalization}
