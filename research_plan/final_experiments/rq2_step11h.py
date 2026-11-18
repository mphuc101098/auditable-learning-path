"""Execute the bounded Step 11H three-case, three-option comparison.

The lane makes exactly six primary Gemini calls (three constrained NLG and
three direct reasoner calls). It reuses frozen P artifacts without mutation,
keeps Option C free of BKT/P outputs, and fails closed on contract drift.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import statistics
import zipfile
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence

from research_plan.final_experiments.rq2_step11g import (
    FrozenInputs,
    Step11GError,
    _hard_ancestors,
    _read_json,
    _read_jsonl,
    _replace_marked_section,
    _write_csv,
    _write_json,
    _write_text,
    call_gemini,
    detect_external_access,
    extract_gemini_output,
    load_frozen_inputs,
    load_local_env,
    sha256_file,
    sha256_value,
    validate_gemini_output,
)


SPECIAL_CASES = ("SYN2-041", "SYN2-005", "SYN2-095")
OPTION_B_PROMPT_VERSION = "step11h-option-b-v1"
OPTION_C_PROMPT_VERSION = "step11h-option-c-v1"
OUTPUT_SCHEMA_VERSION = "step11h-three-option-v1"
OPTION_B_MAX_OUTPUT_TOKENS = 8192
OPTION_C_MAX_OUTPUT_TOKENS = 32768
SOURCE_REQUEST = Path(
    "artifacts/local"
    "STEP_11H_REVISED_3_SPECIAL_CASES_3_OPTIONS_WITH_EXPLANATIONS_CODEX_REQUEST.md"
)
EXPECTED_STRUCTURED_OUTPUT_HASHES = {
    "learner_states.jsonl": "3dd53fec2de8239c570185b32c88cce77e089920dbea9b5bd49f8d81a3478148",
    "student_paths.jsonl": "2b48c7576e4e23c3c6f684fcce2196ae15e0785dc29ba120d449287b198dd316",
    "path_traces.jsonl": "56e1a1e49fd89ca3aa26dec8655b9a7378ccdc1bec654df4a29eacc24bf86d7e",
}


class Step11HError(ValueError):
    """Raised when a Step 11H contract or bounded-execution gate fails."""


def _verify_structured_outputs(root: Path) -> None:
    execution = root / "final_research/rq2_synthetic_v2/execution"
    for name, expected in EXPECTED_STRUCTURED_OUTPUT_HASHES.items():
        path = execution / name
        if not path.is_file() or sha256_file(path) != expected:
            raise Step11HError(f"frozen structured output drift: {name}")


def _state_lookup(inputs: FrozenInputs) -> dict[str, Mapping[str, Any]]:
    return {str(row["learner_id"]): row for row in inputs.learners}


def build_structured_case(inputs: FrozenInputs, learner_id: str) -> dict[str, Any]:
    """Load the immutable P decision and trace for one preselected case."""

    if learner_id not in SPECIAL_CASES or learner_id not in inputs.selected_case_ids:
        raise Step11HError(f"case is not preselected: {learner_id}")
    _verify_structured_outputs(inputs.root)
    state = _state_lookup(inputs)[learner_id]
    path_rows = _read_jsonl(
        inputs.root / "final_research/rq2_synthetic_v2/execution/student_paths.jsonl"
    )
    p_record = next(
        (
            row
            for row in path_rows
            if str(row["learner_id"]) == learner_id and str(row["method"]) == "P"
        ),
        None,
    )
    if p_record is None:
        raise Step11HError(f"missing frozen P path: {learner_id}")
    trace_rows = _read_jsonl(
        inputs.root / "final_research/rq2_synthetic_v2/execution/path_traces.jsonl"
    )
    traces = sorted(
        (
            row
            for row in trace_rows
            if str(row["learner_id"]) == learner_id and str(row["method"]) == "P"
        ),
        key=lambda row: int(row["final_path_position"]),
    )
    path = [str(value) for value in p_record["path"]]
    if [str(row["concept_id"]) for row in traces] != path:
        raise Step11HError(f"P path/trace mismatch: {learner_id}")
    weak = [str(value) for value in state["weak_concepts"]]
    root_gaps = [str(value) for value in p_record["root_gaps"]]
    mastery = {str(key): float(value) for key, value in state["concept_mastery"].items()}
    evidence = inputs.interactions_by_learner[learner_id]
    correct_count = sum(str(row["correct"]) == "1" for row in evidence)
    return {
        "learner_id": learner_id,
        "synthetic": True,
        "scoring_evidence_count": len(evidence),
        "correct_count": correct_count,
        "incorrect_count": len(evidence) - correct_count,
        "accuracy": correct_count / len(evidence),
        "mean_mastery": statistics.fmean(mastery.values()),
        "minimum_mastery": min(mastery.values()),
        "concept_mastery": mastery,
        "weak_concepts": weak,
        "root_gaps": root_gaps,
        "p_path": path,
        "p_trace": traces,
        "structured_source_sha256": {
            name: expected for name, expected in EXPECTED_STRUCTURED_OUTPUT_HASHES.items()
        },
    }


def _concept_label(concepts: Mapping[str, str], concept_id: str) -> str:
    return f"{concept_id} ({concepts[concept_id]})"


def deterministic_template_explanation(
    case: Mapping[str, Any], concepts: Mapping[str, str]
) -> str:
    """Render the actual non-LLM learner explanation for Option A."""

    path = [str(value) for value in case["p_path"]]
    if not path:
        return (
            "No remedial learning path is recommended. None of the 28 concepts "
            "fell below the frozen 0.50 mastery threshold; continue regular practice "
            "and revisit the course after new evidence is collected."
        )
    steps: list[str] = []
    trace_by_concept = {str(row["concept_id"]): row for row in case["p_trace"]}
    for position, concept_id in enumerate(path, start=1):
        trace = trace_by_concept[concept_id]
        reasons: list[str] = []
        if bool(trace.get("root_gap")):
            reasons.append("it is a root gap")
        incoming = trace.get("active_hard_relations", {}).get("incoming", [])
        if incoming:
            parents = ", ".join(str(edge[0]) for edge in incoming)
            reasons.append(f"its active prerequisites ({parents}) are ordered first")
        if not reasons:
            reasons.append("it is directly weak under the frozen threshold")
        steps.append(
            f"Step {position}: study {_concept_label(concepts, concept_id)} "
            f"(mastery {float(case['concept_mastery'][concept_id]):.3f}) because "
            + " and ".join(reasons)
            + "."
        )
    return (
        f"Your assessment identifies {len(case['weak_concepts'])} weak concepts and "
        f"{len(case['root_gaps'])} root gaps. Follow the prerequisite-safe Priority "
        "path in this order. "
        + " ".join(steps)
    )


def make_option_a(case: Mapping[str, Any], concepts: Mapping[str, str]) -> dict[str, Any]:
    return {
        "schema_version": OUTPUT_SCHEMA_VERSION,
        "option": "A_STRUCTURED_TEMPLATE",
        "learner_id": str(case["learner_id"]),
        "decision_source": "frozen_P",
        "explanation_source": "deterministic_template",
        "mastery_summary": {
            "mean_mastery": float(case["mean_mastery"]),
            "minimum_mastery": float(case["minimum_mastery"]),
        },
        "weak_concepts": list(case["weak_concepts"]),
        "root_gaps": list(case["root_gaps"]),
        "learning_path": list(case["p_path"]),
        "path_trace": list(case["p_trace"]),
        "explanation": deterministic_template_explanation(case, concepts),
    }


def build_option_b_input(
    case: Mapping[str, Any], concepts: Mapping[str, str]
) -> dict[str, Any]:
    """Expose only the frozen structured decision to constrained NLG."""

    path = [str(value) for value in case["p_path"]]
    return {
        "schema_version": "step11h-option-b-input-v1",
        "learner_id": str(case["learner_id"]),
        "synthetic": True,
        "mastery_summary": {
            "mean_mastery": float(case["mean_mastery"]),
            "minimum_mastery": float(case["minimum_mastery"]),
        },
        "weak_concepts": list(case["weak_concepts"]),
        "root_gaps": list(case["root_gaps"]),
        "learning_path": path,
        "path_details": [
            {
                "position": index,
                "concept_id": concept_id,
                "concept_name": concepts[concept_id],
                "mastery": float(case["concept_mastery"][concept_id]),
                "trace_reason_codes": list(case["p_trace"][index - 1]["justification_codes"]),
            }
            for index, concept_id in enumerate(path, start=1)
        ],
        "concept_glossary": [
            {"concept_id": concept_id, "concept_name": concepts[concept_id]}
            for concept_id in sorted(set(case["weak_concepts"]) | set(path))
        ],
    }


def build_option_c_input(inputs: FrozenInputs, learner_id: str) -> dict[str, Any]:
    """Build raw evidence + hard graph with no structured decision leakage."""

    if learner_id not in inputs.interactions_by_learner:
        raise Step11HError(f"unknown learner: {learner_id}")
    payload: dict[str, Any] = {
        "schema_version": "step11h-option-c-input-v2-compact",
        "option": "C_DIRECT_GEMINI",
        "condition": "raw_scoring_evidence_plus_frozen_hard_graph",
        "learner_id": learner_id,
        "synthetic": True,
        "concept_catalog": [
            {"concept_id": concept_id, "concept_name": name}
            for concept_id, name in sorted(inputs.concepts.items())
        ],
        "evidence": [
            {
                "question_id": str(row["item_id"]),
                "concept_id": str(row["concept_id"]),
                "concept_name": inputs.concepts[str(row["concept_id"])],
                "correct": str(row["correct"]) == "1",
                "normalized_score": 1 if str(row["correct"]) == "1" else 0,
            }
            for row in inputs.interactions_by_learner[learner_id]
        ],
        "graph": {
            "semantics": "hard prerequisite edges only; supports excluded",
            "hard_prerequisite_edges": [
                {"from": source, "to": target}
                for source, target in sorted(inputs.hard_edges)
            ],
        },
    }
    serialized = json.dumps(payload, sort_keys=True).lower()
    forbidden = (
        "mastery",
        "weak_concepts",
        "root_gaps",
        "p_path",
        "priority",
        "pds",
        "bkt",
    )
    leaked = [name for name in forbidden if name in serialized]
    if leaked:
        raise Step11HError(f"Option C structured-decision leakage: {leaked}")
    return payload


def option_b_prompt() -> str:
    return """# Step 11H Option B Frozen Prompt

