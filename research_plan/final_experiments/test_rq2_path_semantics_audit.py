"""Tests for the independent Step 07A path-semantics audit."""

from __future__ import annotations

import unittest

from research_plan.final_experiments.rq2_path_semantics_audit import (
    coverage_value,
    graph_effect_classification,
    path_length_distribution,
    pairwise_order_changes,
)


class PathSemanticsAuditTests(unittest.TestCase):
    def test_path_distribution_does_not_infer_fixed_length_from_mean(self) -> None:
        result = path_length_distribution([0, 1, 9, 10, 11, 28])
        self.assertEqual(result["minimum_path_length"], 0)
        self.assertEqual(result["maximum_path_length"], 28)
        self.assertEqual(result["paths_length_0"], 1)
        self.assertEqual(result["paths_length_1_to_9"], 2)
        self.assertEqual(result["paths_length_10"], 1)
        self.assertEqual(result["paths_length_gt_10"], 2)
        self.assertFalse(result["all_paths_length_10"])

    def test_empty_target_coverage_is_not_applicable(self) -> None:
        self.assertIsNone(coverage_value(0, 0))
        self.assertEqual(coverage_value(3, 3), 1.0)
        self.assertEqual(coverage_value(2, 4), 0.5)

    def test_graph_effect_classes_are_mutually_exclusive(self) -> None:
        self.assertEqual(graph_effect_classification(False, 0, 0), "NO_GRAPH_EFFECT")
        self.assertEqual(
            graph_effect_classification(True, 3, 0),
            "ACTIVE_CONSTRAINT_CORRECTION",
        )
        self.assertEqual(
            graph_effect_classification(True, 0, 0),
            "TOPOLOGICAL_TIEBREAK_ONLY",
        )

    def test_pairwise_order_changes_counts_discordant_pairs(self) -> None:
        self.assertEqual(pairwise_order_changes(["C01", "C02", "C03"], ["C01", "C03", "C02"]), 1)
        self.assertEqual(pairwise_order_changes([], []), 0)
        with self.assertRaises(ValueError):
            pairwise_order_changes(["C01"], ["C02"])


if __name__ == "__main__":
    unittest.main()
