from __future__ import annotations

import csv
import tempfile
import unittest
from pathlib import Path

from research_plan.final_experiments.rq2_pre_adjudication import (
    build_focused_cases,
    main,
    write_focused_artifacts,
)


class Rq2PreAdjudicationTests(unittest.TestCase):
    def test_deduplicates_question_dimensions_and_excludes_unused_difficulty(self) -> None:
        reviewer_1 = [
            self._question(
                "Q001",
                technical_correctness="Correct",
                ambiguity="Clear",
                concept_mapping="Correct",
                difficulty_rating="Hard",
            ),
            self._question("Q002", difficulty_rating="Hard"),
        ]
        reviewer_2 = [
            self._question(
                "Q001",
                technical_correctness="Needs revision",
                ambiguity="Minor ambiguity",
                concept_mapping="Correct",
                difficulty_rating="Easy",
                comment="The item has a technical and wording concern.",
            ),
            self._question("Q002", difficulty_rating="Easy"),
        ]

        cases = build_focused_cases(
            reviewer_1,
            reviewer_2,
            [],
            [],
            difficulty_used=False,
        )

        self.assertEqual(len(cases), 1)
        self.assertEqual(cases[0]["item_or_edge_id"], "Q001")
        self.assertEqual(
            cases[0]["dimension"],
            "technical_correctness | ambiguity",
        )
        self.assertEqual(cases[0]["severity"], "CRITICAL")
        self.assertIn("A: Option A", cases[0]["all_answer_options_if_question"])
        self.assertEqual(cases[0]["human_decision"], "")

    def test_includes_difficulty_when_final_method_uses_it(self) -> None:
        reviewer_1 = [self._question("Q001", difficulty_rating="Hard")]
        reviewer_2 = [self._question("Q001", difficulty_rating="Easy")]
        cases = build_focused_cases(
            reviewer_1,
            reviewer_2,
            [],
            [],
            difficulty_used=True,
        )
        self.assertEqual(len(cases), 1)
        self.assertEqual(cases[0]["dimension"], "difficulty_rating")
        self.assertEqual(cases[0]["severity"], "NON_GATING")

    def test_prerequisite_disagreement_is_critical(self) -> None:
        graph_1 = [self._edge("P001", "Yes")]
        graph_2 = [self._edge("P001", "Partially / Context-dependent")]
        cases = build_focused_cases([], [], graph_1, graph_2, difficulty_used=False)
        self.assertEqual(len(cases), 1)
        self.assertEqual(cases[0]["record_type"], "prerequisite_edge")
        self.assertEqual(cases[0]["severity"], "CRITICAL")
        self.assertIn("C01", cases[0]["question_or_edge_text"])

    def test_mismatched_ids_fail_closed(self) -> None:
        with self.assertRaisesRegex(ValueError, "different item IDs"):
            build_focused_cases(
                [self._question("Q001")],
                [self._question("Q002")],
                [],
                [],
                difficulty_used=False,
            )

    def test_changed_bound_source_field_fails_closed(self) -> None:
        reviewer_1 = self._question("Q001")
        reviewer_2 = self._question("Q001")
        reviewer_2["stem"] = "Changed after distribution"
        with self.assertRaisesRegex(ValueError, "changed bound item field stem"):
            build_focused_cases(
                [reviewer_1],
                [reviewer_2],
                [],
                [],
                difficulty_used=False,
            )

    def test_major_ambiguity_is_major_and_supports_is_non_gating(self) -> None:
        question_1 = [self._question("Q001", ambiguity="Clear")]
        question_2 = [self._question("Q001", ambiguity="Major ambiguity")]
        graph_1 = [self._edge("S001", "Yes", relation="supports")]
        graph_2 = [self._edge("S001", "Partially", relation="supports")]
        cases = build_focused_cases(
            question_1,
            question_2,
            graph_1,
            graph_2,
            difficulty_used=False,
        )
        self.assertEqual(cases[0]["severity"], "MAJOR")
        self.assertEqual(cases[1]["severity"], "NON_GATING")
        self.assertIn("Does not affect", cases[1]["algorithmic_impact"])

    def test_writes_required_focused_artifacts(self) -> None:
        cases = build_focused_cases(
            [self._question("Q001", technical_correctness="Correct")],
            [self._question("Q001", technical_correctness="Needs revision")],
            [self._edge("P001", "Yes")],
            [self._edge("P001", "Partially / Context-dependent")],
            difficulty_used=False,
        )
        with tempfile.TemporaryDirectory() as directory:
            paths = write_focused_artifacts(cases, Path(directory))
            self.assertEqual(set(paths), {
                "disagreement_table",
                "summary",
                "adjudication_decisions",
                "human_guide",
                "human_package",
            })
            with paths["disagreement_table"].open(encoding="utf-8-sig", newline="") as handle:
                rows = list(csv.DictReader(handle))
            self.assertEqual(len(rows), 2)
            self.assertTrue(all(row["human_decision"] == "" for row in rows))
            with paths["adjudication_decisions"].open(encoding="utf-8-sig", newline="") as handle:
                decision_rows = list(csv.DictReader(handle))
            self.assertIn("research_action", decision_rows[0])
            self.assertTrue(all(row["research_action"] == "" for row in decision_rows))
            package = paths["human_package"].read_text(encoding="utf-8")
            self.assertIn("# RQ2 Human Adjudication Package", package)
            self.assertIn("## Case 1: Question Q001", package)
            self.assertIn("All answer options", package)
            self.assertIn("Current correct answer", package)
            self.assertIn("Current concept mapping", package)
            self.assertIn("## Case 2: Prerequisite Edge P001", package)
            self.assertIn("Allowed Human Decisions", package)
            self.assertIn("Allowed Research Actions", package)

    def test_cli_validates_and_writes_focused_gate(self) -> None:
        metadata = {
            "reviewer_id": "R1",
            "expertise": "Web Development",
            "years_experience": "8",
            "review_date": "2026-08-29",
            "independence_statement": "Completed independently",
            "conflict_disclosure": "None",
        }
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            question_1 = {**self._question("Q001", difficulty_rating="Hard"), **metadata}
            question_2 = {
                **self._question(
                    "Q001",
                    technical_correctness="Needs revision",
                    difficulty_rating="Easy",
                ),
                **{**metadata, "reviewer_id": "R2"},
            }
            graph_1 = {**self._edge("P001", "Yes"), **metadata}
            graph_2 = {
                **self._edge("P001", "Partially / Context-dependent"),
                **{**metadata, "reviewer_id": "R2"},
            }
            self._write_rows(root / "q1.csv", question_1)
            self._write_rows(root / "q2.csv", question_2)
            self._write_rows(root / "g1.csv", graph_1)
            self._write_rows(root / "g2.csv", graph_2)
            self.assertEqual(
                main(
                    [
                        "--question-reviewer-1", str(root / "q1.csv"),
                        "--question-reviewer-2", str(root / "q2.csv"),
                        "--graph-reviewer-1", str(root / "g1.csv"),
                        "--graph-reviewer-2", str(root / "g2.csv"),
                        "--difficulty-status", "NOT_USED_IN_FINAL_METHOD",
                        "--output-dir", str(root / "out"),
                    ]
                ),
                0,
            )
            with (root / "out" / "adjudication_decisions.csv").open(
                encoding="utf-8-sig", newline=""
            ) as handle:
                rows = list(csv.DictReader(handle))
            self.assertEqual(len(rows), 2)
            self.assertNotIn("difficulty_rating", rows[0]["dimension"])

    @staticmethod
    def _question(item_id: str, **ratings: str) -> dict[str, str]:
        values = {
            "item_id": item_id,
            "position": "1",
            "stem": "Question text",
            "option_A": "Option A",
            "option_B": "Option B",
            "option_C": "Option C",
            "option_D": "Option D",
            "keyed_answer": "B",
            "keyed_answer_text": "Option B",
            "concept_ids": "1",
            "difficulty": "medium",
            "technical_correctness": "Correct",
            "ambiguity": "Clear",
            "concept_mapping": "Correct",
            "difficulty_rating": "Medium",
            "comment": "",
        }
        values.update(ratings)
        return values

    @staticmethod
    def _edge(edge_id: str, decision: str, *, relation: str = "prerequisite") -> dict[str, str]:
        return {
            "edge_id": edge_id,
            "from_concept_id": "C01",
            "from_concept_name": "HTML structure",
            "to_concept_id": "C02",
            "to_concept_name": "Semantic HTML",
            "relation": relation,
            "rationale": "Structure precedes semantics.",
            "relation_decision": decision,
            "confidence_1_to_5": "4",
            "comment": "",
        }

    @staticmethod
    def _write_rows(path: Path, row: dict[str, str]) -> None:
        with path.open("w", encoding="utf-8-sig", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(row))
            writer.writeheader()
            writer.writerow(row)


if __name__ == "__main__":
    unittest.main()