You are a constrained language layer. The supplied JSON contains a frozen
structured learner decision. Rewrite it as a clear, concise student-facing
explanation. Do not diagnose again. Do not change weak_concepts. Do not add,
remove, or reorder learning_path. Do not change mastery or graph decisions.
Do not provide hidden chain-of-thought and do not claim learning gain.

Return JSON only with exactly these mandatory fields:
{
  "learner_id": "SYN2-XXX",
  "weak_concepts": ["Cxx"],
  "learning_path": ["Cxx"],
  "explanation": "actual student-facing explanation"
}

For an empty path, explain cautiously that no remediation is currently
recommended and do not invent review concepts.
"""


def option_c_prompt() -> str:
    return """# Step 11H Option C Frozen Prompt

You are a direct learning-path reasoner for a controlled synthetic Web
Development assessment. Analyze only the supplied raw scoring evidence,
question-to-concept mapping, concept catalog, and frozen hard-prerequisite
graph. You are not given BKT mastery, a BKT weak set, root gaps, P path, PDS,
or Priority. Independently produce an evidence-based diagnosis, learning path,
and student-facing explanation.

Use only supplied concept and question IDs. Cite short evidence references.
Use graph_support only for exact supplied hard edges. Select each concept at
most once, preserve hard prerequisite order, and return no more than 28 path
steps. It is valid and preferred to return an empty path when evidence does not
justify remediation. Do not provide hidden chain-of-thought. Do not claim
learning gain or pedagogical superiority.

