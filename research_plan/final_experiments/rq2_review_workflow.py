"""Independent reviewer forms, pre-adjudication agreement, and adjudication support."""

from __future__ import annotations

import argparse
import csv
from collections import Counter
from pathlib import Path
from typing import Iterable, Mapping, Sequence

QUESTION_DIMENSIONS = (
    "technical_correctness",
    "ambiguity",
    "concept_mapping",
    "difficulty_rating",
)
GRAPH_DIMENSIONS = ("relation_decision",)
REVIEWER_METADATA_FIELDS = (
    "reviewer_id",
    "expertise",
    "years_experience",
    "review_date",
    "independence_statement",
    "conflict_disclosure",
)
QUESTION_ALLOWED_VALUES = {
    "technical_correctness": {"Correct", "Needs revision", "Incorrect", "Unable to judge"},
    "ambiguity": {"Clear", "Minor ambiguity", "Major ambiguity", "Unable to judge"},
    "concept_mapping": {"Correct", "Partially aligned", "Incorrect", "Unable to judge"},
    "difficulty_rating": {"Easy", "Medium", "Hard", "Unable to judge"},
}
GRAPH_ALLOWED_VALUES = {
    "prerequisite": {"Yes", "Partially / Context-dependent", "No", "Unable to judge"},
    "supports": {"Yes", "Partially", "No", "Unable to judge"},
}


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Compute RQ2 pre-adjudication agreement")
    parser.add_argument("--question-reviewer-1", type=Path, required=True)
    parser.add_argument("--question-reviewer-2", type=Path, required=True)
    parser.add_argument("--graph-reviewer-1", type=Path, required=True)
    parser.add_argument("--graph-reviewer-2", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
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

    question = compute_review_agreement(
        question_1,
        question_2,
        entity_id_field="item_id",
        dimensions=QUESTION_DIMENSIONS,
    )
    graph_results: dict[str, object] = {}
    for relation in ("prerequisite", "supports"):
        left = [row for row in graph_1 if row.get("relation") == relation]
        right = [row for row in graph_2 if row.get("relation") == relation]
        graph_results[relation] = compute_review_agreement(
            left,
            right,
            entity_id_field="edge_id",
            dimensions=GRAPH_DIMENSIONS,
        )

    args.output_dir.mkdir(parents=True, exist_ok=True)
    report_path = args.output_dir / "pre_adjudication_agreement.md"
    report_path.write_text(_agreement_markdown(question, graph_results), encoding="utf-8")
    adjudication_rows = [
        {"review_surface": "question_bank", **row}
        for row in generate_adjudication_rows(question)
    ]
    for relation, result in graph_results.items():
        adjudication_rows.extend(
            {"review_surface": f"graph_{relation}", **row}
            for row in generate_adjudication_rows(result)
        )
    adjudication_path = args.output_dir / "adjudication_decisions.csv"
    fields = (
        "review_surface", "entity_id", "dimension", "reviewer_1", "reviewer_2",
        "final_status", "adjudicated_value", "adjudicator_comment", "third_expert_required",
    )
    _write_csv(adjudication_path, fields, adjudication_rows)
    print(report_path.resolve())
    print(adjudication_path.resolve())
    return 0


def generate_question_review_forms(
    instrument: Mapping[str, object],
    output_dir: Path,
) -> tuple[Path, Path]:
    items = instrument.get("items")
    if not isinstance(items, list) or not items:
        raise ValueError("instrument items are required")
    rows = []
    for item in items:
        options = {str(option["key"]): str(option["text"]) for option in item["options"]}
        correct = str(item["correct"])
        rows.append(
            {
                "item_id": item["item_id"],
                "position": item["position"],
                "stem": item["stem"],
                "option_A": options.get("A", ""),
                "option_B": options.get("B", ""),
                "option_C": options.get("C", ""),
                "option_D": options.get("D", ""),
                "keyed_answer": correct,
                "keyed_answer_text": options[correct],
                "concept_ids": "|".join(str(value) for value in item["concept_ids"]),
                "difficulty": item["difficulty"],
                **{field: "" for field in QUESTION_DIMENSIONS},
                "comment": "",
                **{field: "" for field in REVIEWER_METADATA_FIELDS},
            }
        )
    fieldnames = list(rows[0])
    output_dir.mkdir(parents=True, exist_ok=True)
    paths = tuple(output_dir / f"historical_pack_reviewer_{index}.csv" for index in (1, 2))
    for path in paths:
        _write_csv(path, fieldnames, rows)
    return paths


def generate_graph_review_forms(
    graph: Mapping[str, object],
    output_dir: Path,
) -> tuple[Path, Path]:
    nodes = graph.get("nodes")
    edges = graph.get("edges")
    if not isinstance(nodes, list) or not isinstance(edges, list):
        raise ValueError("graph nodes and edges are required")
    names = {str(node["conceptId"]): str(node["name"]) for node in nodes}
    rows = [
        {
            "edge_id": edge["edgeId"],
            "from_concept_id": edge["from"],
            "from_concept_name": names[str(edge["from"])],
            "to_concept_id": edge["to"],
            "to_concept_name": names[str(edge["to"])],
            "relation": edge["relation"],
            "rationale": edge.get("rationale", ""),
            "relation_decision": "",
            "confidence_1_to_5": "",
            "comment": "",
            **{field: "" for field in REVIEWER_METADATA_FIELDS},
        }
        for edge in edges
    ]
    output_dir.mkdir(parents=True, exist_ok=True)
    paths = tuple(output_dir / f"graph_reviewer_{index}.csv" for index in (1, 2))
    for path in paths:
        _write_csv(path, list(rows[0]), rows)
    return paths


def compute_review_agreement(
    reviewer_1: Sequence[Mapping[str, str]],
    reviewer_2: Sequence[Mapping[str, str]],
    *,
    entity_id_field: str,
    dimensions: Sequence[str],
) -> dict[str, object]:
    left = _index_rows(reviewer_1, entity_id_field)
    right = _index_rows(reviewer_2, entity_id_field)
    if set(left) != set(right):
        raise ValueError("review files contain different entity IDs")
    dimension_results: dict[str, object] = {}
    disagreements: list[dict[str, str]] = []
    completed_total = 0
    for dimension in dimensions:
        pairs = [
            (entity_id, left[entity_id].get(dimension, "").strip(), right[entity_id].get(dimension, "").strip())
            for entity_id in sorted(left)
        ]
        completed = [(entity_id, a, b) for entity_id, a, b in pairs if a and b]
        completed_total += len(completed)
        matches = sum(a == b for _, a, b in completed)
        dimension_disagreements = [
            {"entity_id": entity_id, "dimension": dimension, "reviewer_1": a, "reviewer_2": b}
            for entity_id, a, b in completed
            if a != b
        ]
        disagreements.extend(dimension_disagreements)
        dimension_results[dimension] = {
            "completedPairs": len(completed),
            "missingPairs": len(pairs) - len(completed),
            "rawAgreement": matches / len(completed) if completed else None,
            "cohenKappa": _cohen_kappa([(a, b) for _, a, b in completed]),
            "disagreementCount": len(dimension_disagreements),
        }
    if completed_total == 0:
        raise ValueError("no completed ratings are available")
    return {
        "entityCount": len(left),
        "dimensions": dimension_results,
        "disagreementCount": len(disagreements),
        "disagreements": disagreements,
        "stage": "PRE_ADJUDICATION",
    }


def generate_adjudication_rows(agreement: Mapping[str, object]) -> list[dict[str, str]]:
    disagreements = agreement.get("disagreements")
    if not isinstance(disagreements, list):
        raise ValueError("agreement payload has no disagreements")
    return [
        {
            **{key: str(row[key]) for key in ("entity_id", "dimension", "reviewer_1", "reviewer_2")},
            "final_status": "",
            "adjudicated_value": "",
            "adjudicator_comment": "",
            "third_expert_required": "",
        }
        for row in disagreements
    ]


def read_review_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def validate_reviewer_metadata(rows: Sequence[Mapping[str, str]]) -> dict[str, str]:
    if not rows:
        raise ValueError("review file is empty")
    values = {
        field: {str(row.get(field, "")).strip() for row in rows if str(row.get(field, "")).strip()}
        for field in REVIEWER_METADATA_FIELDS
    }
    if any(not field_values for field_values in values.values()):
        raise ValueError("reviewer metadata is incomplete")
    if any(len(field_values) != 1 for field_values in values.values()):
        raise ValueError("reviewer metadata is inconsistent across rows")
    return {field: next(iter(field_values)) for field, field_values in values.items()}


def validate_question_review_values(rows: Sequence[Mapping[str, str]]) -> None:
    for row in rows:
        entity_id = str(row.get("item_id", "")).strip() or "unknown item"
        for dimension, allowed in QUESTION_ALLOWED_VALUES.items():
            value = str(row.get(dimension, "")).strip()
            if value not in allowed:
                raise ValueError(f"invalid {dimension} for {entity_id}: {value or 'blank'}")


def validate_graph_review_values(rows: Sequence[Mapping[str, str]]) -> None:
    for row in rows:
        edge_id = str(row.get("edge_id", "")).strip() or "unknown edge"
        relation = str(row.get("relation", "")).strip()
        value = str(row.get("relation_decision", "")).strip()
        if relation not in GRAPH_ALLOWED_VALUES or value not in GRAPH_ALLOWED_VALUES[relation]:
            raise ValueError(f"invalid relation_decision for {edge_id}: {value or 'blank'}")
        confidence = str(row.get("confidence_1_to_5", "")).strip()
        if confidence not in {"1", "2", "3", "4", "5"}:
            raise ValueError(f"invalid confidence_1_to_5 for {edge_id}: {confidence or 'blank'}")


def _index_rows(rows: Sequence[Mapping[str, str]], id_field: str) -> dict[str, Mapping[str, str]]:
    result: dict[str, Mapping[str, str]] = {}
    for row in rows:
        entity_id = str(row.get(id_field, "")).strip()
        if not entity_id or entity_id in result:
            raise ValueError("review entity IDs must be non-empty and unique")
        result[entity_id] = row
    return result


def _cohen_kappa(pairs: Sequence[tuple[str, str]]) -> float | None:
    if not pairs:
        return None
    observed = sum(left == right for left, right in pairs) / len(pairs)
    left_counts = Counter(left for left, _ in pairs)
    right_counts = Counter(right for _, right in pairs)
    categories = set(left_counts) | set(right_counts)
    expected = sum(
        (left_counts[value] / len(pairs)) * (right_counts[value] / len(pairs))
        for value in categories
    )
    if expected == 1.0:
        return 1.0 if observed == 1.0 else None
    return (observed - expected) / (1.0 - expected)


def _write_csv(
    path: Path,
    fieldnames: Sequence[str],
    rows: Iterable[Mapping[str, object]],
) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def _agreement_markdown(
    question: Mapping[str, object],
    graph: Mapping[str, object],
) -> str:
    lines = [
        "# RQ2 Pre-Adjudication Agreement",
        "",
        "Status: **PRE-ADJUDICATION; RAW REVIEWS MUST REMAIN IMMUTABLE**",
        "",
        "## Historical Instrument",
        "",
        "| Dimension | Completed pairs | Missing pairs | Raw agreement | Cohen's kappa | Disagreements |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for name, value in question["dimensions"].items():
        lines.append(_dimension_row(name, value))
    for relation, result in graph.items():
        lines.extend(
            [
                "",
                f"## Graph: {relation}",
                "",
                "| Dimension | Completed pairs | Missing pairs | Raw agreement | Cohen's kappa | Disagreements |",
                "| --- | ---: | ---: | ---: | ---: | ---: |",
            ]
        )
        for name, value in result["dimensions"].items():
            lines.append(_dimension_row(name, value))
    lines.extend(
        [
            "",
            "Adjudication must use the separately generated disagreement table.",
            "Do not modify either raw reviewer file.",
            "",
        ]
    )
    return "\n".join(lines)


def _dimension_row(name: str, value: Mapping[str, object]) -> str:
    raw = "NA" if value["rawAgreement"] is None else f"{float(value['rawAgreement']):.4f}"
    kappa = "NA" if value["cohenKappa"] is None else f"{float(value['cohenKappa']):.4f}"
    return (
        f"| {name} | {value['completedPairs']} | {value['missingPairs']} | "
        f"{raw} | {kappa} | {value['disagreementCount']} |"
    )


if __name__ == "__main__":
    raise SystemExit(main())
