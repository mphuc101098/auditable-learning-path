from __future__ import annotations

import unittest

import numpy as np
import pandas as pd

from research_plan.final_experiments.rq1_evaluation import (
    MODEL_COLUMNS,
    PAIRED_COMPARISONS,
    PRIMARY_METRICS,
    aggregate_model_metrics,
    joint_learner_bootstrap,
)


def evaluation_frame() -> pd.DataFrame:
    rows: list[dict[str, float | int]] = []
    labels = {
        1: (0, 1, 0, 1),
        2: (0, 0, 1, 1),
        3: (1, 1, 0, 0),
        4: (0, 1, 1, 0),
    }
    for learner, outcomes in labels.items():
        for position, actual in enumerate(outcomes):
            good = 0.85 if actual else 0.15
            rows.append(
                {
                    "student_id": learner,
                    "skill_id": 10 + position % 2,
                    "actual": actual,
                    "global_prior": 0.5,
                    "skill_prior": 0.65 if actual else 0.35,
                    "pfa_probability": 0.75 if actual else 0.25,
                    "bkt_probability": good,
                }
            )
    return pd.DataFrame(rows)


class Rq1EvaluationTests(unittest.TestCase):
    def test_metrics_include_overall_macro_learner_and_macro_skill(self) -> None:
        metrics = aggregate_model_metrics(evaluation_frame())
        self.assertEqual(
            set(metrics["scope"]),
            {"overall_interaction", "macro_learner", "macro_skill"},
        )
        self.assertEqual(set(metrics["model"]), set(MODEL_COLUMNS))
        self.assertEqual(len(metrics), 3 * len(MODEL_COLUMNS))
        self.assertTrue(
            {"auc", "log_loss", "brier", "rmse", "accuracy", "defined_auc_groups"}
            <= set(metrics.columns)
        )
        macro = metrics.loc[metrics["scope"] == "macro_learner"]
        self.assertTrue((macro["group_count"] == 4).all())
        self.assertTrue((macro["defined_auc_groups"] == 4).all())

    def test_macro_auc_excludes_only_undefined_groups(self) -> None:
        frame = evaluation_frame()
        frame.loc[frame["student_id"] == 4, "actual"] = 1
        metrics = aggregate_model_metrics(frame)
        macro = metrics.loc[metrics["scope"] == "macro_learner"]
        self.assertTrue((macro["group_count"] == 4).all())
        self.assertTrue((macro["defined_auc_groups"] == 3).all())
        self.assertTrue(np.isfinite(macro["auc"]).all())

    def test_joint_bootstrap_is_deterministic_and_covers_frozen_pairs(self) -> None:
        first_ci, first_pairs = joint_learner_bootstrap(
            evaluation_frame(), replicates=80, seed=20260818
        )
        second_ci, second_pairs = joint_learner_bootstrap(
            evaluation_frame(), replicates=80, seed=20260818
        )
        pd.testing.assert_frame_equal(first_ci, second_ci)
        pd.testing.assert_frame_equal(first_pairs, second_pairs)
        self.assertEqual(len(first_ci), len(MODEL_COLUMNS) * len(PRIMARY_METRICS))
        self.assertEqual(len(first_pairs), len(PAIRED_COMPARISONS) * len(PRIMARY_METRICS))
        self.assertEqual(set(first_pairs["metric"]), set(PRIMARY_METRICS))
        self.assertEqual(set(first_pairs["comparison"]), set(PAIRED_COMPARISONS))
        self.assertTrue((first_pairs["replicates"] == 80).all())
        self.assertTrue((first_pairs["seed"] == 20260818).all())
        self.assertTrue((first_pairs["resampling_unit"] == "learner").all())
        self.assertTrue((first_pairs["holm_family"] == "metric").all())
        self.assertTrue((first_pairs["holm_adjusted_p"] >= first_pairs["raw_p"]).all())
        self.assertTrue((first_pairs["direction"] == "positive_favors_model_a").all())


if __name__ == "__main__":
    unittest.main()