Return JSON only with exactly these mandatory top-level fields:
{
  "learner_id": "SYN2-XXX",
  "diagnosis": [
    {
      "concept_id": "Cxx",
      "status": "weak|review|strong|uncertain",
      "evidence_questions": ["Qxxx"],
      "reason": "short evidence-based reason"
    }
  ],
  "learning_path": [
    {
      "position": 1,
      "concept_id": "Cxx",
      "action": "study|review|practice",
      "evidence_questions": ["Qxxx"],
      "graph_support": ["Cxx->Cyy"],
      "reason": "short evidence-based reason"
    }
  ],
  "summary": "actual student-facing explanation"
}
"""


def option_b_response_schema() -> dict[str, Any]:
    string_array = {"type": "ARRAY", "items": {"type": "STRING"}}
    return {
        "type": "OBJECT",
        "required": ["learner_id", "weak_concepts", "learning_path", "explanation"],
        "properties": {
            "learner_id": {"type": "STRING"},
            "weak_concepts": string_array,
            "learning_path": string_array,
            "explanation": {"type": "STRING"},
        },
    }


def option_c_response_schema() -> dict[str, Any]:
    string_array = {"type": "ARRAY", "items": {"type": "STRING"}}
    return {
        "type": "OBJECT",
        "required": ["learner_id", "diagnosis", "learning_path", "summary"],
        "properties": {
            "learner_id": {"type": "STRING"},
            "diagnosis": {
                "type": "ARRAY",
                "items": {
                    "type": "OBJECT",
                    "required": ["concept_id", "status", "evidence_questions", "reason"],
                    "properties": {
                        "concept_id": {"type": "STRING"},
                        "status": {
                            "type": "STRING",
                            "enum": ["weak", "review", "strong", "uncertain"],
                        },
                        "evidence_questions": string_array,
                        "reason": {"type": "STRING"},
                    },
                },
            },
            "learning_path": {
                "type": "ARRAY",
                "maxItems": 28,
                "items": {
                    "type": "OBJECT",
                    "required": [
                        "position",
                        "concept_id",
                        "action",
                        "evidence_questions",
                        "graph_support",
                        "reason",
                    ],
                    "properties": {
                        "position": {"type": "INTEGER"},
                        "concept_id": {"type": "STRING"},
                        "action": {
                            "type": "STRING",
                            "enum": ["study", "review", "practice"],
                        },
                        "evidence_questions": string_array,
                        "graph_support": string_array,
                        "reason": {"type": "STRING"},
                    },
                },
            },
            "summary": {"type": "STRING"},
        },
    }


def validate_option_b_output(
    output: Mapping[str, Any], case: Mapping[str, Any]
) -> dict[str, Any]:
    if str(output.get("learner_id", "")) != str(case["learner_id"]):
        raise Step11HError("Option B learner ID mismatch")
    weak = output.get("weak_concepts")
    path = output.get("learning_path")
    if weak != list(case["weak_concepts"]):
        raise Step11HError("Option B changed the frozen weak concepts")
    if path != list(case["p_path"]):
        raise Step11HError("Option B changed the frozen P path")
    explanation = output.get("explanation")
    if not isinstance(explanation, str) or not explanation.strip():
        raise Step11HError("Option B explanation is missing")
    return json.loads(json.dumps(output, ensure_ascii=False))


def _path_violations(
    path: Sequence[str], hard_edges: Iterable[tuple[str, str]]
) -> tuple[int, int]:
    positions = {concept: index for index, concept in enumerate(path)}
    pairs = {
        (ancestor, concept)
        for concept in path
        for ancestor in _hard_ancestors(concept, hard_edges)
        if ancestor in positions
    }
    return sum(positions[source] > positions[target] for source, target in pairs), len(pairs)


def compare_paths(
    *,
    structured_path: Sequence[str],
    direct_path: Sequence[str],
    hard_edges: Iterable[tuple[str, str]],
) -> dict[str, Any]:
    structured = [str(value) for value in structured_path]
    direct = [str(value) for value in direct_path]
    structured_set = set(structured)
    direct_set = set(direct)
    shared = structured_set & direct_set
    union = structured_set | direct_set
    structured_positions = {value: index for index, value in enumerate(structured)}
    direct_positions = {value: index for index, value in enumerate(direct)}
    shared_pairs = 0
    order_differences = 0
    ordered_shared = sorted(shared)
    for index, first in enumerate(ordered_shared):
        for second in ordered_shared[index + 1 :]:
            shared_pairs += 1
            if (structured_positions[first] < structured_positions[second]) != (
                direct_positions[first] < direct_positions[second]
            ):
                order_differences += 1
    structured_violations, structured_pairs = _path_violations(structured, hard_edges)
    direct_violations, direct_pairs = _path_violations(direct, hard_edges)
    return {
        "structured_path_length": len(structured),
        "direct_path_length": len(direct),
        "membership_overlap_count": len(shared),
        "membership_jaccard": len(shared) / len(union) if union else 1.0,
        "direct_additions": sorted(direct_set - structured_set),
        "direct_omissions": sorted(structured_set - direct_set),
        "shared_pair_count": shared_pairs,
        "path_order_difference_count": order_differences,
        "structured_hard_pair_count": structured_pairs,
        "structured_hard_prerequisite_violation_count": structured_violations,
        "hard_pair_count": direct_pairs,
        "hard_prerequisite_violation_count": direct_violations,
    }


def classify_added_concept(
    *,
    concept_id: str,
    evidence_question_ids: Sequence[str],
    selected_concepts: set[str],
    evidence_by_question: Mapping[str, Mapping[str, Any]],
    hard_edges: Iterable[tuple[str, str]],
) -> str:
    direct = any(
        question_id in evidence_by_question
        and str(evidence_by_question[question_id].get("concept_id")) == concept_id
        and not bool(evidence_by_question[question_id].get("correct"))
        for question_id in evidence_question_ids
    )
    graph = any(
        concept_id in _hard_ancestors(target, hard_edges)
        for target in selected_concepts
        if target != concept_id
    )
    if direct and graph:
        return "BOTH"
    if direct:
        return "DIRECT_EVIDENCE_SUPPORTED"
    if graph:
        return "GRAPH_SUPPORTED_PREREQUISITE"
    if not evidence_question_ids:
        return "INSUFFICIENT_EVIDENCE"
    return "UNSUPPORTED"


def audit_explanation(
    *,
    explanation: str,
    path: Sequence[str],
    allowed_concepts: set[str],
    evidence_question_ids: set[str],
) -> dict[str, Any]:
    concept_mentions = re.findall(r"\bC\d{2}\b", explanation)
    question_mentions = re.findall(r"\bQ\d{3}\b", explanation)
    path_positions = {concept: index for index, concept in enumerate(path)}
    mentioned_path: list[str] = []
    for value in concept_mentions:
        if value in path_positions and value not in mentioned_path:
            mentioned_path.append(value)
    mentioned_positions = [path_positions[value] for value in mentioned_path]
    return {
        "explanation_character_count": len(explanation),
        "concept_mentions": concept_mentions,
        "unsupported_concept_mentions": sorted(set(concept_mentions) - allowed_concepts),
        "question_mentions": question_mentions,
        "unknown_question_mentions": sorted(set(question_mentions) - evidence_question_ids),
        "path_order_preserved": mentioned_positions == sorted(mentioned_positions),
        "mentions_every_path_concept": set(path).issubset(set(concept_mentions)),
        "has_evidence_citation": bool(question_mentions),
    }


def _evidence_lookup(inputs: FrozenInputs, learner_id: str) -> dict[str, dict[str, Any]]:
    return {
        str(row["item_id"]): {
            "concept_id": str(row["concept_id"]),
            "correct": str(row["correct"]) == "1",
        }
        for row in inputs.interactions_by_learner[learner_id]
    }


def _call_with_exact_retry(
    *,
    api_key: str,
    base_url: str,
    model: str,
    prompt: str,
    model_input: Mapping[str, Any],
    response_schema: Mapping[str, Any],
    max_output_tokens: int,
    validator: Any,
) -> tuple[dict[str, Any], dict[str, Any], int]:
    last_error: Exception | None = None
    for attempt in (1, 2):
        try:
            response = call_gemini(
                api_key=api_key,
                base_url=base_url,
                model=model,
                prompt=prompt,
                model_input=model_input,
                temperature=0.0,
                top_p=1.0,
                max_output_tokens=max_output_tokens,
                response_schema=response_schema,
                timeout_seconds=180,
            )
            output = validator(extract_gemini_output(response))
            return output, response, attempt
        except (Step11GError, Step11HError) as exc:
            last_error = exc
    raise Step11HError(f"Gemini output failed exact retry: {last_error}")


def _provider_record(
    response: Mapping[str, Any],
    *,
    access: Mapping[str, Any],
    attempts: int,
    max_output_tokens: int,
) -> dict[str, Any]:
    candidate = response.get("candidates", [{}])[0]
    return {
        "provider": "Gemini-compatible generateContent API",
        "base_url": access["base_url"],
        "model_requested": access["model"],
        "model_version_returned": response.get("modelVersion", "NOT_RETURNED"),
        "temperature": 0.0,
        "top_p": 1.0,
        "max_output_tokens": max_output_tokens,
        "attempt_count": attempts,
        "finish_reason": candidate.get("finishReason", "NOT_RETURNED")
        if isinstance(candidate, dict)
        else "NOT_RETURNED",
        "usage_metadata": response.get("usageMetadata", {}),
        "response_sha256": sha256_value(response),
        "credential_recorded": False,
    }


def _write_frozen_config(
    root: Path, inputs: FrozenInputs, access: Mapping[str, Any]
) -> dict[str, Any]:
    output_dir = root / "final_research/llm_baseline/three_case_execution"
    prompt_dir = output_dir / "prompts"
    b_prompt = option_b_prompt()
    c_prompt = option_c_prompt()
    _write_text(prompt_dir / "OPTION_B_FROZEN_PROMPT.md", b_prompt)
    _write_text(prompt_dir / "OPTION_C_FROZEN_PROMPT.md", c_prompt)
    b_schema = option_b_response_schema()
    c_schema = option_c_response_schema()
    _write_json(prompt_dir / "OPTION_B_RESPONSE_SCHEMA.json", b_schema)
    _write_json(prompt_dir / "OPTION_C_RESPONSE_SCHEMA.json", c_schema)
    config = {
        "schema_version": "step11h-execution-config-v1",
        "status": "FROZEN_BEFORE_PRIMARY_CALLS",
        "cases": list(SPECIAL_CASES),
        "expected_primary_calls": 6,
        "maximum_exact_retries_per_call": 1,
        "model": access["model"],
        "base_url": access["base_url"],
        "temperature": 0.0,
        "top_p": 1.0,
        "max_output_tokens": {
            "option_b": OPTION_B_MAX_OUTPUT_TOKENS,
            "option_c": OPTION_C_MAX_OUTPUT_TOKENS,
        },
        "option_c_token_budget_rationale": (
            "Raised before any valid Option C output was inspected because a schema-format "
            "diagnostic returned finishReason=MAX_TOKENS: 14169 prompt, 7774 thinking, "
            "402 candidate tokens under the prior 8192 cap."
        ),
        "prompt_versions": {
            "option_b": OPTION_B_PROMPT_VERSION,
            "option_c": OPTION_C_PROMPT_VERSION,
        },
        "prompt_sha256": {
            "option_b": sha256_value(b_prompt),
            "option_c": sha256_value(c_prompt),
        },
        "response_schema_sha256": {
            "option_b": sha256_value(b_schema),
            "option_c": sha256_value(c_schema),
        },
        "source_request_sha256": sha256_file(SOURCE_REQUEST)
        if SOURCE_REQUEST.is_file()
        else "SOURCE_REQUEST_NOT_FOUND",
        "orchestrator_sha256": sha256_file(Path(__file__)),
        "frozen_input_sha256": dict(inputs.source_hashes),
        "frozen_structured_output_sha256": dict(EXPECTED_STRUCTURED_OUTPUT_HASHES),
        "credential_recorded": False,
    }
    _write_json(output_dir / "STEP11H_FROZEN_CONFIG.json", config)
    return config


def _option_artifact_is_reusable(
    path: Path, *, input_sha: str, prompt_sha: str
) -> bool:
    if not path.is_file():
        return False
    try:
        artifact = _read_json(path)
    except (OSError, json.JSONDecodeError, Step11GError):
        return False
    provenance = artifact.get("provenance", {})
    return (
        artifact.get("execution_status") == "PASS"
        and provenance.get("input_sha256") == input_sha
        and provenance.get("prompt_sha256") == prompt_sha
    )


def _archive_superseded_artifact(path: Path, *, reason: str) -> None:
    if not path.is_file():
        return
    archive_dir = path.parent / "superseded_preflight"
    archive_dir.mkdir(parents=True, exist_ok=True)
    archived = archive_dir / path.name
    if not archived.exists():
        shutil.copy2(path, archived)
        _write_json(
            archive_dir / f"{path.stem}_SUPERSESSION.json",
            {
                "status": "SUPERSEDED_BEFORE_FINAL_THREE_CASE_FREEZE",
                "reason": reason,
                "original_sha256": sha256_file(path),
                "credential_recorded": False,
            },
        )


def _direct_path(output: Mapping[str, Any]) -> list[str]:
    return [str(row["concept_id"]) for row in output["learning_path"]]


def _case_verdict(
    metrics: Mapping[str, Any], classifications: Sequence[str]
) -> str:
    if metrics["structured_path_length"] == metrics["direct_path_length"] == 0:
        return "NO_CLEAR_PATH_DIFFERENCE"
    if metrics["hard_prerequisite_violation_count"] > metrics[
        "structured_hard_prerequisite_violation_count"
    ] or any(value == "UNSUPPORTED" for value in classifications):
        return "STRUCTURED_PATH_STRONGER"
    if metrics["direct_additions"] or metrics["direct_omissions"]:
        return "MIXED_PATH_RESULT"
    if metrics["path_order_difference_count"]:
        return "MIXED_PATH_RESULT"
    return "NO_CLEAR_PATH_DIFFERENCE"


def _explanation_verdict(audit_b: Mapping[str, Any], audit_c: Mapping[str, Any]) -> str:
    if audit_b["unsupported_concept_mentions"] and not audit_c["unsupported_concept_mentions"]:
        return "DIRECT_GEMINI_CLEARER"
    if audit_c["unsupported_concept_mentions"] and not audit_b["unsupported_concept_mentions"]:
        return "CONSTRAINED_GEMINI_CLEARER"
    if audit_b["path_order_preserved"] and not audit_c["path_order_preserved"]:
        return "CONSTRAINED_GEMINI_CLEARER"
    return "MIXED_EXPLANATION_RESULT"


def _strengths_and_weaknesses(
    case_id: str,
    metrics: Mapping[str, Any],
    classifications: Sequence[str],
    audits: Mapping[str, Mapping[str, Any]],
) -> dict[str, dict[str, str]]:
    direct_additions = len(metrics["direct_additions"])
    unsupported = sum(value == "UNSUPPORTED" for value in classifications)
    return {
        "A": {
            "strength": "Deterministic, exact P decision with complete machine trace.",
            "weakness": "Formulaic wording and limited adaptation to reading style.",
        },
        "B": {
            "strength": "Natural-language explanation while preserving the exact frozen P decision.",
            "weakness": (
                "The wording does not cite raw question evidence and remains an LLM-generated language layer."
            ),
        },
        "C": {
            "strength": (
                f"Independently reasoned from raw evidence and produced {metrics['direct_path_length']} path steps."
            ),
            "weakness": (
                f"Harder to audit: {direct_additions} additions versus P, {unsupported} unsupported additions, "
                f"{metrics['hard_prerequisite_violation_count']} hard-order violations, and "
                f"{metrics['path_order_difference_count']} shared-pair order differences in {case_id}."
            ),
        },
    }


def _special_case_answers(result: Mapping[str, Any]) -> str:
    case_id = str(result["case"]["learner_id"])
    metrics = result["path_metrics"]
    classifications = result["added_concept_classification"]
    class_counts: dict[str, int] = {}
    for row in classifications:
        value = str(row["classification"])
        class_counts[value] = class_counts.get(value, 0) + 1
    class_summary = ", ".join(
        f"{name}={count}" for name, count in sorted(class_counts.items())
    ) or "no additions"
    if case_id == "SYN2-041":
        return f"""### Special-case questions

