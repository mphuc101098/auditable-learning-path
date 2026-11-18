from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from research_plan.final_experiments.rq2_step11k import (
    audit_frozen_evidence,
    build_delivery,
)


ROOT = Path(__file__).resolve().parents[2]


class Step11KFinalDeliveryTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.evidence = audit_frozen_evidence(ROOT)

    def test_frozen_rq1_and_rq2_facts_are_bound(self) -> None:
        self.assertAlmostEqual(self.evidence["rq1"]["bkt"]["auc"], 0.7003427714)
        self.assertEqual(self.evidence["rq1"]["test_interactions"], 47921)
        self.assertEqual(self.evidence["rq1"]["test_learners"], 625)
        self.assertEqual(
            self.evidence["instrument"]["answer_positions"],
            {"A": 34, "B": 38, "C": 35, "D": 43},
        )
        self.assertEqual(self.evidence["graph"], {"concepts": 28, "hard": 29, "supports": 5})
        self.assertEqual(self.evidence["rq2"]["graph_active_corrections"], 68)
        self.assertEqual(self.evidence["rq2"]["priority_changed"], 86)

    def test_external_path_ratings_are_not_fabricated(self) -> None:
        self.assertFalse(self.evidence["expert"]["formal_path_ratings_used"])
        self.assertEqual(self.evidence["expert"]["completed_path_rating_rows"], 0)
        self.assertTrue(self.evidence["expert"]["instrument_graph_review_complete"])

    def test_clean_gemini_case_experiment_is_closed(self) -> None:
        self.assertTrue(self.evidence["gemini"]["experiment_closed"])
        self.assertEqual(self.evidence["gemini"]["cases"], ["SYN2-041", "SYN2-005", "SYN2-095"])
        self.assertFalse(self.evidence["gemini"]["full_100_profile_benchmark_run"])

    def test_generated_report_obeys_claim_and_stale_text_gates(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary) / "delivery"
            paths = build_delivery(ROOT, output_dir=output, update_root_files=False)
            report = paths["report"].read_text(encoding="utf-8")
            self.assertIn("SUPERVISOR REQUIREMENT 1 = CLOSED IN PROTOCOL / LONGITUDINAL CLAIM NOT MADE", report)
            self.assertIn("A=34, B=38, C=35, D=43", report)
            self.assertIn("PENDING_EXTERNAL_EXPERT", report)
            self.assertIn("SYN2-041", report)
            self.assertIn("SYN2-005", report)
            self.assertIn("SYN2-095", report)
            self.assertIn("BKT và Gemini áp dụng các chính sách quyết định khác nhau", report)
            self.assertNotIn("graph = 33 edges", report.lower())
            self.assertNotIn("32 prerequisite + 3 supports", report.lower())
            self.assertNotIn("54 concept learning steps", report.lower())
            self.assertNotIn("TODO", report)
            self.assertTrue(paths["package"].is_file())


if __name__ == "__main__":
    unittest.main()
