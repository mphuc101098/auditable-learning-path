"""Focused, fail-closed RQ2 disagreement extraction before human adjudication."""

from __future__ import annotations

import argparse
import csv
import json
from collections import Counter
from pathlib import Path
from typing import Mapping, Sequence

from research_plan.final_experiments.rq2_review_workflow import (
    QUESTION_DIMENSIONS,
    read_review_csv,
    validate_graph_review_values,
    validate_question_review_values,
    validate_reviewer_metadata,
)


DISAGREEMENT_FIELDS = (
    "record_type",
    "item_or_edge_id",
    "dimension",
    "reviewer_1_value",
    "reviewer_2_value",
    "reviewer_1_comment",
    "reviewer_2_comment",
    "question_or_edge_text",
    "all_answer_options_if_question",
    "current_answer_key_if_question",
    "current_concept_mapping_if_question",
    "edge_rationale_if_graph",
    "severity",
    "algorithmic_impact",
    "recommended_human_question",
    "human_decision",
    "human_comment",
)

ADJUDICATION_FIELDS = (
    *DISAGREEMENT_FIELDS,
    "research_action",
    "adjudicator_id",
    "adjudication_date",
)

QUESTION_SOURCE_FIELDS = (
    "item_id",
    "position",
    "stem",
    "option_A",
    "option_B",
    "option_C",
    "option_D",
    "keyed_answer",
    "keyed_answer_text",
    "concept_ids",
    "difficulty",
)

GRAPH_SOURCE_FIELDS = (
    "edge_id",
    "from_concept_id",
    "from_concept_name",
    "to_concept_id",
    "to_concept_name",
    "relation",
    "rationale",
)

