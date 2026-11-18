from __future__ import annotations

import json
import sys
import unittest
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODULE_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(MODULE_DIR))

from review_question_bank import (  # noqa: E402
    FLAGGED_IDS,
    answer_distribution,
    build_v3_candidate,
    score_mismatch_count,
)


V2_PATH = Path(r"artifacts/local")
COHORT_PACK_PATH = Path(
    r"artifacts/local"
)
MATRIX_PATH = Path(r"artifacts/local")


class QuestionBankCandidateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.v2 = json.loads(V2_PATH.read_text(encoding="utf-8-sig"))
        cls.candidate = build_v3_candidate(cls.v2)

    def test_v2_distribution_matches_supervisor_finding(self) -> None:
        self.assertEqual(
            answer_distribution(self.v2["items"]),
            {"A": 78, "B": 55, "C": 13, "D": 4},
        )

    def test_candidate_is_balanced_without_long_runs(self) -> None:
        distribution = answer_distribution(self.candidate["items"])
        self.assertEqual(distribution, {"A": 38, "B": 38, "C": 37, "D": 37})
        answers = [item["correct"] for item in self.candidate["items"]]
        self.assertFalse(any(a == b == c for a, b, c in zip(answers, answers[1:], answers[2:])))

        by_concept: dict[int, list[str]] = defaultdict(list)
        for item in self.candidate["items"]:
            for concept_id in item["concept_ids"]:
                by_concept[int(concept_id)].append(item["correct"])
        self.assertTrue(all(len(set(answers)) > 1 for answers in by_concept.values()))

    def test_non_flagged_items_keep_semantic_correct_content(self) -> None:
        source_by_id = {item["item_id"]: item for item in self.v2["items"]}
        for candidate_item in self.candidate["items"]:
            if candidate_item["item_id"] in FLAGGED_IDS:
                continue
            source = source_by_id[candidate_item["item_id"]]
            source_correct = next(
                option for option in source["options"] if option["key"] == source["correct"]
            )
            candidate_correct = next(
                option
                for option in candidate_item["options"]
                if option["key"] == candidate_item["correct"]
            )
            self.assertEqual(candidate_correct["text"], source_correct["text"])
            self.assertEqual(candidate_correct["text_en"], source_correct["text_en"])

    def test_q136_states_synchronous_throw_rejects_the_promise(self) -> None:
        q136 = next(item for item in self.candidate["items"] if item["item_id"] == "Q136")
        correct = next(option for option in q136["options"] if option["key"] == q136["correct"])
        self.assertIn("reject", correct["text_en"].lower())
        self.assertIn("synchronous", correct["text_en"].lower())
        self.assertTrue(q136["revision"]["changed"])
        self.assertIn("Technical correctness", q136["revision"]["reason"])

    def test_mapping_and_difficulty_are_not_optimized_or_silently_changed(self) -> None:
        source_by_id = {item["item_id"]: item for item in self.v2["items"]}
        for item in self.candidate["items"]:
            source = source_by_id[item["item_id"]]
            self.assertEqual(item["concept_ids"], source["concept_ids"])
            self.assertEqual(item["difficulty"], source["difficulty"])

    def test_revision_and_moodle_shuffle_metadata_are_explicit(self) -> None:
        self.assertEqual(self.candidate["source_version"], "2.0.0")
        self.assertEqual(self.candidate["pack_version"], "3.0.0-candidate.1")
        self.assertTrue(self.candidate["quiz_binding"]["shuffle_answers"])
        self.assertTrue(all("revision" in item for item in self.candidate["items"]))
        revised = {
            item["item_id"]
            for item in self.candidate["items"]
            if "Content review" in item["revision"]["reason"]
            or "Technical correctness" in item["revision"]["reason"]
        }
        self.assertEqual(revised, FLAGGED_IDS)

    def test_all_150_candidate_items_are_structurally_complete(self) -> None:
        items = self.candidate["items"]
        item_ids = [item["item_id"] for item in items]
        layout_ids = [entry["item_id"] for entry in self.candidate["layout_map"]]
        self.assertEqual(len(items), 150)
        self.assertEqual(len(set(item_ids)), 150)
        self.assertEqual(layout_ids, item_ids)
        self.assertEqual(len(self.candidate["concepts"]), 28)
        for item in items:
            self.assertTrue(item["stem"].strip())
            self.assertTrue(item["stem_en"].strip())
            self.assertEqual(len(item["options"]), 4)
            self.assertEqual({option["key"] for option in item["options"]}, set("ABCD"))
            self.assertEqual(
                sum(option["key"] == item["correct"] for option in item["options"]),
                1,
            )
            self.assertTrue(all(option["text"].strip() for option in item["options"]))
            self.assertTrue(all(option["text_en"].strip() for option in item["options"]))
            self.assertTrue(item["feedback"]["general"].strip())
            self.assertTrue(item["feedback"]["general_en"].strip())
            self.assertEqual(item["revision"]["source_version"], "2.0.0")


class HistoricalProvenanceTests(unittest.TestCase):
    def test_cohort_scores_match_v1_pack_and_not_v2(self) -> None:
        cohort_pack = json.loads(COHORT_PACK_PATH.read_text(encoding="utf-8-sig"))
        v2 = json.loads(V2_PATH.read_text(encoding="utf-8-sig"))
        self.assertEqual(score_mismatch_count(MATRIX_PATH, cohort_pack), 0)
        self.assertEqual(score_mismatch_count(MATRIX_PATH, v2), 100)


if __name__ == "__main__":
    unittest.main()
