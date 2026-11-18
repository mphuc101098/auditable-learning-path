from __future__ import annotations

import unittest

import numpy as np

from research_plan.final_experiments.rq1_methods import (
    BktParameters,
    binary_metrics,
    bkt_sequence_predictions,
    holm_adjust,
    paired_learner_bootstrap,
)


class Rq1MethodTests(unittest.TestCase):
    def test_bkt_predicts_before_observing_current_label(self) -> None:
        parameters = BktParameters(l0=0.2, learn=0.1, guess=0.2, slip=0.1)
        correct = bkt_sequence_predictions([1, 1], parameters)
        incorrect = bkt_sequence_predictions([0, 1], parameters)
        self.assertAlmostEqual(correct[0], incorrect[0])
        self.assertGreater(correct[1], incorrect[1])

    def test_binary_metrics_handle_perfect_and_constant_rankings(self) -> None:
        perfect = binary_metrics(np.array([0, 0, 1, 1]), np.array([0.1, 0.2, 0.8, 0.9]))
        constant = binary_metrics(np.array([0, 1]), np.array([0.5, 0.5]))
        self.assertEqual(perfect["auc"], 1.0)
        self.assertEqual(constant["auc"], 0.5)
        self.assertLess(perfect["log_loss"], constant["log_loss"])

    def test_holm_adjust_is_monotone_in_sorted_order(self) -> None:
        adjusted = holm_adjust({"a": 0.01, "b": 0.03, "c": 0.04})
        self.assertEqual(adjusted["a"], 0.03)
        self.assertEqual(adjusted["b"], 0.06)
        self.assertEqual(adjusted["c"], 0.06)

    def test_paired_bootstrap_resamples_learners_not_rows(self) -> None:
        learner_ids = np.array([1, 1, 2, 2, 3, 3])
        labels = np.array([0, 1, 0, 1, 0, 1], dtype=float)
        model_a = np.array([0.1, 0.9, 0.2, 0.8, 0.3, 0.7])
        model_b = np.full(6, 0.5)
        first = paired_learner_bootstrap(
            learner_ids,
            labels,
            model_a,
            model_b,
            metric="log_loss",
            replicates=100,
            seed=20260818,
        )
        second = paired_learner_bootstrap(
            learner_ids,
            labels,
            model_a,
            model_b,
            metric="log_loss",
            replicates=100,
            seed=20260818,
        )
        self.assertEqual(first, second)
        self.assertGreater(first["difference"], 0.0)
        self.assertEqual(first["resampling_unit"], "learner")


if __name__ == "__main__":
    unittest.main()