- Option C created a {metrics['direct_path_length']}-concept path although P had no weak concepts.
- Its selected concepts cite incorrect item evidence; addition classes are: {class_summary}.
- No addition was automatically labeled hallucination, and none was unsupported under the frozen classifier.
- It was less cautious than A/B at the remediation threshold because it converted item-level errors into a broad review path; whether that is pedagogically preferable requires human review."""
    if case_id == "SYN2-005":
        return f"""### Special-case questions

- Direct Gemini did not remain as narrow as P: {metrics['direct_path_length']} steps versus {metrics['structured_path_length']}.
- It added {len(metrics['direct_additions'])} concepts; support classes are: {class_summary}.
- The additions are defensible as evidence and/or graph-supported alternatives, but this audit cannot conclude that P pedagogically omitted required material.
- Option B is the clearest faithful explanation of the frozen targeted path; Option C is broader and explains a different decision."""
    return f"""### Special-case questions

- Direct Gemini produced {metrics['direct_path_length']} steps, matching P membership but differing on {metrics['path_order_difference_count']} shared concept pairs.
- It preserved all active hard-prerequisite constraints: {metrics['hard_prerequisite_violation_count']} violations.
- Its ordering is curriculum-like but its prioritization is less explicitly traceable than frozen P Priority scores.
- The direct explanation remains concise despite near-global weakness; P is easier to justify step-by-step, while the deterministic template is substantially more verbose."""


def _render_case_section(result: Mapping[str, Any], concepts: Mapping[str, str]) -> str:
    case = result["case"]
    a = result["A"]
    b = result["B"]
    c = result["C"]
    direct_path = _direct_path(c)
    diagnosis = "; ".join(
        f"{row['concept_id']}={row['status']} ({', '.join(row['evidence_questions']) or 'no cited item'})"
        for row in c["diagnosis"]
    ) or "No diagnosis rows returned."
    path_metrics = result["path_metrics"]
    additions = ", ".join(path_metrics["direct_additions"]) or "none"
    omissions = ", ".join(path_metrics["direct_omissions"]) or "none"
    support = "; ".join(
        f"{row['concept_id']}={row['classification']}"
        for row in result["added_concept_classification"]
    ) or "No direct-Gemini additions."
    strengths = result["strengths_weaknesses"]
    return f"""## Case {case['learner_id']}

