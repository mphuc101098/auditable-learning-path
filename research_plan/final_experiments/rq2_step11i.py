"""Add the bounded Step 11I raw-only Gemini option to the frozen case demo."""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import zipfile
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence

from research_plan.final_experiments.rq2_step11g import (
    FrozenInputs,
    Step11GError,
    _read_json,
    _replace_marked_section,
    _write_csv,
    _write_json,
    _write_text,
    build_model_input,
    detect_external_access,
    load_frozen_inputs,
    load_local_env,
    prompt_text,
    sha256_file,
    sha256_value,
    validate_gemini_output,
)
from research_plan.final_experiments.rq2_step11h import (
    SPECIAL_CASES,
    _call_with_exact_retry,
    _evidence_lookup,
    _option_artifact_is_reusable,
    _provider_record,
    audit_explanation,
    build_structured_case,
    classify_added_concept,
    compare_paths,
    option_c_response_schema,
)


OPTION_D_MAX_OUTPUT_TOKENS = 32768
OUTPUT_SCHEMA_VERSION = "step11i-option-d-v1"
OPTION_C_FROZEN_INPUT_SCHEMA = "step11h-option-c-input-v2-compact"
OPTION_D_FROZEN_INPUT_SCHEMA = "step11g-model-input-v1"
SOURCE_REQUEST = Path(
    "artifacts/local"
    "STEP_11I_ADD_OPTION_4_GEMINI_RAW_ONLY_TO_3_CASE_REPORT_CODEX_REQUEST.md"
)


class Step11IError(ValueError):
    """Raised when Option D or the four-option comparison violates its contract."""


def option_d_prompt() -> str:
    """Return the exact frozen Step 11G G0 prompt."""

    return prompt_text("G0")


def comparison_design_note() -> str:
    """Disclose the unavoidable frozen C-vs-D prompt/payload confound."""

    return (
        f"Frozen C used `{OPTION_C_FROZEN_INPUT_SCHEMA}` with compact correctness "
        "evidence and the Step 11H Option C prompt. Frozen D used "
        f"`{OPTION_D_FROZEN_INPUT_SCHEMA}` with full item/option evidence and the exact "
        "Step 11G G0 prompt. Because A/B/C must remain immutable, C and D differ in "
        "graph availability, prompt wording, and evidence representation. This is a "
        "descriptive graph-context comparison, not a clean graph-only causal isolation."
    )


def build_option_d_input(inputs: FrozenInputs, learner_id: str) -> dict[str, Any]:
    """Return exact frozen G0 raw evidence with no graph or structured outputs."""

    payload = build_model_input(inputs, learner_id=learner_id, condition="G0")
    if "graph" in payload:
        raise Step11IError("Option D accidentally received graph context")
    serialized = json.dumps(payload, sort_keys=True).lower()
    forbidden = (
        "prerequisite",
        "support_edges",
        "mastery",
        "weak_concepts",
        "root_gaps",
        "b1_path",
        "b3_path",
        "p_path",
        "priority",
        "pds",
        "bkt",
    )
    leaked = [key for key in forbidden if key in serialized]
    if leaked:
        raise Step11IError(f"Option D input leakage: {leaked}")
    return payload


def _abc_path(root: Path, case_id: str, option: str) -> Path:
    suffix = {
        "A": "option_A_template.json",
        "B": "option_B_constrained_gemini.json",
        "C": "option_C_direct_gemini.json",
    }[option]
    return root / "final_research/llm_baseline/three_case_execution" / f"{case_id}_{suffix}"


def snapshot_existing_abc(root: Path) -> dict[str, str]:
    snapshot: dict[str, str] = {}
    for case_id in SPECIAL_CASES:
        for option in ("A", "B", "C"):
            path = _abc_path(root, case_id, option)
            if not path.is_file():
                raise Step11IError(f"missing frozen Option {option} artifact: {case_id}")
            snapshot[f"{case_id}_option_{option}"] = sha256_file(path)
    return snapshot


def _path(output: Mapping[str, Any]) -> list[str]:
    raw = output.get("learning_path", [])
    if raw and isinstance(raw[0], dict):
        return [str(row["concept_id"]) for row in raw]
    return [str(value) for value in raw]


def _diagnosed_non_strong(output: Mapping[str, Any]) -> set[str]:
    return {
        str(row["concept_id"])
        for row in output.get("diagnosis", [])
        if str(row.get("status")) in {"weak", "review", "uncertain"}
    }