_SEVERITY_ORDER = {"NON_GATING": 0, "MAJOR": 1, "CRITICAL": 2}


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generate focused RQ2 adjudication artifacts")
    parser.add_argument("--question-reviewer-1", type=Path, required=True)
    parser.add_argument("--question-reviewer-2", type=Path, required=True)
    parser.add_argument("--graph-reviewer-1", type=Path, required=True)
    parser.add_argument("--graph-reviewer-2", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument(
        "--difficulty-status",
        choices=("NOT_USED_IN_FINAL_METHOD", "USED_IN_FINAL_METHOD"),
        required=True,
    )
    args = parser.parse_args(argv)

    question_1 = read_review_csv(args.question_reviewer_1)
    question_2 = read_review_csv(args.question_reviewer_2)
    graph_1 = read_review_csv(args.graph_reviewer_1)
    graph_2 = read_review_csv(args.graph_reviewer_2)
    for rows in (question_1, question_2, graph_1, graph_2):
        validate_reviewer_metadata(rows)
    validate_question_review_values(question_1)
    validate_question_review_values(question_2)
    validate_graph_review_values(graph_1)
    validate_graph_review_values(graph_2)

    difficulty_used = args.difficulty_status == "USED_IN_FINAL_METHOD"
    excluded_difficulty = sum(
        left.get("difficulty_rating", "").strip()
        != right.get("difficulty_rating", "").strip()
        for left, right in _matched_rows(
            question_1,
            question_2,
            id_field="item_id",
            entity_name="item",
            source_fields=QUESTION_SOURCE_FIELDS,
        )
    )
    cases = build_focused_cases(
        question_1,
        question_2,
        graph_1,
        graph_2,
        difficulty_used=difficulty_used,
    )
    paths = write_focused_artifacts(
        cases,
        args.output_dir,
        difficulty_used=difficulty_used,
        excluded_difficulty_count=0 if difficulty_used else excluded_difficulty,
    )
    print(
        json.dumps(
            {
                "status": "WAITING_FOR_HUMAN_ADJUDICATION",
                "cases": len(cases),
                "questionCases": sum(row["record_type"] == "question" for row in cases),
                "graphCases": sum(row["record_type"] != "question" for row in cases),
                "difficultyUsed": difficulty_used,
                "outputs": {name: str(path.resolve()) for name, path in paths.items()},
            },
            indent=2,
            sort_keys=True,
        )
    )
    return 0


def build_focused_cases(
    question_reviewer_1: Sequence[Mapping[str, str]],
    question_reviewer_2: Sequence[Mapping[str, str]],
    graph_reviewer_1: Sequence[Mapping[str, str]],
    graph_reviewer_2: Sequence[Mapping[str, str]],
    *,
    difficulty_used: bool,
) -> list[dict[str, str]]:
    """Return one human-readable case per disagreeing item or graph edge."""

    cases: list[dict[str, str]] = []
    for left, right in _matched_rows(
        question_reviewer_1,
        question_reviewer_2,
        id_field="item_id",
        entity_name="item",
        source_fields=QUESTION_SOURCE_FIELDS,
    ):
        dimensions = [
            name
            for name in QUESTION_DIMENSIONS
            if left.get(name, "").strip() != right.get(name, "").strip()
            and (name != "difficulty_rating" or difficulty_used)
        ]
        if not dimensions:
            continue
        cases.append(_question_case(left, right, dimensions))

    for left, right in _matched_rows(
        graph_reviewer_1,
        graph_reviewer_2,
        id_field="edge_id",
        entity_name="edge",
        source_fields=GRAPH_SOURCE_FIELDS,
    ):
        if left.get("relation_decision", "").strip() == right.get("relation_decision", "").strip():
            continue
        cases.append(_graph_case(left, right))

    return sorted(cases, key=_case_sort_key)


def write_focused_artifacts(
    cases: Sequence[Mapping[str, str]],
    output_dir: Path,
    *,
    difficulty_used: bool = False,
    excluded_difficulty_count: int = 0,
) -> dict[str, Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    disagreement_path = output_dir / "disagreement_table.csv"
    summary_path = output_dir / "DISAGREEMENT_SUMMARY.md"
    adjudication_path = output_dir / "adjudication_decisions.csv"
    guide_path = output_dir / "HUMAN_ADJUDICATION_GUIDE.md"
    package_path = output_dir / "HUMAN_ADJUDICATION_PACKAGE.md"

    _write_csv(disagreement_path, DISAGREEMENT_FIELDS, cases)
    adjudication_rows = [
        {**{field: row.get(field, "") for field in DISAGREEMENT_FIELDS}, "research_action": "", "adjudicator_id": "", "adjudication_date": ""}
        for row in cases
    ]
    _write_csv(adjudication_path, ADJUDICATION_FIELDS, adjudication_rows)
    summary_path.write_text(
        _summary_markdown(cases, difficulty_used, excluded_difficulty_count),
        encoding="utf-8",
    )
    guide_path.write_text(
        _human_guide_markdown(cases, difficulty_used, excluded_difficulty_count),
        encoding="utf-8",
    )
    package_path.write_text(
        _human_package_markdown(cases, difficulty_used, excluded_difficulty_count),
        encoding="utf-8",
    )
    return {
        "disagreement_table": disagreement_path,
        "summary": summary_path,
        "adjudication_decisions": adjudication_path,
        "human_guide": guide_path,
        "human_package": package_path,
    }


def _question_case(
    left: Mapping[str, str],
    right: Mapping[str, str],
    dimensions: Sequence[str],
) -> dict[str, str]:
    severities = [_question_severity(name, left.get(name, ""), right.get(name, "")) for name in dimensions]
    impacts = [_question_impact(name) for name in dimensions]
    questions = [_question_prompt(name) for name in dimensions]
    return {
        "record_type": "question",
        "item_or_edge_id": left["item_id"],
        "dimension": " | ".join(dimensions),
        "reviewer_1_value": _dimension_values(left, dimensions),
        "reviewer_2_value": _dimension_values(right, dimensions),
        "reviewer_1_comment": left.get("comment", "").strip(),
        "reviewer_2_comment": right.get("comment", "").strip(),
        "question_or_edge_text": left.get("stem", "").strip(),
        "all_answer_options_if_question": "\n".join(
            f"{key}: {left.get(f'option_{key}', '').strip()}" for key in "ABCD"
        ),
        "current_answer_key_if_question": (
            f"{left.get('keyed_answer', '').strip()}: {left.get('keyed_answer_text', '').strip()}"
        ),
        "current_concept_mapping_if_question": left.get("concept_ids", "").strip(),
        "edge_rationale_if_graph": "",
        "severity": max(severities, key=_SEVERITY_ORDER.__getitem__),
        "algorithmic_impact": " ".join(dict.fromkeys(impacts)),
        "recommended_human_question": " ".join(dict.fromkeys(questions)),
        "human_decision": "",
        "human_comment": "",
    }


def _graph_case(left: Mapping[str, str], right: Mapping[str, str]) -> dict[str, str]:
    relation = left.get("relation", "").strip()
    severity = "CRITICAL" if relation == "prerequisite" else "NON_GATING"
    return {
        "record_type": f"{relation}_edge",
        "item_or_edge_id": left["edge_id"],
        "dimension": "relation_decision",
        "reviewer_1_value": left.get("relation_decision", "").strip(),
        "reviewer_2_value": right.get("relation_decision", "").strip(),
        "reviewer_1_comment": left.get("comment", "").strip(),
        "reviewer_2_comment": right.get("comment", "").strip(),
        "question_or_edge_text": (
            f"{left.get('from_concept_id', '').strip()} {left.get('from_concept_name', '').strip()}"
            f" -> {left.get('to_concept_id', '').strip()} {left.get('to_concept_name', '').strip()}"
            f" ({relation})"
        ),
        "all_answer_options_if_question": "",
        "current_answer_key_if_question": "",
        "current_concept_mapping_if_question": "",
        "edge_rationale_if_graph": left.get("rationale", "").strip(),
        "severity": severity,
        "algorithmic_impact": (
            "Changes hard prerequisite closure, root-gap detection, topological ordering, "
            "priority prerequisite deficiency, generated paths, and graph metrics."
            if relation == "prerequisite"
            else "Does not affect final hard-prerequisite computation under the frozen supports exclusion rule."
        ),
        "recommended_human_question": (
            "Must the source concept be learned before the target concept, or is this relationship "
            "context-dependent/non-prerequisite?"
        ),
        "human_decision": "",
        "human_comment": "",
    }


def _matched_rows(
    left_rows: Sequence[Mapping[str, str]],
    right_rows: Sequence[Mapping[str, str]],
    *,
    id_field: str,
    entity_name: str,
    source_fields: Sequence[str],
) -> list[tuple[Mapping[str, str], Mapping[str, str]]]:
    left = _index(left_rows, id_field, entity_name)
    right = _index(right_rows, id_field, entity_name)
    if set(left) != set(right):
        raise ValueError(f"review files contain different {entity_name} IDs")
    result = []
    for entity_id in sorted(left, key=_natural_id_key):
        for field in source_fields:
            if str(left[entity_id].get(field, "")) != str(right[entity_id].get(field, "")):
                raise ValueError(f"review files changed bound {entity_name} field {field} for {entity_id}")
        result.append((left[entity_id], right[entity_id]))
    return result


def _index(
    rows: Sequence[Mapping[str, str]], id_field: str, entity_name: str
) -> dict[str, Mapping[str, str]]:
    result: dict[str, Mapping[str, str]] = {}
    for row in rows:
        entity_id = str(row.get(id_field, "")).strip()
        if not entity_id or entity_id in result:
            raise ValueError(f"{entity_name} IDs must be non-empty and unique")
        result[entity_id] = row
    return result


def _question_severity(dimension: str, left: str, right: str) -> str:
    if dimension in {"technical_correctness", "concept_mapping"}:
        return "CRITICAL"
    if dimension == "ambiguity" and "Major ambiguity" in {left, right}:
        return "MAJOR"
    return "NON_GATING"


def _question_impact(dimension: str) -> str:
    return {
        "technical_correctness": "May invalidate item scoring and downstream mastery evidence.",
        "ambiguity": "May weaken instrument validity or require retaining/excluding the historical item with an explicit limitation.",
        "concept_mapping": "Directly changes response-to-concept evidence, mastery, weak concepts, root gaps, and generated paths.",
        "difficulty_rating": "Affects descriptive difficulty reporting only when difficulty is not consumed by the final method.",
    }[dimension]


def _question_prompt(dimension: str) -> str:
    return {
        "technical_correctness": "Is the keyed answer technically correct for the exact historical stem and options?",
        "ambiguity": "Does the wording permit more than one defensible answer or materially impair validity?",
        "concept_mapping": "Which concept does this exact historical item measure, and must its mapping change before freeze?",
        "difficulty_rating": "Which difficulty label best reflects the item under the declared rubric?",
    }[dimension]


def _dimension_values(row: Mapping[str, str], dimensions: Sequence[str]) -> str:
    return " | ".join(f"{name}={row.get(name, '').strip()}" for name in dimensions)


def _natural_id_key(value: str) -> tuple[str, int | str]:
    prefix = "".join(char for char in value if not char.isdigit())
    digits = "".join(char for char in value if char.isdigit())
    return prefix, int(digits) if digits else value


def _case_sort_key(row: Mapping[str, str]) -> tuple[int, tuple[str, int | str]]:
    return (0 if row["record_type"] == "question" else 1, _natural_id_key(row["item_or_edge_id"]))


def _write_csv(path: Path, fields: Sequence[str], rows: Sequence[Mapping[str, str]]) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def _summary_markdown(
    cases: Sequence[Mapping[str, str]],
    difficulty_used: bool,
    excluded_difficulty_count: int,
) -> str:
    question_cases = [row for row in cases if row["record_type"] == "question"]
    graph_cases = [row for row in cases if row["record_type"] != "question"]
    dimensions = Counter(
        dimension
        for row in cases
        for dimension in row["dimension"].split(" | ")
    )
    severities = Counter(row["severity"] for row in cases)
    lines = [
        "# RQ2 Focused Disagreement Summary",
        "",
        "Status: **WAITING FOR HUMAN ADJUDICATION**",
        "",
        f"- Unique questions requiring human decision: {len(question_cases)}.",
        f"- Unique graph edges requiring human decision: {len(graph_cases)}.",
        f"- Focused human cases: {len(cases)}.",
        f"- Difficulty used in final method: {'YES' if difficulty_used else 'NO'}.",
        f"- Difficulty disagreements excluded from human gate: {excluded_difficulty_count}.",
        "",
        "## Dimensions",
        "",
    ]
    lines.extend(f"- `{name}`: {count}." for name, count in sorted(dimensions.items()))
    lines.extend(["", "## Severity", ""])
    lines.extend(f"- `{name}`: {severities.get(name, 0)}." for name in ("CRITICAL", "MAJOR", "NON_GATING"))
    lines.extend(
        [
            "",
            "## Potential Effect On Final RQ2",
            "",
            "Technical-correctness and concept-mapping cases can alter usable historical evidence.",
            "Prerequisite-edge cases can alter root gaps, topological constraints, priority scores, paths, and metrics.",
            "Minor-ambiguity cases require a documented retain/limit/exclude decision but do not automatically change scoring.",
            "Difficulty disagreement is retained as descriptive validity evidence and does not block input freeze because final RQ2 computation does not consume difficulty.",
            "",
            "Raw reviewer files and pre-adjudication agreement remain immutable.",
            "",
        ]
    )
    return "\n".join(lines)


def _human_guide_markdown(
    cases: Sequence[Mapping[str, str]],
    difficulty_used: bool,
    excluded_difficulty_count: int,
) -> str:
    question_count = sum(row["record_type"] == "question" for row in cases)
    graph_count = len(cases) - question_count
    return f"""# RQ2 Focused Human Adjudication Guide

Status: **HUMAN VERIFY REQUIRED**

Review only `adjudication_decisions.csv`. It contains all question text,
options, current key/mapping, graph endpoints/rationale, both reviewer values,
comments, algorithmic impact, and a recommended human question.

## Workload

- Questions: {question_count}
- Graph edges: {graph_count}
- Total deduplicated cases: {len(cases)}
- Difficulty cases included: {'YES' if difficulty_used else 'NO'}
- Difficulty disagreements preserved but excluded: {excluded_difficulty_count}

## Human decision

Fill `human_decision` with exactly one value:

- `ACCEPT_REVIEWER_1`
- `ACCEPT_REVIEWER_2`
- `REVISE`
- `REMOVE`
- `THIRD_EXPERT`

For question cases, also fill `research_action` with exactly one value:

- `KEEP_HISTORICAL`
- `RETAIN_WITH_LIMITATION`
- `EXCLUDE_FROM_FINAL_SCORING`
- `CORRECT_MAPPING_BEFORE_FREEZE`
- `RESCORE_FROM_RAW_OPTIONS`
- `THIRD_EXPERT`

For graph cases use `KEEP_HISTORICAL`, `REVISE`, `REMOVE`, or `THIRD_EXPERT`
as the research action. Always provide `human_comment`, `adjudicator_id`, and
`adjudication_date` in `YYYY-MM-DD` format.

Do not edit reviewer raw files. Do not change pre-adjudication agreement. Do
not select the more favorable value merely to improve RQ2 outcomes. If a
critical case cannot be resolved, choose `THIRD_EXPERT`.

After return, Codex will preserve and hash the completed file, validate every
decision, generate `ADJUDICATION_REPORT.md`, and only then prepare candidate
instrument/graph freeze artifacts. Final RQ2 remains unauthorized now.
"""


def _human_package_markdown(
    cases: Sequence[Mapping[str, str]],
    difficulty_used: bool,
    excluded_difficulty_count: int,
) -> str:
    question_count = sum(row["record_type"] == "question" for row in cases)
    graph_count = len(cases) - question_count
    lines = [
        "# RQ2 Human Adjudication Package",
        "",
        "Status: **WAITING FOR HUMAN ADJUDICATION**",
        "",
        "This package is self-contained. Review the cases below, then record the",
        "same decisions in `adjudication_decisions.csv`. Do not edit either raw",
        "reviewer's file and do not rewrite questions that learners already answered.",
        "",
        "## Gate Summary",
        "",
        f"- Focused cases: {len(cases)}",
        f"- Unique historical questions: {question_count}",
        f"- Unique graph edges: {graph_count}",
        f"- Difficulty used in final RQ2 computation: {'YES' if difficulty_used else 'NO'}",
        f"- Difficulty disagreements excluded from this gate: {excluded_difficulty_count}",
        "- Final RQ2 authorized: NO",
        "",
        "## Allowed Human Decisions",
        "",
        "- `ACCEPT_REVIEWER_1`",
        "- `ACCEPT_REVIEWER_2`",
        "- `REVISE`",
        "- `REMOVE`",
        "- `THIRD_EXPERT`",
        "",
        "## Allowed Research Actions",
        "",
        "Historical-question cases:",
        "",
        "- `KEEP_HISTORICAL`",
        "- `RETAIN_WITH_LIMITATION`",
        "- `EXCLUDE_FROM_FINAL_SCORING`",
        "- `CORRECT_MAPPING_BEFORE_FREEZE`",
        "- `RESCORE_FROM_RAW_OPTIONS`",
        "- `THIRD_EXPERT`",
        "",
        "Graph cases:",
        "",
        "- `KEEP_HISTORICAL`",
        "- `REVISE`",
        "- `REMOVE`",
        "- `THIRD_EXPERT`",
        "",
        "## Focused Cases",
        "",
    ]

    for index, row in enumerate(cases, start=1):
        record_type = row["record_type"]
        entity_id = row["item_or_edge_id"]
        if record_type == "question":
            lines.extend(_question_package_case(index, entity_id, row))
        else:
            relation = record_type.removesuffix("_edge").replace("_", " ").title()
            lines.extend(_graph_package_case(index, entity_id, relation, row))

    lines.extend(
        [
            "## Completion Requirements",
            "",
            "For every row in `adjudication_decisions.csv`, complete:",
            "",
            "- `human_decision`",
            "- `human_comment`",
            "- `research_action`",
            "- `adjudicator_id`",
            "- `adjudication_date` in `YYYY-MM-DD` format",
            "",
            "Use `THIRD_EXPERT` when a critical case cannot be resolved. Human",
            "verification must complete before any instrument, graph, or protocol freeze.",
            "",
        ]
    )
    return "\n".join(lines)


def _question_package_case(
    index: int,
    entity_id: str,
    row: Mapping[str, str],
) -> list[str]:
    return [
        f"### Case {index}: Question {entity_id}",
        "",
        f"- Disagreement dimensions: `{row['dimension']}`",
        f"- Severity: **{row['severity']}**",
        "- Question stem:",
        "",
        "````text",
        row["question_or_edge_text"],
        "````",
        "",
        "- All answer options:",
        "",
        "````text",
        row["all_answer_options_if_question"],
        "````",
        "",
        f"- Current correct answer: `{row['current_answer_key_if_question']}`",
        f"- Current concept mapping: `{row['current_concept_mapping_if_question']}`",
        f"- Reviewer 1 judgment: `{row['reviewer_1_value']}`",
        f"- Reviewer 1 comment: {row['reviewer_1_comment'] or '(none)'}",
        f"- Reviewer 2 judgment: `{row['reviewer_2_value']}`",
        f"- Reviewer 2 comment: {row['reviewer_2_comment'] or '(none)'}",
        f"- Algorithmic/research impact: {row['algorithmic_impact']}",
        f"- Human decision question: **{row['recommended_human_question']}**",
        "- Allowed decision values: `ACCEPT_REVIEWER_1`, `ACCEPT_REVIEWER_2`, `REVISE`, `REMOVE`, `THIRD_EXPERT`",
        "- Allowed research actions: `KEEP_HISTORICAL`, `RETAIN_WITH_LIMITATION`, `EXCLUDE_FROM_FINAL_SCORING`, `CORRECT_MAPPING_BEFORE_FREEZE`, `RESCORE_FROM_RAW_OPTIONS`, `THIRD_EXPERT`",
        "",
    ]


def _graph_package_case(
    index: int,
    entity_id: str,
    relation: str,
    row: Mapping[str, str],
) -> list[str]:
    return [
        f"### Case {index}: {relation} Edge {entity_id}",
        "",
        f"- Source concept -> target concept: `{row['question_or_edge_text']}`",
        f"- Relation type: `{relation.lower()}`",
        f"- Current rationale: {row['edge_rationale_if_graph']}",
        f"- Reviewer 1 judgment: `{row['reviewer_1_value']}`",
        f"- Reviewer 1 comment: {row['reviewer_1_comment'] or '(none)'}",
        f"- Reviewer 2 judgment: `{row['reviewer_2_value']}`",
        f"- Reviewer 2 comment: {row['reviewer_2_comment'] or '(none)'}",
        f"- Severity: **{row['severity']}**",
        f"- Possible effect on root gaps/path/metrics: {row['algorithmic_impact']}",
        f"- Human decision question: **{row['recommended_human_question']}**",
        "- Allowed decision values: `ACCEPT_REVIEWER_1`, `ACCEPT_REVIEWER_2`, `REVISE`, `REMOVE`, `THIRD_EXPERT`",
        "- Allowed research actions: `KEEP_HISTORICAL`, `REVISE`, `REMOVE`, `THIRD_EXPERT`",
        "",
    ]


if __name__ == "__main__":
    raise SystemExit(main())