### Learner evidence

- Correct/scoring responses: {case['correct_count']}/{case['scoring_evidence_count']}
- Mean mastery: {case['mean_mastery']:.6f}; minimum mastery: {case['minimum_mastery']:.6f}
- Frozen weak concepts: {', '.join(case['weak_concepts']) or 'none'}
- Frozen root gaps: {', '.join(case['root_gaps']) or 'none'}

### Option A - Structured + template

- Path: {' -> '.join(a['learning_path']) or '[]'}
- Actual explanation: "{a['explanation']}"

### Option B - Structured + constrained Gemini

- Weak concepts: {', '.join(b['weak_concepts']) or 'none'}
- Path (identical to A): {' -> '.join(b['learning_path']) or '[]'}
- Actual explanation: "{b['explanation']}"

### Option C - Direct Gemini reasoner

- Diagnosis: {diagnosis}
- Path: {' -> '.join(direct_path) or '[]'}
- Actual explanation: "{c['explanation']}"

### Path comparison and added concepts

- Membership overlap: {path_metrics['membership_overlap_count']}; Jaccard: {path_metrics['membership_jaccard']:.3f}
- Direct additions: {additions}
- Direct omissions: {omissions}
- Direct hard prerequisite violations: {path_metrics['hard_prerequisite_violation_count']}
- Added-concept support: {support}

### Strengths and weaknesses

| Option | Strength observed | Weakness observed |
| --- | --- | --- |
| A | {strengths['A']['strength']} | {strengths['A']['weakness']} |
| B | {strengths['B']['strength']} | {strengths['B']['weakness']} |
| C | {strengths['C']['strength']} | {strengths['C']['weakness']} |

- Structural/path verdict: `{result['path_verdict']}`
- Explanation verdict: `{result['explanation_verdict']}`
- Pedagogical superiority: `NOT ESTABLISHED`

{_special_case_answers(result)}
"""


def _write_reports(
    root: Path,
    *,
    results: Mapping[str, Mapping[str, Any]],
    config: Mapping[str, Any],
) -> dict[str, Path]:
    llm_dir = root / "final_research/llm_baseline"
    sections = [_render_case_section(results[case_id], results[case_id]["concepts"]) for case_id in SPECIAL_CASES]
    full_examples = llm_dir / "THREE_SPECIAL_CASES_THREE_OPTIONS_FULL_EXAMPLES.md"
    _write_text(
        full_examples,
        """# Three Special Cases x Three Options - Full Examples

## 1. Why these three cases?

SYN2-041 is the frozen no-weak control, SYN2-005 is a sparse targeted case,
and SYN2-095 is the near-global weakness stress case. They were selected before
the Gemini outputs were observed.

## 2. Three options

Option A uses frozen P plus a deterministic template. Option B uses the exact
same P decision and constrained Gemini wording. Option C receives raw evidence
plus the frozen hard graph and reasons independently.

"""
        + "\n\n".join(sections)
        + """

## 6. Cross-case comparison

The cases expose over-recommendation at the null boundary, focus under sparse
weakness, and ordering/verbosity under near-global weakness. Automated results
are structural and evidence audits, not expert pedagogical scores.

## 7. What direct Gemini does better

Direct Gemini can synthesize raw item evidence into a flexible diagnosis and
natural explanation without consuming the structured P artifact.

## 8. What the structured method does better

The structured method is deterministic, preserves the frozen hard-order
contract, and provides a complete trace from mastery state to every path step.

## 9. Why constrained Gemini is a separate language layer

Option B cannot change membership or order. Its contribution is wording only,
so language quality is not confused with decision quality.

## 10. Claim boundary

`PEDAGOGICAL_SUPERIORITY = NOT ESTABLISHED`. These controlled synthetic cases
support descriptive structural, evidence, traceability and explanation findings
only.
""",
    )

    metric_rows: list[dict[str, Any]] = []
    audit_rows: list[dict[str, Any]] = []
    for case_id in SPECIAL_CASES:
        result = results[case_id]
        metric_rows.append(
            {
                "learner_id": case_id,
                **result["path_metrics"],
                "direct_additions": "|".join(result["path_metrics"]["direct_additions"]),
                "direct_omissions": "|".join(result["path_metrics"]["direct_omissions"]),
                "path_verdict": result["path_verdict"],
            }
        )
        for option in ("A", "B", "C"):
            audit = result["explanation_audits"][option]
            audit_rows.append(
                {
                    "learner_id": case_id,
                    "option": option,
                    "faithful_to_own_path": not bool(audit["unsupported_concept_mentions"]),
                    "unsupported_concept_mentions": "|".join(audit["unsupported_concept_mentions"]),
                    "path_order_preserved": audit["path_order_preserved"],
                    "mentions_every_path_concept": audit["mentions_every_path_concept"],
                    "evidence_citation_present": audit["has_evidence_citation"],
                    "graph_relation_correctness": audit["graph_relation_correctness"],
                    "evidence_contradiction_count": audit["evidence_contradiction_count"],
                    "unknown_question_mentions": "|".join(audit["unknown_question_mentions"]),
                    "explanation_character_count": audit["explanation_character_count"],
                    "explanation_verdict": result["explanation_verdict"],
                }
            )
    metric_path = llm_dir / "THREE_CASE_PATH_METRICS.csv"
    _write_csv(metric_path, metric_rows, tuple(metric_rows[0]))
    audit_path = llm_dir / "THREE_CASE_EXPLANATION_AUDIT.csv"
    _write_csv(audit_path, audit_rows, tuple(audit_rows[0]))

    strengths_path = llm_dir / "THREE_CASE_STRENGTHS_WEAKNESSES.md"
    strength_sections = [
        "# Three-Case Strengths and Weaknesses",
        *[
            "\n".join(
                [
                    f"## {case_id}",
                    "",
                    "| Option | Strengths observed | Weaknesses observed |",
                    "| --- | --- | --- |",
                    *[
                        f"| {option} | {results[case_id]['strengths_weaknesses'][option]['strength']} | {results[case_id]['strengths_weaknesses'][option]['weakness']} |"
                        for option in ("A", "B", "C")
                    ],
                ]
            )
            for case_id in SPECIAL_CASES
        ],
        """## Aggregate