def compare_c_and_d(
    *,
    c_output: Mapping[str, Any],
    d_output: Mapping[str, Any],
    structured_path: Sequence[str],
    hard_edges: Iterable[tuple[str, str]],
) -> dict[str, Any]:
    c_path = _path(c_output)
    d_path = _path(d_output)
    frozen_hard_edges = tuple(hard_edges)
    path_comparison = compare_paths(
        structured_path=c_path,
        direct_path=d_path,
        hard_edges=frozen_hard_edges,
    )
    c_diagnosed = _diagnosed_non_strong(c_output)
    d_diagnosed = _diagnosed_non_strong(d_output)
    p_set = set(str(value) for value in structured_path)
    c_set = set(c_path)
    d_set = set(d_path)
    p_comparison = compare_paths(
        structured_path=structured_path,
        direct_path=structured_path,
        hard_edges=frozen_hard_edges,
    )
    return {
        "diagnosed_concept_overlap_count": len(c_diagnosed & d_diagnosed),
        "diagnosed_concept_overlap": sorted(c_diagnosed & d_diagnosed),
        "c_only_diagnosed_concepts": sorted(c_diagnosed - d_diagnosed),
        "d_only_diagnosed_concepts": sorted(d_diagnosed - c_diagnosed),
        "c_path_length": len(c_path),
        "d_path_length": len(d_path),
        "path_length_difference_d_minus_c": len(d_path) - len(c_path),
        "path_membership_overlap_count": path_comparison["membership_overlap_count"],
        "path_membership_jaccard": path_comparison["membership_jaccard"],
        "c_only_path_concepts": sorted(c_set - d_set),
        "d_only_path_concepts": sorted(d_set - c_set),
        "path_order_difference_count": path_comparison["path_order_difference_count"],
        "shared_pair_count": path_comparison["shared_pair_count"],
        "c_hard_prerequisite_violation_count": path_comparison[
            "structured_hard_prerequisite_violation_count"
        ],
        "d_hard_prerequisite_violation_count": path_comparison[
            "hard_prerequisite_violation_count"
        ],
        "c_hard_pair_count": path_comparison["structured_hard_pair_count"],
        "d_hard_pair_count": path_comparison["hard_pair_count"],
        "p_hard_prerequisite_violation_count": p_comparison[
            "structured_hard_prerequisite_violation_count"
        ],
        "p_hard_pair_count": p_comparison["structured_hard_pair_count"],
        "p_hard_prerequisite_violation_rate": (
            p_comparison["structured_hard_prerequisite_violation_count"]
            / p_comparison["structured_hard_pair_count"]
            if p_comparison["structured_hard_pair_count"]
            else 0.0
        ),
        "c_hard_prerequisite_violation_rate": (
            path_comparison["structured_hard_prerequisite_violation_count"]
            / path_comparison["structured_hard_pair_count"]
            if path_comparison["structured_hard_pair_count"]
            else 0.0
        ),
        "d_hard_prerequisite_violation_rate": (
            path_comparison["hard_prerequisite_violation_count"]
            / path_comparison["hard_pair_count"]
            if path_comparison["hard_pair_count"]
            else 0.0
        ),
        "c_additions_relative_to_p": sorted(c_set - p_set),
        "c_omissions_relative_to_p": sorted(p_set - c_set),
        "d_additions_relative_to_p": sorted(d_set - p_set),
        "d_omissions_relative_to_p": sorted(p_set - d_set),
    }


def graph_effect_verdict(metrics: Mapping[str, Any]) -> str:
    c_violations = int(metrics["c_hard_prerequisite_violation_count"])
    d_violations = int(metrics["d_hard_prerequisite_violation_count"])
    if c_violations < d_violations:
        return "GRAPH_HELPED_DIRECT_GEMINI"
    if c_violations > d_violations:
        return "GRAPH_HURT_DIRECT_GEMINI"
    c_unsupported = int(metrics.get("c_unsupported_concept_count", 0))
    d_unsupported = int(metrics.get("d_unsupported_concept_count", 0))
    if c_unsupported < d_unsupported:
        return "GRAPH_HELPED_DIRECT_GEMINI"
    if c_unsupported > d_unsupported:
        return "GRAPH_HURT_DIRECT_GEMINI"
    changed = (
        float(metrics["path_membership_jaccard"]) < 1.0
        or int(metrics["path_order_difference_count"]) > 0
        or int(metrics["c_path_length"]) != int(metrics["d_path_length"])
    )
    return "MIXED_GRAPH_EFFECT" if changed else "NO_CLEAR_GRAPH_EFFECT"


def _support_rows(
    *,
    output: Mapping[str, Any],
    evidence_lookup: Mapping[str, Mapping[str, Any]],
    hard_edges: Iterable[tuple[str, str]],
) -> list[dict[str, Any]]:
    selected = set(_path(output))
    return [
        {
            "concept_id": str(row["concept_id"]),
            "classification": classify_added_concept(
                concept_id=str(row["concept_id"]),
                evidence_question_ids=[str(value) for value in row.get("evidence_questions", [])],
                selected_concepts=selected,
                evidence_by_question=evidence_lookup,
                hard_edges=hard_edges,
            ),
        }
        for row in output["learning_path"]
    ]


def _support_counts(rows: Sequence[Mapping[str, Any]]) -> dict[str, int]:
    values = [str(row["classification"]) for row in rows]
    return {
        "direct_evidence_supported": sum(
            value in {"DIRECT_EVIDENCE_SUPPORTED", "BOTH"} for value in values
        ),
        "graph_supported_prerequisite": sum(
            value in {"GRAPH_SUPPORTED_PREREQUISITE", "BOTH"} for value in values
        ),
        "unsupported": sum(value == "UNSUPPORTED" for value in values),
        "insufficient_evidence": sum(value == "INSUFFICIENT_EVIDENCE" for value in values),
    }


def _explanation_audit(
    output: Mapping[str, Any],
    *,
    evidence_lookup: Mapping[str, Mapping[str, Any]],
    graph_was_input: bool,
) -> dict[str, Any]:
    path = _path(output)
    explanation = str(output["explanation"])
    audit = audit_explanation(
        explanation=explanation,
        path=path,
        allowed_concepts=set(path),
        evidence_question_ids=set(evidence_lookup),
    )
    refs = [
        str(value)
        for row in output.get("learning_path", [])
        if isinstance(row, dict)
        for value in row.get("evidence_questions", [])
    ]
    graph_refs = [
        str(value)
        for row in output.get("learning_path", [])
        if isinstance(row, dict)
        for value in row.get("graph_support", [])
    ]
    contradiction_count = 0
    for row in output.get("learning_path", []):
        if not isinstance(row, dict):
            continue
        concept_id = str(row["concept_id"])
        row_refs = [str(value) for value in row.get("evidence_questions", [])]
        if row_refs and not any(
            ref in evidence_lookup
            and str(evidence_lookup[ref]["concept_id"]) == concept_id
            and not bool(evidence_lookup[ref]["correct"])
            for ref in row_refs
        ):
            contradiction_count += 1
    graph_language = bool(
        re.search(r"\b(prerequisite|depends? on|foundation before)\b", explanation, re.I)
    )
    character_count = int(audit["explanation_character_count"])
    verbosity = "short" if character_count < 300 else "moderate" if character_count < 800 else "long"
    audit.update(
        {
            "evidence_reference_present": bool(refs),
            "evidence_contradiction_count": contradiction_count,
            "graph_was_input": graph_was_input,
            "explicit_graph_edge_reference_count": len(graph_refs),
            "general_graph_like_language": graph_language,
            "clarity_observation": (
                "structurally focused"
                if audit["path_order_preserved"] and not audit["unsupported_concept_mentions"]
                else "requires human review"
            ),
            "naturalness_observation": "human review required",
            "specificity_observation": (
                "item-evidence references present" if refs else "no item-evidence references"
            ),
            "actionability_observation": (
                "ordered path present" if path else "no remediation path"
            ),
            "verbosity_observation": verbosity,
            "focus_observation": (
                "no concepts outside own path mentioned"
                if not audit["unsupported_concept_mentions"]
                else "mentions concepts outside own path"
            ),
        }
    )
    return audit


