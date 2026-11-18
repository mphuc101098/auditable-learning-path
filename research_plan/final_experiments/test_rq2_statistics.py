from __future__ import annotations

import unittest

from research_plan.final_experiments.rq2_statistics import run_paired_comparisons


class Rq2StatisticsTests(unittest.TestCase):
    def test_central_pipeline_bootstraps_and_holm_adjusts_primary_comparisons(self) -> None:
        records = []
        for index in range(20):
            learner = f"L{index:02d}"
            records.extend(
                [
                    {"learnerId": learner, "method": "PROPOSED", "metrics": {"need_alignment_at_5": 0.8 + index / 1000}},
                    {"learnerId": learner, "method": "B3", "metrics": {"need_alignment_at_5": 0.6}},
                    {"learnerId": learner, "method": "B1", "metrics": {"need_alignment_at_5": 0.5}},
                    {"learnerId": learner, "method": "B2", "metrics": {"need_alignment_at_5": None if index == 0 else 0.4}},
                ]
            )
        result = run_paired_comparisons(records, bootstrap_replicates=100, seed=20260824)
        primary = [row for row in result if row["comparisonScope"] == "primary"]
        self.assertEqual(
            {row["comparison"] for row in primary},
            {"B1_vs_B3", "B3_vs_PROPOSED"},
        )
        self.assertTrue(all(row["holmAdjustedP"] is not None for row in primary))
        proposed_b2 = next(row for row in result if row["comparison"] == "PROPOSED_vs_B2")
        self.assertEqual(proposed_b2["nPairs"], 19)
        self.assertEqual(proposed_b2["nExcluded"], 1)

    def test_duplicate_learner_method_record_is_rejected(self) -> None:
        records = [
            {"learnerId": "L1", "method": "B1", "metrics": {"m": 1.0}},
            {"learnerId": "L1", "method": "B1", "metrics": {"m": 2.0}},
        ]
        with self.assertRaisesRegex(ValueError, "duplicate"):
            run_paired_comparisons(records, bootstrap_replicates=10)

    def test_no_valid_pairs_emit_explicit_na_record(self) -> None:
        records = [
            {"learnerId": "L1", "method": "B1", "metrics": {"m": None}},
            {"learnerId": "L1", "method": "B3", "metrics": {"m": None}},
            {"learnerId": "L1", "method": "PROPOSED", "metrics": {"m": None}},
        ]
        rows = run_paired_comparisons(records, bootstrap_replicates=10)
        primary = [row for row in rows if row["comparisonScope"] == "primary"]
        self.assertEqual(len(primary), 2)
        self.assertTrue(all(row["status"] == "NA" for row in primary))
        self.assertTrue(all(row["nPairs"] == 0 for row in primary))
        self.assertTrue(all(row["reason"] == "no_valid_paired_observations" for row in primary))


if __name__ == "__main__":
    unittest.main()