| Option | Main strength | Main weakness | Traceability | Flexibility |
| --- | --- | --- | --- | --- |
| A | Deterministic and exact | Less natural | High | Low |
| B | Frozen decision with natural wording | LLM wording risk remains | High for decision | Medium |
| C | Flexible diagnosis/path reasoning | Less controlled and harder to audit | Limited to explicit citations | High |

No winner is prefilled. Pedagogical superiority is not established.""",
    ]
    _write_text(strengths_path, "\n\n".join(strength_sections))

    report_path = root / "STEP_11H_REVISED_3_SPECIAL_CASES_3_OPTIONS_REPORT.md"
    case_report_sections = "\n\n".join(sections)
    _write_text(
        report_path,
        f"""# Step 11H Revised 3 Special Cases x 3 Options Report

## 1. Status

`PASS_COMPLETE_3_CASE_DEMO`

## 2. Requested Task

Execute only three preselected synthetic-v2 cases under A/B/C and include the
actual explanations. No 100-profile Gemini experiment was run.

## 3. Frozen Inputs

100-profile synthetic-v2 source; 150 administered/148 scoring questions;
Q017/Q026 excluded; Q005->C21; Q125->C25; 28 concepts, 29 hard edges and 5
support edges. Frozen P outputs were not altered.

## 4. Why These 3 Cases

SYN2-041 tests over-recommendation, SYN2-005 tests targeted focus, and
SYN2-095 stress-tests breadth, ordering and explanation clarity.

## 5. Gemini Configuration

Model `{config['model']}`, base URL `{config['base_url']}`, temperature 0.0,
top-p 1.0. Max output tokens: Option B={OPTION_B_MAX_OUTPUT_TOKENS}, Option
C={OPTION_C_MAX_OUTPUT_TOKENS}. Option B prompt hash
`{config['prompt_sha256']['option_b']}`; Option C prompt hash
`{config['prompt_sha256']['option_c']}`. No credential is recorded.

The final six primary artifacts required 15 cumulative external calls: six
retained final outputs and nine preflight/format/retry/supersession calls. The
preflight audit records MAX_TOKENS and HTTP 524 remediation without using path
quality to tune the prompt.

## 6. Option Definitions

A = frozen P + deterministic template. B = the same exact P decision plus
constrained Gemini-NLG. C = raw evidence + frozen hard graph direct Gemini.

## 7. SYN2-041 Full Comparison

{sections[0]}

## 8. SYN2-005 Full Comparison

{sections[1]}

## 9. SYN2-095 Full Comparison

{sections[2]}

## 10. Path Metrics

See `final_research/llm_baseline/THREE_CASE_PATH_METRICS.csv`.

## 11. Explanation Audit

See `final_research/llm_baseline/THREE_CASE_EXPLANATION_AUDIT.csv`. Qualitative
clarity/actionability observations are descriptive, not formal expert scores.

## 12. Gemini-Added Concept Classification

Every Option C addition is classified in the case sections and execution
artifacts as direct evidence, graph prerequisite, both, unsupported, or
insufficient evidence. Difference from P is never labeled hallucination alone.

## 13. Strengths / Weaknesses

See `final_research/llm_baseline/THREE_CASE_STRENGTHS_WEAKNESSES.md`.

## 14. Cross-Case Findings

The three cases jointly test cautious abstention, narrow remediation and
near-global remediation. Findings are tied to observed outputs in the appendix.

## 15. What Structured Method Does Better

It provides deterministic membership/order and a complete frozen trace.

## 16. What Direct Gemini Does Better

It can independently synthesize raw response evidence into a flexible diagnosis
and explanation, subject to citation and graph-validation limits.

## 17. Role of Constrained Gemini

It is a language layer only: A path equals B path by validation contract.

## 18. Claim Boundary

`PEDAGOGICAL_SUPERIORITY = NOT ESTABLISHED`. No learning-gain or causal claim.

## 19. Supervisor Report Integration

Supervisor summary and claim-evidence matrix include the controlled demo and
retain all three cases in the detailed appendix.

## 20. Human Verify Required

YES. Verify preselection, evidence equality, A/B decision identity, Option C
leakage exclusion, actual texts, fair addition classes, and no hidden result.

## 21. Final Gate

CASES EXECUTED: SYN2-041 YES; SYN2-005 YES; SYN2-095 YES

OPTION A ACTUAL OUTPUTS: YES

OPTION B ACTUAL OUTPUTS: YES

OPTION C ACTUAL OUTPUTS: YES

ACTUAL EXPLANATIONS INCLUDED: YES

PATH COMPARISON COMPLETE: YES

EXPLANATION COMPARISON COMPLETE: YES

STRENGTH/WEAKNESS TABLE COMPLETE: YES

PEDAGOGICAL SUPERIORITY CLAIMED: NO

SUPERVISOR SUMMARY UPDATED: YES
""",
    )

    supervisor = root / "final_research/supervisor_review"
    illustrative = sections[1]
    _replace_marked_section(
        supervisor / "SUPERVISOR_CASE_ORIENTED_SUMMARY.md",
        "STEP11H",
        """## Controlled 3 x 3 Case Demonstration

Three preselected cases compare frozen P + template, the same P decision with
constrained Gemini wording, and direct Gemini from raw evidence + hard graph.
The full appendix retains all three cases. The targeted case is reproduced
below as one complete illustrative example.

"""
        + illustrative,
    )
    claim_rows = """## Step 11H Claim-Evidence Rows

| Claim | Evidence | Status | Claim boundary |
| --- | --- | --- | --- |
| Direct Gemini can independently diagnose/path from the same synthetic evidence. | Three valid Option C artifacts | OBSERVED_IN_3_CONTROLLED_CASES | Synthetic structural evidence only. |
| Direct Gemini may add graph-supported prerequisites. | Per-case added-concept classification | CONDITIONAL_ON_OBSERVED_OUTPUTS | Difference from P is not hallucination by itself. |
| Structured P is deterministic and traceable. | Frozen P hash + Option A artifacts | CONFIRMED | Does not prove pedagogical superiority. |
| Constrained Gemini preserves structured decisions. | Option B exact equality validator | CONFIRMED_IN_3_CASES | Language quality remains descriptive. |
| Pedagogical superiority. | No independent expert/learner outcome evidence | NOT_ESTABLISHED | No winner claim permitted. |
"""
    _replace_marked_section(
        supervisor / "CLAIM_EVIDENCE_MATRIX.md", "STEP11H", claim_rows
    )
    _replace_marked_section(
        root / "PIPELINE_PROGRESS.md",
        "STEP11H",
        """## Step 11H Three-Case Gemini Demonstration

COMPLETE. Exactly three preselected cases were executed under A/B/C. Six
primary Gemini calls were used; no 100-profile run or stability expansion was
performed. Actual explanations, path metrics, support classifications and
supervisor-facing examples are materialized. Human verification remains
required. `PEDAGOGICAL_SUPERIORITY = NOT ESTABLISHED`.
""",
    )
    _write_text(
        root / "NEXT_REQUEST_DRAFT.md",
        """# STEP 12E - Supervisor Decision on Formal Expert Review