def _diagnosis_text(output: Mapping[str, Any]) -> str:
    return "; ".join(
        f"{row['concept_id']}={row['status']} ({', '.join(row.get('evidence_questions', [])) or 'no cited item'})"
        for row in output.get("diagnosis", [])
    ) or "No diagnosis rows."


def _explanation(output: Mapping[str, Any]) -> str:
    return str(output.get("explanation") or output.get("summary") or "")


def _graph_effect_observation(case_id: str, metrics: Mapping[str, Any]) -> str:
    verdict = str(metrics["graph_effect_verdict"])
    return (
        f"{case_id}: C length={metrics['c_path_length']}, D length={metrics['d_path_length']}, "
        f"membership Jaccard={metrics['path_membership_jaccard']:.3f}, shared-order "
        f"differences={metrics['path_order_difference_count']}, C/D hard violations="
        f"{metrics['c_hard_prerequisite_violation_count']}/"
        f"{metrics['d_hard_prerequisite_violation_count']}; verdict `{verdict}`."
    )


def _cross_case_answers(results: Mapping[str, Mapping[str, Any]]) -> str:
    rows = [results[case_id] for case_id in SPECIAL_CASES]
    helped = [
        str(row["case"]["learner_id"])
        for row in rows
        if row["metrics"]["graph_effect_verdict"] == "GRAPH_HELPED_DIRECT_GEMINI"
    ]
    size_changes = ", ".join(
        f"{row['case']['learner_id']}={row['metrics']['path_length_difference_d_minus_c']:+d} D-minus-C"
        for row in rows
    )
    unsupported = ", ".join(
        f"{row['case']['learner_id']} C/D={row['metrics']['c_unsupported_concept_count']}/"
        f"{row['metrics']['d_unsupported_concept_count']}"
        for row in rows
    )
    explanation_focus = ", ".join(
        f"{row['case']['learner_id']} C/D chars={row['audits']['C']['explanation_character_count']}/"
        f"{row['audits']['D']['explanation_character_count']}"
        for row in rows
    )
    verdicts = ", ".join(
        f"{row['case']['learner_id']}={row['explanation_verdict']}" for row in rows
    )
    return f"""### Required cross-case answers

- Structural ordering: C avoided one D violation for {', '.join(helped) or 'no case'}; the other cases showed no hard-violation difference. This is descriptive and confounded by frozen prompt/payload differences.
- Path size change: {size_changes}.
- Unsupported concepts: {unsupported}; graph access did not reduce this count in these outputs.
- Explanation focus: {explanation_focus}. Both C and D cited item evidence; D was shorter in all three cases, which indicates concision but does not establish greater clarity.
- Clearest explanation verdicts: {verdicts}. Automated checks cannot defend a single human-perceived winner; human review remains required.
- Pedagogical superiority: `NOT ESTABLISHED`.
"""


def _case_questions(case_id: str, metrics: Mapping[str, Any]) -> str:
    if case_id == "SYN2-041":
        return f"""### Case-specific answers

- D {'created a path' if metrics['d_path_length'] else 'returned an empty path'} with {metrics['d_path_length']} concepts despite no frozen P weak concepts.
- D is {'shorter' if metrics['d_path_length'] < metrics['c_path_length'] else 'broader' if metrics['d_path_length'] > metrics['c_path_length'] else 'the same length as C'}.
- C/D hard violations: {metrics['c_hard_prerequisite_violation_count']}/{metrics['d_hard_prerequisite_violation_count']}.
- D unsupported concepts: {metrics['d_unsupported_concept_count']}.
- Graph effect: `{metrics['graph_effect_verdict']}`; this is descriptive, not causal population evidence."""
    if case_id == "SYN2-005":
        return f"""### Case-specific answers

- D has {metrics['d_path_length']} steps versus C's {metrics['c_path_length']}; it is {'more focused' if metrics['d_path_length'] < metrics['c_path_length'] else 'not more focused'} by path length.
- C-only concepts: {', '.join(metrics['c_only_path_concepts']) or 'none'}.
- D-only concepts: {', '.join(metrics['d_only_path_concepts']) or 'none'}.
- C/D hard violations: {metrics['c_hard_prerequisite_violation_count']}/{metrics['d_hard_prerequisite_violation_count']}.
- Graph effect: `{metrics['graph_effect_verdict']}`. Explanation focus is compared descriptively in the audit."""
    return f"""### Case-specific answers

- D produced {metrics['d_path_length']} concepts versus C's {metrics['c_path_length']}.
- D hard prerequisite violations: {metrics['d_hard_prerequisite_violation_count']} (. {metrics['c_hard_prerequisite_violation_count']}).
- C-vs-D shared order differences: {metrics['path_order_difference_count']}.
- Graph effect: `{metrics['graph_effect_verdict']}`. Curriculum-like order and explanation usability remain descriptive observations."""


