"""Inert deterministic regression tests for the hierarchical resampling contract."""

from __future__ import annotations

import unittest
from unittest.mock import patch

import numpy as np

from research_audit.reviewer12_robustness_2026_11_12.hierarchical_bootstrap import (
    bootstrap_draws, interaction_weights, percentile_rows, resampling_plan,
)


class HierarchicalBootstrapFixtureTests(unittest.TestCase):
    def test_complete_joint_plan_replays(self) -> None:
        first = resampling_plan(8)
        second = resampling_plan(8)
        for a, b in zip(first, second, strict=True):
            np.testing.assert_array_equal(a, b)

    def test_zero_and_constant_vectors(self) -> None:
        values = np.full((9, 10, 3, 20, 4), .125)
        draws = bootstrap_draws(values, resampling_plan(12), block_size=3)
        self.assertEqual(draws.shape, (12, 9, 10, 3))
        np.testing.assert_array_equal(draws, .125)

    def test_exact_and_nested_indices_are_used(self) -> None:
        values = np.empty((9, 10, 3, 20, 4))
        for graph in range(20):
            for rep in range(4):
                values[..., graph, rep] = graph * 10 + rep
        e80 = np.zeros((1, 80), dtype=np.int16)
        graphs = np.full((1, 20), 19, dtype=np.int16)
        reps = np.full((1, 20, 4), 3, dtype=np.int16)
        draws = bootstrap_draws(values, (e80, graphs, reps))
        self.assertEqual(draws[0, 0, 0, 0], 0)
        self.assertEqual(draws[0, 0, 4, 0], 193)

    def test_interaction_weights_are_balanced(self) -> None:
        for name, weights in interaction_weights().items():
            self.assertAlmostEqual(float(weights.sum()), 0)
            self.assertEqual(len(weights), 8, name)

    def test_interval_tables_cover_every_contrast(self) -> None:
        values = np.full((9, 10, 3, 20, 4), .125)
        draws = bootstrap_draws(values, resampling_plan(12))
        with patch("research_audit.reviewer12_robustness_2026_11_12.hierarchical_bootstrap.DRAWS", 12):
            rows = percentile_rows(values, draws)
        self.assertEqual(len(rows["BOOTSTRAP_CELL_CI.csv"]), 270)
        self.assertEqual(len(rows["BOOTSTRAP_PROFILE_CI.csv"]), 27)
        self.assertEqual(len(rows["BOOTSTRAP_INTERACTION_CI.csv"]), 12)
        self.assertTrue(all(row["ci95_low"] == row["ci95_high"] for row in rows["BOOTSTRAP_CELL_CI.csv"]))


if __name__ == "__main__":
    unittest.main()