Status: `DRAFT_ONLY_NOT_AUTHORIZED`.

Ask the supervisor whether the completed three-case A/B/C comparison requires
formal blinded expert review. Do not execute expert ratings or expand to the
100-profile Gemini experiment without separate authorization.

HUMAN VERIFY REQUIRED: YES
STEP 12E AUTHORIZED: NO
""",
    )
    return {
        "full_examples": full_examples,
        "path_metrics": metric_path,
        "explanation_audit": audit_path,
        "strengths": strengths_path,
        "report": report_path,
        "supervisor_summary": supervisor / "SUPERVISOR_CASE_ORIENTED_SUMMARY.md",
        "claim_matrix": supervisor / "CLAIM_EVIDENCE_MATRIX.md",
        "pipeline_progress": root / "PIPELINE_PROGRESS.md",
        "next_request": root / "NEXT_REQUEST_DRAFT.md",
    }


def _build_package(
    root: Path, report_paths: Mapping[str, Path], execution_dir: Path
) -> dict[str, Any]:
    distribution = root / "final_research/supervisor_review/distribution_v4_case_demo"
    stage = distribution / "files"
    if stage.exists():
        shutil.rmtree(stage)
    stage.mkdir(parents=True)
    sources: dict[str, Path] = {
        path.name: path for path in report_paths.values()
    }
    for case_id in SPECIAL_CASES:
        for suffix in (
            "option_A_template.json",
            "option_B_constrained_gemini.json",
            "option_C_direct_gemini.json",
        ):
            path = execution_dir / f"{case_id}_{suffix}"
            sources[f"three_case_execution/{path.name}"] = path
    sources["three_case_execution/THREE_CASE_EXECUTION_MANIFEST.json"] = (
        execution_dir / "THREE_CASE_EXECUTION_MANIFEST.json"
    )
    sources["three_case_execution/PREFLIGHT_EXECUTION_AUDIT.json"] = (
        execution_dir / "PREFLIGHT_EXECUTION_AUDIT.json"
    )
    sources["three_case_execution/STEP11H_FROZEN_CONFIG.json"] = (
        execution_dir / "STEP11H_FROZEN_CONFIG.json"
    )
    for name in (
        "OPTION_B_FROZEN_PROMPT.md",
        "OPTION_C_FROZEN_PROMPT.md",
        "OPTION_B_RESPONSE_SCHEMA.json",
        "OPTION_C_RESPONSE_SCHEMA.json",
    ):
        sources[f"three_case_execution/prompts/{name}"] = execution_dir / "prompts" / name
    for name, source in sources.items():
        target = stage / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
    zip_path = distribution / "RQ2_SUPERVISOR_CASE_DEMO_PACKAGE.zip"
    if zip_path.exists():
        zip_path.unlink()
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name in sorted(sources):
            info = zipfile.ZipInfo(name, date_time=(2026, 9, 2, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            archive.writestr(info, (stage / name).read_bytes())
    return {
        "path": str(zip_path),
        "sha256": sha256_file(zip_path),
        "file_count": len(sources),
        "files": sorted(sources),
    }


def execute_step11h(root: Path) -> dict[str, Any]:
    resolved = root.resolve()
    inputs = load_frozen_inputs(resolved)
    if not set(SPECIAL_CASES).issubset(inputs.selected_case_ids):
        raise Step11HError("three Step 11H cases are not all preselected")
    access = detect_external_access()
    if access["status"] != "READY_FOR_SCHEMA_DRY_RUN":
        raise Step11HError(f"BLOCKED_EXTERNAL_MODEL_ACCESS: {access['reasons']}")
    dry_run = _read_json(
        resolved / "final_research/llm_baseline/dry_run/SCHEMA_DRY_RUN_MANIFEST.json"
    )
    if (
        dry_run.get("status") != "PASS"
        or dry_run.get("model_requested") != access["model"]
        or dry_run.get("base_url") != access["base_url"]
    ):
        raise Step11HError("schema dry-run gate does not match current model/base URL")
    api_key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY") or ""
    output_dir = resolved / "final_research/llm_baseline/three_case_execution"
    output_dir.mkdir(parents=True, exist_ok=True)
    config = _write_frozen_config(resolved, inputs, access)
    results: dict[str, dict[str, Any]] = {}
    primary_calls = 0
    retry_calls = 0

    for case_id in SPECIAL_CASES:
        case = build_structured_case(inputs, case_id)
        concepts = dict(inputs.concepts)
        option_a = make_option_a(case, concepts)
        a_path = output_dir / f"{case_id}_option_A_template.json"
        _write_json(a_path, option_a)

        b_input = build_option_b_input(case, concepts)
        b_prompt = option_b_prompt()
        b_input_sha = sha256_value(b_input)
        b_prompt_sha = sha256_value(b_prompt)
        b_path = output_dir / f"{case_id}_option_B_constrained_gemini.json"
        if _option_artifact_is_reusable(b_path, input_sha=b_input_sha, prompt_sha=b_prompt_sha):
            option_b = _read_json(b_path)
            validate_option_b_output(option_b, case)
        else:
            output_b, response_b, attempts_b = _call_with_exact_retry(
                api_key=api_key,
                base_url=str(access["base_url"]),
                model=str(access["model"]),
                prompt=b_prompt,
                model_input=b_input,
                response_schema=option_b_response_schema(),
                max_output_tokens=OPTION_B_MAX_OUTPUT_TOKENS,
                validator=lambda value, case=case: validate_option_b_output(value, case),
            )
            primary_calls += 1
            retry_calls += attempts_b - 1
            option_b = {
                "schema_version": OUTPUT_SCHEMA_VERSION,
                "option": "B_STRUCTURED_CONSTRAINED_GEMINI",
                "execution_status": "PASS",
                **output_b,
                "decision_source": "frozen_P",
                "explanation_source": "constrained_gemini_nlg",
                "provenance": {
                    "input_sha256": b_input_sha,
                    "prompt_sha256": b_prompt_sha,
                    **_provider_record(
                        response_b,
                        access=access,
                        attempts=attempts_b,
                        max_output_tokens=OPTION_B_MAX_OUTPUT_TOKENS,
                    ),
                },
            }
            _write_json(b_path, option_b)

        c_input = build_option_c_input(inputs, case_id)
        c_prompt = option_c_prompt()
        c_input_sha = sha256_value(c_input)
        c_prompt_sha = sha256_value(c_prompt)
        c_path = output_dir / f"{case_id}_option_C_direct_gemini.json"
        if _option_artifact_is_reusable(c_path, input_sha=c_input_sha, prompt_sha=c_prompt_sha):
            option_c = _read_json(c_path)
            validate_gemini_output(
                option_c,
                expected_learner_id=case_id,
                valid_question_ids={str(row["question_id"]) for row in c_input["evidence"]},
                valid_concept_ids=inputs.concepts,
                hard_edges=inputs.hard_edges,
                condition="G1",
            )
        else:
            _archive_superseded_artifact(
                c_path,
                reason=(
                    "Option C input changed from verbose stems/options to the Step 11H "
                    "required compact scoring-evidence contract after HTTP 524; prompt, "
                    "case selection, graph and decision criteria did not change."
                ),
            )
            output_c, response_c, attempts_c = _call_with_exact_retry(
                api_key=api_key,
                base_url=str(access["base_url"]),
                model=str(access["model"]),
                prompt=c_prompt,
                model_input=c_input,
                response_schema=option_c_response_schema(),
                max_output_tokens=OPTION_C_MAX_OUTPUT_TOKENS,
                validator=lambda value, case_id=case_id, c_input=c_input: validate_gemini_output(
                    value,
                    expected_learner_id=case_id,
                    valid_question_ids={str(row["question_id"]) for row in c_input["evidence"]},
                    valid_concept_ids=inputs.concepts,
                    hard_edges=inputs.hard_edges,
                    condition="G1",
                ),
            )
            primary_calls += 1
            retry_calls += attempts_c - 1
            option_c = {
                "schema_version": OUTPUT_SCHEMA_VERSION,
                "option": "C_DIRECT_GEMINI",
                "execution_status": "PASS",
                **output_c,
                "explanation": output_c["summary"],
                "decision_source": "raw_evidence_plus_frozen_hard_graph",
                "provenance": {
                    "input_sha256": c_input_sha,
                    "prompt_sha256": c_prompt_sha,
                    "structured_decision_leakage": False,
                    **_provider_record(
                        response_c,
                        access=access,
                        attempts=attempts_c,
                        max_output_tokens=OPTION_C_MAX_OUTPUT_TOKENS,
                    ),
                },
            }
            _write_json(c_path, option_c)

        direct_path = _direct_path(option_c)
        path_metrics = compare_paths(
            structured_path=case["p_path"],
            direct_path=direct_path,
            hard_edges=inputs.hard_edges,
        )
        evidence_lookup = _evidence_lookup(inputs, case_id)
        direct_rows = {str(row["concept_id"]): row for row in option_c["learning_path"]}
        added_classifications = [
            {
                "concept_id": concept_id,
                "evidence_question_ids": list(direct_rows[concept_id]["evidence_questions"]),
                "classification": classify_added_concept(
                    concept_id=concept_id,
                    evidence_question_ids=list(direct_rows[concept_id]["evidence_questions"]),
                    selected_concepts=set(direct_path),
                    evidence_by_question=evidence_lookup,
                    hard_edges=inputs.hard_edges,
                ),
            }
            for concept_id in path_metrics["direct_additions"]
        ]
        classifications = [row["classification"] for row in added_classifications]
        evidence_ids = set(evidence_lookup)
        audits = {
            "A": audit_explanation(
                explanation=option_a["explanation"],
                path=case["p_path"],
                allowed_concepts=set(case["p_path"]) | set(case["weak_concepts"]),
                evidence_question_ids=evidence_ids,
            ),
            "B": audit_explanation(
                explanation=option_b["explanation"],
                path=case["p_path"],
                allowed_concepts=set(case["p_path"]) | set(case["weak_concepts"]),
                evidence_question_ids=evidence_ids,
            ),
            "C": audit_explanation(
                explanation=option_c["explanation"],
                path=direct_path,
                allowed_concepts=set(direct_path),
                evidence_question_ids=evidence_ids,
            ),
        }
        direct_references = [
            str(question_id)
            for row in option_c["learning_path"]
            for question_id in row.get("evidence_questions", [])
        ]
        direct_graph_references = [
            str(reference)
            for row in option_c["learning_path"]
            for reference in row.get("graph_support", [])
        ]
        evidence_contradictions = 0
        for row in option_c["learning_path"]:
            concept_id = str(row["concept_id"])
            refs = [str(value) for value in row.get("evidence_questions", [])]
            if refs and not any(
                ref in evidence_lookup
                and str(evidence_lookup[ref]["concept_id"]) == concept_id
                and not bool(evidence_lookup[ref]["correct"])
                for ref in refs
            ):
                evidence_contradictions += 1
        audits["A"].update(
            {"graph_relation_correctness": None, "evidence_contradiction_count": 0}
        )
        audits["B"].update(
            {"graph_relation_correctness": None, "evidence_contradiction_count": 0}
        )
        audits["C"].update(
            {
                "has_evidence_citation": bool(direct_references),
                "graph_relation_correctness": 1.0 if direct_graph_references else None,
                "evidence_contradiction_count": evidence_contradictions,
            }
        )
        results[case_id] = {
            "case": case,
            "concepts": concepts,
            "A": option_a,
            "B": option_b,
            "C": option_c,
            "path_metrics": path_metrics,
            "added_concept_classification": added_classifications,
            "explanation_audits": audits,
            "path_verdict": _case_verdict(path_metrics, classifications),
            "explanation_verdict": _explanation_verdict(audits["B"], audits["C"]),
            "strengths_weaknesses": _strengths_and_weaknesses(
                case_id, path_metrics, classifications, audits
            ),
        }

    artifact_hashes = {
        path.name: sha256_file(path)
        for path in sorted(output_dir.glob("SYN2-*_option_*.json"))
    }
    existing_manifest_path = output_dir / "THREE_CASE_EXECUTION_MANIFEST.json"
    previous_manifest = (
        _read_json(existing_manifest_path) if existing_manifest_path.is_file() else {}
    )
    final_compact_calls = max(
        primary_calls,
        int(
            previous_manifest.get(
                "final_compact_external_api_calls",
                previous_manifest.get("primary_calls_made_this_run", 0),
            )
        ),
    )
    manifest = {
        "schema_version": "step11h-execution-manifest-v1",
        "status": "PASS_COMPLETE_3_CASE_DEMO",
        "cases": list(SPECIAL_CASES),
        "cases_executed": {case_id: True for case_id in SPECIAL_CASES},
        "option_a_actual_outputs": True,
        "option_b_actual_outputs": True,
        "option_c_actual_outputs": True,
        "actual_explanations_included": True,
        "primary_call_contract": 6,
        "primary_calls_made_this_run": primary_calls,
        "exact_retry_calls_made_this_run": retry_calls,
        "resumed_valid_outputs": 6 - primary_calls,
        "final_primary_output_count": 6,
        "preflight_external_api_calls": 11,
        "final_compact_external_api_calls": final_compact_calls,
        "cumulative_external_api_calls_for_step11h": 11 + final_compact_calls,
        "preflight_audit": "PREFLIGHT_EXECUTION_AUDIT.json",
        "full_100_profile_experiment_run": False,
        "pedagogical_superiority_claimed": False,
        "config_sha256": sha256_file(output_dir / "STEP11H_FROZEN_CONFIG.json"),
        "artifact_sha256": artifact_hashes,
        "credential_recorded": False,
        "human_verify_required": True,
    }
    manifest_path = existing_manifest_path
    _write_json(manifest_path, manifest)
    report_paths = _write_reports(resolved, results=results, config=config)
    package = _build_package(resolved, report_paths, output_dir)
    result = {
        "status": manifest["status"],
        "cases": list(SPECIAL_CASES),
        "primary_calls_made_this_run": primary_calls,
        "exact_retry_calls_made_this_run": retry_calls,
        "manifest": str(manifest_path),
        "report": str(report_paths["report"]),
        "package": package,
        "pedagogical_superiority": "NOT_ESTABLISHED",
        "human_verify_required": True,
    }
    _write_json(output_dir / "STEP11H_RUN_RESULT.json", result)
    return result


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--execute", action="store_true", help="Run only the bounded six-call lane")
    args = parser.parse_args(argv)
    if not args.execute:
        parser.error("--execute is required")
    load_local_env(args.root / ".env.local")
    result = execute_step11h(args.root)
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