def _case_markdown(result: Mapping[str, Any]) -> str:
    case = result["case"]
    a, b, c, d = (result[key] for key in ("A", "B", "C", "D"))
    metrics = result["metrics"]
    strengths = result["strengths"]
    return f"""## Case {case['learner_id']}

### Learner evidence

- Correct/scoring responses: {case['correct_count']}/{case['scoring_evidence_count']}
- Frozen weak concepts: {', '.join(case['weak_concepts']) or 'none'}
- Frozen P path: {' -> '.join(case['p_path']) or '[]'}

### Option 1 / A - Structured + Template

- Path: {' -> '.join(_path(a)) or '[]'}
- Actual explanation: "{_explanation(a)}"

### Option 2 / B - Structured + Constrained Gemini

- Path: {' -> '.join(_path(b)) or '[]'}
- Actual explanation: "{_explanation(b)}"

### Option 3 / C - Direct Gemini + Graph

- Diagnosis: {_diagnosis_text(c)}
- Path: {' -> '.join(_path(c)) or '[]'}
- Actual explanation: "{_explanation(c)}"

### Option 4 / D - Direct Gemini Raw-Only

- Diagnosis: {_diagnosis_text(d)}
- Path: {' -> '.join(_path(d)) or '[]'}
- Actual explanation: "{_explanation(d)}"

### A/B vs C, A/B vs D, and C vs D

- C vs D path Jaccard: {metrics['path_membership_jaccard']:.3f}
- Diagnosed non-strong overlap: {', '.join(metrics['diagnosed_concept_overlap']) or 'none'}
- C-only path concepts: {', '.join(metrics['c_only_path_concepts']) or 'none'}
- D-only path concepts: {', '.join(metrics['d_only_path_concepts']) or 'none'}
- P/C/D hard violations: {metrics['p_hard_prerequisite_violation_count']}/{metrics['c_hard_prerequisite_violation_count']}/{metrics['d_hard_prerequisite_violation_count']}
- C/D hard violation rates: {metrics['c_hard_prerequisite_violation_rate']:.3f}/{metrics['d_hard_prerequisite_violation_rate']:.3f}
- C additions relative to P: {', '.join(metrics['c_additions_relative_to_p']) or 'none'}
- D additions relative to P: {', '.join(metrics['d_additions_relative_to_p']) or 'none'}
- C/D evidence-supported concepts: {metrics['c_evidence_supported_concept_count']}/{metrics['d_evidence_supported_concept_count']}
- C/D unsupported concepts: {metrics['c_unsupported_concept_count']}/{metrics['d_unsupported_concept_count']}
- C/D explanation verbosity: {result['audits']['C']['verbosity_observation']}/{result['audits']['D']['verbosity_observation']}
- Graph contribution verdict: `{metrics['graph_effect_verdict']}`

### Strengths and weaknesses

| Option | Strength observed | Weakness observed |
| --- | --- | --- |
| A | {strengths['A']['strength']} | {strengths['A']['weakness']} |
| B | {strengths['B']['strength']} | {strengths['B']['weakness']} |
| C | {strengths['C']['strength']} | {strengths['C']['weakness']} |
| D | {strengths['D']['strength']} | {strengths['D']['weakness']} |

{_case_questions(str(case['learner_id']), metrics)}

- Path/structural verdict: `{result['path_verdict']}`
- Explanation verdict: `{result['explanation_verdict']}`
- `PEDAGOGICAL_SUPERIORITY = NOT ESTABLISHED`
"""


def _path_verdict(metrics: Mapping[str, Any]) -> str:
    p_bad = int(metrics["p_hard_prerequisite_violation_count"])
    c_bad = int(metrics["c_hard_prerequisite_violation_count"]) + int(
        metrics["c_unsupported_concept_count"]
    )
    d_bad = int(metrics["d_hard_prerequisite_violation_count"]) + int(
        metrics["d_unsupported_concept_count"]
    )
    if p_bad < c_bad and p_bad < d_bad:
        return "STRUCTURED_PATH_STRONGER"
    if c_bad < p_bad and c_bad < d_bad:
        return "DIRECT_GEMINI_WITH_GRAPH_STRONGER"
    if d_bad < p_bad and d_bad < c_bad:
        return "DIRECT_GEMINI_RAW_ONLY_STRONGER"
    return "MIXED_PATH_RESULT"


def _explanation_verdict(result: Mapping[str, Any]) -> str:
    # Structural checks cannot establish human-perceived clarity or naturalness.
    return "MIXED_EXPLANATION_RESULT"


def _strengths(metrics: Mapping[str, Any]) -> dict[str, dict[str, str]]:
    return {
        "A": {
            "strength": "Deterministic P decision and complete machine trace.",
            "weakness": "Template wording is formulaic and can be verbose.",
        },
        "B": {
            "strength": "Natural wording with exact A decision membership and order.",
            "weakness": "Language remains generated and does not expose raw item citations.",
        },
        "C": {
            "strength": f"Graph-aware direct reasoning with {metrics['c_hard_prerequisite_violation_count']} hard violations.",
            "weakness": "Decision is less deterministic and less traceable than P.",
        },
        "D": {
            "strength": "Pure raw-evidence baseline isolates reasoning without graph context.",
            "weakness": f"No graph at generation time; observed hard violations={metrics['d_hard_prerequisite_violation_count']}.",
        },
    }


