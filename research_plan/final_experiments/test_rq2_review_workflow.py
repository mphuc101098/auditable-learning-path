from __future__ import annotations

import csv
import tempfile
import unittest
from pathlib import Path

from research_plan.final_experiments.rq2_review_workflow import (
    compute_review_agreement,
    generate_adjudication_rows,
    generate_question_review_forms,
    main,
    validate_reviewer_metadata,
    validate_question_review_values,
)


class Rq2ReviewWorkflowTests(unittest.TestCase):
    def test_generates_independent_reviewer_forms(self) -> None:
        instrument = {
            "items": [
                {
                    "item_id": "Q001",
                    "position": 1,
                    "stem": "Stem",
                    "options": [{"key": "A", "text": "A"}, {"key": "B", "text": "B"}],
                    "correct": "B",
                    "concept_ids": [1],
                    "difficulty": "easy",
                }
            ]
        }
        with tempfile.TemporaryDirectory() as directory:
            paths = generate_question_review_forms(instrument, Path(directory))
            self.assertEqual(len(paths), 2)
            with paths[0].open(encoding="utf-8-sig", newline="") as handle:
                first = list(csv.DictReader(handle))[0]
            self.assertIn("technical_correctness", first)
            self.assertNotIn("reviewer_2_correctness", first)
            self.assertEqual(first["keyed_answer"], "B")

    def test_computes_raw_agreement_kappa_and_disagreements(self) -> None:
        reviewer_1 = [
            {"entity_id": "Q1", "technical_correctness": "Correct", "ambiguity": "Clear"},
            {"entity_id": "Q2", "technical_correctness": "Incorrect", "ambiguity": "Major ambiguity"},
        ]
        reviewer_2 = [
            {"entity_id": "Q1", "technical_correctness": "Correct", "ambiguity": "Clear"},
            {"entity_id": "Q2", "technical_correctness": "Correct", "ambiguity": "Major ambiguity"},
        ]
        result = compute_review_agreement(
            reviewer_1,
            reviewer_2,
            entity_id_field="entity_id",
            dimensions=("technical_correctness", "ambiguity"),
        )
        self.assertEqual(result["dimensions"]["technical_correctness"]["rawAgreement"], 0.5)
        self.assertEqual(result["dimensions"]["ambiguity"]["rawAgreement"], 1.0)
        self.assertEqual(result["disagreementCount"], 1)
        adjudication = generate_adjudication_rows(result)
        self.assertEqual(len(adjudication), 1)
        self.assertEqual(adjudication[0]["final_status"], "")

    def test_blank_reviews_are_rejected(self) -> None:
        rows = [{"entity_id": "Q1", "technical_correctness": ""}]
        with self.assertRaisesRegex(ValueError, "no completed ratings"):
            compute_review_agreement(rows, rows, entity_id_field="entity_id", dimensions=("technical_correctness",))

    def test_reviewer_metadata_must_be_complete_and_consistent(self) -> None:
        complete = {
            "reviewer_id": "R1",
            "expertise": "Web Development",
            "years_experience": "5",
            "review_date": "2026-08-27",
            "independence_statement": "Completed independently",
            "conflict_disclosure": "None",
        }
        validate_reviewer_metadata([{**complete}, {**complete}])
        with self.assertRaisesRegex(ValueError, "metadata is incomplete"):
            validate_reviewer_metadata([{**complete, "expertise": ""}])

    def test_cli_writes_pre_adjudication_outputs(self) -> None:
        metadata = {
            "reviewer_id": "R",
            "expertise": "Web Development",
            "years_experience": "5",
            "review_date": "2026-08-27",
            "independence_statement": "Independent",
            "conflict_disclosure": "None",
        }
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            question_fields = ["item_id", "technical_correctness", "ambiguity", "concept_mapping", "difficulty_rating", *metadata]
            graph_fields = ["edge_id", "relation", "relation_decision", "confidence_1_to_5", *metadata]
            for reviewer in (1, 2):
                self._write_rows(
                    root / f"q{reviewer}.csv",
                    question_fields,
                    [{"item_id": "Q1", "technical_correctness": "Correct", "ambiguity": "Clear", "concept_mapping": "Correct", "difficulty_rating": "Easy", **metadata}],
                )
                self._write_rows(
                    root / f"g{reviewer}.csv",
                    graph_fields,
                    [
                        {"edge_id": "P1", "relation": "prerequisite", "relation_decision": "Yes", "confidence_1_to_5": "5", **metadata},
                        {"edge_id": "S1", "relation": "supports", "relation_decision": "Yes", "confidence_1_to_5": "4", **metadata},
                    ],
                )
            self.assertEqual(
                main([
                    "--question-reviewer-1", str(root / "q1.csv"),
                    "--question-reviewer-2", str(root / "q2.csv"),
                    "--graph-reviewer-1", str(root / "g1.csv"),
                    "--graph-reviewer-2", str(root / "g2.csv"),
                    "--output-dir", str(root / "out"),
                ]),
                0,
            )
            self.assertTrue((root / "out" / "pre_adjudication_agreement.md").is_file())
            self.assertTrue((root / "out" / "adjudication_decisions.csv").is_file())

    def test_invalid_review_category_is_rejected(self) -> None:
        with self.assertRaisesRegex(ValueError, "invalid technical_correctness"):
            validate_question_review_values([
                {
                    "item_id": "Q1",
                    "technical_correctness": "Looks okay",
                    "ambiguity": "Clear",
                    "concept_mapping": "Correct",
                    "difficulty_rating": "Easy",
                }
            ])

    @staticmethod
    def _write_rows(path: Path, fieldnames: list[str], rows: list[dict[str, str]]) -> None:
        with path.open("w", encoding="utf-8-sig", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(rows)


if __name__ == "__main__":
    unittest.main()