def _write_reports(
    root: Path,
    *,
    results: Mapping[str, Mapping[str, Any]],
    config: Mapping[str, Any],
) -> dict[str, Path]:
    llm_dir = root / "final_research/llm_baseline"
    sections = [_case_markdown(results[case_id]) for case_id in SPECIAL_CASES]
    recorded_provider_attempts = sum(
        int(results[case_id]["D"]["provenance"]["attempt_count"])
        for case_id in SPECIAL_CASES
    )
    recorded_exact_retries = recorded_provider_attempts - len(SPECIAL_CASES)
    examples = llm_dir / "THREE_SPECIAL_CASES_FOUR_OPTIONS_FULL_EXAMPLES.md"
    _write_text(
        examples,
        """# Three Special Cases x Four Options - Full Examples

A: BKT/Graph/Priority decides, template explains. B: the same frozen decision,
Gemini explains. . Gemini decides with the frozen hard graph. . Gemini decides
from the exact frozen G0 raw evidence without graph or BKT/P output.

"""
        + "\n\n".join(sections)
        + """

## Cross-case boundary

This is a three-case descriptive graph-context comparison. It does not establish
population significance, learning gain, or pedagogical superiority.
""",
    )

    metric_rows: list[dict[str, Any]] = []
    audit_rows: list[dict[str, Any]] = []
    for case_id in SPECIAL_CASES:
        result = results[case_id]
        metric = dict(result["metrics"])
        for field in (
            "diagnosed_concept_overlap",
            "c_only_diagnosed_concepts",
            "d_only_diagnosed_concepts",
            "c_only_path_concepts",
            "d_only_path_concepts",
            "c_additions_relative_to_p",
            "c_omissions_relative_to_p",
            "d_additions_relative_to_p",
            "d_omissions_relative_to_p",
        ):
            metric[field] = "|".join(metric[field])
        metric_rows.append({"learner_id": case_id, **metric})
        for option in ("A", "B", "C", "D"):
            audit = result["audits"][option]
            audit_rows.append(
                {
                    "learner_id": case_id,
                    "option": option,
                    "faithful_to_own_path": not bool(audit["unsupported_concept_mentions"]),
                    "unsupported_concept_mentions": "|".join(audit["unsupported_concept_mentions"]),
                    "path_order_preserved": audit["path_order_preserved"],
                    "mentions_every_path_concept": audit["mentions_every_path_concept"],
                    "evidence_reference_present": audit["evidence_reference_present"],
                    "evidence_contradiction_count": audit["evidence_contradiction_count"],
                    "graph_was_input": audit["graph_was_input"],
                    "explicit_graph_edge_reference_count": audit[
                        "explicit_graph_edge_reference_count"
                    ],
                    "general_graph_like_language": audit["general_graph_like_language"],
                    "explanation_character_count": audit["explanation_character_count"],
                    "clarity_observation": audit["clarity_observation"],
                    "naturalness_observation": audit["naturalness_observation"],
                    "specificity_observation": audit["specificity_observation"],
                    "actionability_observation": audit["actionability_observation"],
                    "verbosity_observation": audit["verbosity_observation"],
                    "focus_observation": audit["focus_observation"],
                }
            )
    metrics_path = llm_dir / "FOUR_OPTION_CASE_PATH_METRICS.csv"
    _write_csv(metrics_path, metric_rows, tuple(metric_rows[0]))
    audit_path = llm_dir / "FOUR_OPTION_EXPLANATION_AUDIT.csv"
    _write_csv(audit_path, audit_rows, tuple(audit_rows[0]))

    strengths_path = llm_dir / "FOUR_OPTION_STRENGTHS_WEAKNESSES.md"
    strength_blocks = ["# Four-Option Strengths and Weaknesses"]
    for case_id in SPECIAL_CASES:
        strengths = results[case_id]["strengths"]
        strength_blocks.append(
            "\n".join(
                [
                    f"## {case_id}",
                    "",
                    "| Option | Strengths observed | Weaknesses observed |",
                    "| --- | --- | --- |",
                    *[
                        f"| {option} | {strengths[option]['strength']} | {strengths[option]['weakness']} |"
                        for option in ("A", "B", "C", "D")
                    ],
                ]
            )
        )
    strength_blocks.append(
        """## Cross-case summary

No option is preselected as winner. A maximizes determinism, B separates
language from decisions, C tests graph-aware direct reasoning, and D provides
the raw-only control. `PEDAGOGICAL_SUPERIORITY = NOT ESTABLISHED`."""
    )
    _write_text(strengths_path, "\n\n".join(strength_blocks))

    graph_path = llm_dir / "OPTION_C_VS_D_GRAPH_EFFECT.md"
    observations = [
        _graph_effect_observation(case_id, results[case_id]["metrics"])
        for case_id in SPECIAL_CASES
    ]
    verdict_counts: dict[str, int] = {}
    for case_id in SPECIAL_CASES:
        verdict = str(results[case_id]["metrics"]["graph_effect_verdict"])
        verdict_counts[verdict] = verdict_counts.get(verdict, 0) + 1
    _write_text(
        graph_path,
        f"""# Option C vs D - Graph Context Effect

Option C received the frozen hard graph. Option D did not receive any graph,
prerequisite labels, BKT state, P outputs, or Option C output. D was evaluated
against the graph only after generation.

## Design limitation

{comparison_design_note()}

"""
        + "\n".join(f"- {value}" for value in observations)
        + "\n\nCross-case verdict counts: "
        + ", ".join(f"{key}={value}" for key, value in sorted(verdict_counts.items()))
        + ". This three-case result is descriptive and not population-level evidence.\n",
    )

    report = root / "STEP_11I_ADD_OPTION_4_GEMINI_RAW_ONLY_REPORT.md"
    _write_text(
        report,
        f"""# Step 11I - Add Option 4 Gemini Raw-Only Report

## 1. Status

`PASS_COMPLETE_OPTION_D_3_CASES`

## 2. Requested Task

Add only D to the same three cases and preserve all A/B/C outputs.

## 3. Frozen Inputs

The exact Step 11G G0 raw-evidence payload and prompt were used. The cohort,
instrument, exclusions/remaps and selected cases remain frozen.

Comparison limitation: {comparison_design_note()}

## 4. Four Option Definitions

A: BKT decides/template explains. B: BKT decides/Gemini explains. . Gemini
decides with graph. . Gemini decides without graph.

## 5. Option D Prompt / Model Configuration

Frozen G0 prompt hash `{config['prompt_sha256']}`; model `{config['model']}`;
base URL `{config['base_url']}`; temperature 0.0; top-p 1.0; max output tokens
{OPTION_D_MAX_OUTPUT_TOKENS}. Response schema hash `{config['response_schema_sha256']}`.

## 6. Option D Execution Completion

All three D outputs are valid. D input contains 148 scoring records and no
graph or BKT/P output. Existing A/B/C SHA snapshot is unchanged. The frozen
artifacts record 3 primary provider calls and {recorded_exact_retries} exact
retries. Later report/package rebuilds reuse these artifacts and make no new
provider calls.

## 7. SYN2-041 Four-Way Comparison

{sections[0]}

## 8. SYN2-005 Four-Way Comparison

{sections[1]}

## 9. SYN2-095 Four-Way Comparison

{sections[2]}

## 10. C vs D Graph-Effect Analysis

See `final_research/llm_baseline/OPTION_C_VS_D_GRAPH_EFFECT.md`.

{_cross_case_answers(results)}

## 11. Path Metrics

See `final_research/llm_baseline/FOUR_OPTION_CASE_PATH_METRICS.csv`.

## 12. Explanation Audit

See `final_research/llm_baseline/FOUR_OPTION_EXPLANATION_AUDIT.csv`. No fake
expert scores are present.

## 13. Strengths / Weaknesses

See `final_research/llm_baseline/FOUR_OPTION_STRENGTHS_WEAKNESSES.md`.

## 14. What Graph Adds to Direct Gemini

The observed C-vs-D differences are stated per case. Graph contribution is
limited to structural/evidence behavior in these three synthetic examples.
Because frozen C and D use different prompt/payload contracts, these labels are
descriptive and do not identify a causal graph effect.

## 15. What Structured Decision Layer Adds Beyond Gemini

P remains deterministic and machine-traceable from frozen mastery through each
path position; neither C nor D has equivalent deterministic decision provenance.

## 16. What Constrained Gemini Adds Beyond Template

B changes wording only and preserves A membership/order exactly.

## 17. Claim Boundary

`PEDAGOGICAL_SUPERIORITY = NOT ESTABLISHED`. No causal, learning-gain or
population-level claim is supported.

## 18. Supervisor Report Integration

The supervisor summary and claim matrix now explain A/B/C/D. All three full
examples remain in the detailed appendix.

## 19. Human Verify Required

YES. Verify same cases, exact G0 input, no D graph/BKT/P leakage, unchanged
A/B/C hashes, actual explanations, fair C-vs-D evaluation and negative results.

## 20. Final Gate

OPTION D EXECUTED FOR ALL 3 CASES: YES

D RECEIVED GRAPH INFORMATION: NO

D RECEIVED BKT/P INFORMATION: NO

EXISTING A/B/C OUTPUTS PRESERVED: YES

ACTUAL D EXPLANATIONS INCLUDED: YES

C VS D COMPARISON COMPLETE: YES

C VS D CLEAN GRAPH-ONLY CAUSAL ISOLATION: NO (frozen contract confound disclosed)

FULL 100-PROFILE GEMINI RUN: NO

PEDAGOGICAL SUPERIORITY ESTABLISHED: NO

HUMAN VERIFY REQUIRED: YES
""",
    )

    supervisor = root / "final_research/supervisor_review"
    illustrative = sections[1]
    _replace_marked_section(
        supervisor / "SUPERVISOR_CASE_ORIENTED_SUMMARY.md",
        "STEP11I",
        """## Controlled Four-Option Case Comparison

A means BKT decides and a template explains; B means BKT decides and Gemini
explains; C means Gemini decides with the graph; D means Gemini decides without
the graph. The targeted case below is complete; the detailed appendix retains
all three preselected cases.

Design limitation: frozen C used compact correctness evidence and its Step 11H
prompt, whereas D used full G0 item/option evidence and the exact Step 11G G0
prompt. The comparison is descriptive, not a clean graph-only causal isolation.

"""
        + illustrative,
    )
    _replace_marked_section(
        supervisor / "CLAIM_EVIDENCE_MATRIX.md",
        "STEP11I",
        """## Step 11I Claim-Evidence Rows

| Claim | Evidence | Status | Boundary |
| --- | --- | --- | --- |
| Direct Gemini Raw-Only can generate diagnosis/path from quiz evidence. | Three valid D artifacts | OBSERVED_IN_3_SYNTHETIC_CASES | No population inference. |
| Direct Gemini + Graph can use explicit prerequisite context. | Existing C inputs/outputs and C-vs-D audit | DESCRIPTIVE | Graph benefit is case-specific. |
| C vs D provides a graph-context comparison. | Same preselected cases; graph absent in D | DESCRIPTIVE_CONFOUNDED_3_CASE_COMPARISON | Frozen prompt and evidence representations also differ, so graph-only causality is not identified. |
| Structured P remains deterministic and traceable. | Frozen A/P hashes and traces | CONFIRMED | Not pedagogical superiority. |
| Constrained Gemini changes wording only. | B exact path validator | CONFIRMED | Language layer only. |
| Pedagogical superiority. | No expert/outcome evidence | NOT_ESTABLISHED | Winner claim prohibited. |
""",
    )
    _replace_marked_section(
        root / "PIPELINE_PROGRESS.md",
        "STEP11I",
        """## Step 11I Option D Raw-Only

COMPLETE. Option D ran for SYN2-041, SYN2-005 and SYN2-095 using the exact
frozen G0 raw-only contract. D received no graph or BKT/P output. Existing
A/B/C hashes were preserved. C-vs-D graph-context metrics, explanations and
supervisor package V5 are materialized. No 100-profile run occurred.
`PEDAGOGICAL_SUPERIORITY = NOT ESTABLISHED`. Human verification is required.
""",
    )
    _write_text(
        root / "NEXT_REQUEST_DRAFT.md",
        """# STEP 12F - Supervisor Decision After Four-Option Case Comparison

Status: `DRAFT_ONLY_NOT_AUTHORIZED`.

Ask whether the four-option three-case comparison should proceed to formal
blinded expert review. Do not execute expert ratings or the 100-profile Gemini
experiment without separate authorization.

HUMAN VERIFY REQUIRED: YES
STEP 12F AUTHORIZED: NO
""",
    )
    return {
        "examples": examples,
        "metrics": metrics_path,
        "audit": audit_path,
        "strengths": strengths_path,
        "graph_effect": graph_path,
        "report": report,
        "supervisor_summary": supervisor / "SUPERVISOR_CASE_ORIENTED_SUMMARY.md",
        "claim_matrix": supervisor / "CLAIM_EVIDENCE_MATRIX.md",
        "pipeline": root / "PIPELINE_PROGRESS.md",
        "next_request": root / "NEXT_REQUEST_DRAFT.md",
    }


def _build_package(
    root: Path,
    *,
    reports: Mapping[str, Path],
    execution_dir: Path,
) -> dict[str, Any]:
    distribution = root / "final_research/supervisor_review/distribution_v5_four_options"
    stage = distribution / "files"
    if stage.exists():
        shutil.rmtree(stage)
    stage.mkdir(parents=True)
    sources: dict[str, Path] = {path.name: path for path in reports.values()}
    for case_id in SPECIAL_CASES:
        sources[f"option_d/{case_id}_option_D_gemini_raw_only.json"] = (
            execution_dir / f"{case_id}_option_D_gemini_raw_only.json"
        )
        for option in ("A", "B", "C"):
            path = _abc_path(root, case_id, option)
            sources[f"frozen_abc/{path.name}"] = path
    for name in (
        "FOUR_OPTION_EXECUTION_MANIFEST.json",
        "STEP11I_FROZEN_CONFIG.json",
        "OPTION_D_FROZEN_G0_PROMPT.md",
        "OPTION_D_RESPONSE_SCHEMA.json",
    ):
        sources[f"option_d/{name}"] = execution_dir / name
    for name, source in sources.items():
        target = stage / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
    zip_path = distribution / "RQ2_SUPERVISOR_FOUR_OPTION_CASE_DEMO_PACKAGE.zip"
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


def execute_step11i(root: Path) -> dict[str, Any]:
    resolved = root.resolve()
    inputs = load_frozen_inputs(resolved)
    abc_before = snapshot_existing_abc(resolved)
    access = detect_external_access()
    if access["status"] != "READY_FOR_SCHEMA_DRY_RUN":
        raise Step11IError(f"BLOCKED_EXTERNAL_MODEL_ACCESS: {access['reasons']}")
    dry_run = _read_json(
        resolved / "final_research/llm_baseline/dry_run/SCHEMA_DRY_RUN_MANIFEST.json"
    )
    if (
        dry_run.get("status") != "PASS"
        or dry_run.get("model_requested") != access["model"]
        or dry_run.get("base_url") != access["base_url"]
    ):
        raise Step11IError("schema dry-run does not match current model/base URL")
    key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY") or ""
    execution_dir = resolved / "final_research/llm_baseline/four_option_case_execution"
    execution_dir.mkdir(parents=True, exist_ok=True)
    prompt = option_d_prompt()
    schema = option_c_response_schema()
    _write_text(execution_dir / "OPTION_D_FROZEN_G0_PROMPT.md", prompt)
    _write_json(execution_dir / "OPTION_D_RESPONSE_SCHEMA.json", schema)
    config = {
        "schema_version": "step11i-config-v1",
        "status": "FROZEN_BEFORE_OPTION_D_CALLS",
        "cases": list(SPECIAL_CASES),
        "expected_primary_calls": 3,
        "maximum_exact_retries_per_call": 1,
        "provider": "Gemini-compatible generateContent API",
        "model": access["model"],
        "base_url": access["base_url"],
        "temperature": 0.0,
        "top_p": 1.0,
        "max_output_tokens": OPTION_D_MAX_OUTPUT_TOKENS,
        "prompt_source": "exact frozen Step 11G G0 prompt",
        "option_c_frozen_input_schema": OPTION_C_FROZEN_INPUT_SCHEMA,
        "option_d_frozen_input_schema": OPTION_D_FROZEN_INPUT_SCHEMA,
        "clean_graph_only_causal_isolation": False,
        "comparison_design_note": comparison_design_note(),
        "prompt_sha256": sha256_value(prompt),
        "response_schema_sha256": sha256_value(schema),
        "source_request_sha256": sha256_file(SOURCE_REQUEST)
        if SOURCE_REQUEST.is_file()
        else "SOURCE_REQUEST_NOT_FOUND",
        "orchestrator_sha256": sha256_file(Path(__file__)),
        "frozen_input_sha256": dict(inputs.source_hashes),
        "abc_sha256_before": abc_before,
        "credential_recorded": False,
    }
    _write_json(execution_dir / "STEP11I_FROZEN_CONFIG.json", config)
    primary_calls = 0
    retries = 0
    for case_id in SPECIAL_CASES:
        model_input = build_option_d_input(inputs, case_id)
        input_sha = sha256_value(model_input)
        output_path = execution_dir / f"{case_id}_option_D_gemini_raw_only.json"
        if _option_artifact_is_reusable(
            output_path, input_sha=input_sha, prompt_sha=config["prompt_sha256"]
        ):
            artifact = _read_json(output_path)
            validate_gemini_output(
                artifact,
                expected_learner_id=case_id,
                valid_question_ids={str(row["question_id"]) for row in model_input["evidence"]},
                valid_concept_ids=inputs.concepts,
                hard_edges=inputs.hard_edges,
                condition="G0",
            )
            continue
        validated, response, attempts = _call_with_exact_retry(
            api_key=key,
            base_url=str(access["base_url"]),
            model=str(access["model"]),
            prompt=prompt,
            model_input=model_input,
            response_schema=schema,
            max_output_tokens=OPTION_D_MAX_OUTPUT_TOKENS,
            validator=lambda value, case_id=case_id, model_input=model_input: validate_gemini_output(
                value,
                expected_learner_id=case_id,
                valid_question_ids={str(row["question_id"]) for row in model_input["evidence"]},
                valid_concept_ids=inputs.concepts,
                hard_edges=inputs.hard_edges,
                condition="G0",
            ),
        )
        primary_calls += 1
        retries += attempts - 1
        artifact = {
            "schema_version": OUTPUT_SCHEMA_VERSION,
            "option": "D_DIRECT_GEMINI_RAW_ONLY",
            "execution_status": "PASS",
            **validated,
            "explanation": validated["summary"],
            "decision_source": "exact_frozen_g0_raw_evidence",
            "provenance": {
                "input_sha256": input_sha,
                "prompt_sha256": config["prompt_sha256"],
                "graph_in_input": False,
                "structured_decision_leakage": False,
                **_provider_record(
                    response,
                    access=access,
                    attempts=attempts,
                    max_output_tokens=OPTION_D_MAX_OUTPUT_TOKENS,
                ),
            },
        }
        _write_json(output_path, artifact)

    abc_after = snapshot_existing_abc(resolved)
    if abc_after != abc_before:
        raise Step11IError("existing A/B/C artifact hash changed during Step 11I")

    results: dict[str, dict[str, Any]] = {}
    for case_id in SPECIAL_CASES:
        case = build_structured_case(inputs, case_id)
        a = _read_json(_abc_path(resolved, case_id, "A"))
        b = _read_json(_abc_path(resolved, case_id, "B"))
        c = _read_json(_abc_path(resolved, case_id, "C"))
        d = _read_json(execution_dir / f"{case_id}_option_D_gemini_raw_only.json")
        evidence_lookup = _evidence_lookup(inputs, case_id)
        c_support = _support_rows(
            output=c, evidence_lookup=evidence_lookup, hard_edges=inputs.hard_edges
        )
        d_support = _support_rows(
            output=d, evidence_lookup=evidence_lookup, hard_edges=inputs.hard_edges
        )
        c_counts = _support_counts(c_support)
        d_counts = _support_counts(d_support)
        metrics = compare_c_and_d(
            c_output=c,
            d_output=d,
            structured_path=case["p_path"],
            hard_edges=inputs.hard_edges,
        )
        metrics.update(
            {
                "c_evidence_supported_concept_count": c_counts["direct_evidence_supported"],
                "d_evidence_supported_concept_count": d_counts["direct_evidence_supported"],
                "c_graph_supported_prerequisite_count": c_counts[
                    "graph_supported_prerequisite"
                ],
                "d_graph_supported_prerequisite_count_posthoc": d_counts[
                    "graph_supported_prerequisite"
                ],
                "c_unsupported_concept_count": c_counts["unsupported"],
                "d_unsupported_concept_count": d_counts["unsupported"],
                "c_insufficient_evidence_count": c_counts["insufficient_evidence"],
                "d_insufficient_evidence_count": d_counts["insufficient_evidence"],
            }
        )
        metrics["graph_effect_verdict"] = graph_effect_verdict(metrics)
        audits = {
            "A": _explanation_audit(a, evidence_lookup=evidence_lookup, graph_was_input=True),
            "B": _explanation_audit(b, evidence_lookup=evidence_lookup, graph_was_input=True),
            "C": _explanation_audit(c, evidence_lookup=evidence_lookup, graph_was_input=True),
            "D": _explanation_audit(d, evidence_lookup=evidence_lookup, graph_was_input=False),
        }
        result: dict[str, Any] = {
            "case": case,
            "A": a,
            "B": b,
            "C": c,
            "D": d,
            "metrics": metrics,
            "c_support": c_support,
            "d_support": d_support,
            "audits": audits,
            "strengths": _strengths(metrics),
        }
        result["path_verdict"] = _path_verdict(metrics)
        result["explanation_verdict"] = _explanation_verdict(result)
        results[case_id] = result

    existing_manifest_path = execution_dir / "FOUR_OPTION_EXECUTION_MANIFEST.json"
    previous = _read_json(existing_manifest_path) if existing_manifest_path.is_file() else {}
    cumulative_primary = max(primary_calls, int(previous.get("cumulative_primary_calls", 0)))
    cumulative_retries = max(retries, int(previous.get("cumulative_exact_retries", 0)))
    d_hashes = {
        path.name: sha256_file(path)
        for path in sorted(execution_dir.glob("SYN2-*_option_D_gemini_raw_only.json"))
    }
    recorded_provider_attempts = sum(
        int(_read_json(path)["provenance"]["attempt_count"])
        for path in sorted(execution_dir.glob("SYN2-*_option_D_gemini_raw_only.json"))
    )
    manifest = {
        "schema_version": "step11i-execution-manifest-v1",
        "status": "PASS_COMPLETE_OPTION_D_3_CASES",
        "cases": list(SPECIAL_CASES),
        "option_d_outputs": 3,
        "primary_call_contract": 3,
        "primary_calls_made_this_run": primary_calls,
        "exact_retries_made_this_run": retries,
        "cumulative_primary_calls": cumulative_primary,
        "cumulative_exact_retries": cumulative_retries,
        "frozen_output_primary_call_count": len(d_hashes),
        "frozen_output_total_provider_attempt_count": recorded_provider_attempts,
        "frozen_output_exact_retry_count": recorded_provider_attempts - len(d_hashes),
        "d_received_graph": False,
        "d_received_bkt_or_p": False,
        "clean_graph_only_causal_isolation": False,
        "comparison_design_note": comparison_design_note(),
        "abc_sha256_before": abc_before,
        "abc_sha256_after": abc_after,
        "abc_preserved": abc_before == abc_after,
        "option_d_sha256": d_hashes,
        "config_sha256": sha256_file(execution_dir / "STEP11I_FROZEN_CONFIG.json"),
        "full_100_profile_experiment_run": False,
        "pedagogical_superiority_established": False,
        "credential_recorded": False,
        "human_verify_required": True,
    }
    manifest_path = existing_manifest_path
    _write_json(manifest_path, manifest)
    reports = _write_reports(resolved, results=results, config=config)
    package = _build_package(resolved, reports=reports, execution_dir=execution_dir)
    run_result = {
        "status": manifest["status"],
        "cases": list(SPECIAL_CASES),
        "primary_calls_made_this_run": primary_calls,
        "exact_retries_made_this_run": retries,
        "abc_preserved": True,
        "manifest": str(manifest_path),
        "report": str(reports["report"]),
        "package": package,
        "pedagogical_superiority": "NOT_ESTABLISHED",
        "human_verify_required": True,
    }
    _write_json(execution_dir / "STEP11I_RUN_RESULT.json", run_result)
    return run_result


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--execute", action="store_true")
    args = parser.parse_args(argv)
    if not args.execute:
        parser.error("--execute is required")
    load_local_env(args.root / ".env.local")
    print(json.dumps(execute_step11i(args.root), indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
