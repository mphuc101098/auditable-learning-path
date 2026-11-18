from __future__ import annotations

import unittest

import numpy as np
import pandas as pd

from research_plan.final_experiments.rq1_methods import BktParameters
from research_plan.final_experiments.rq1_methods import bkt_negative_log_likelihood
from research_plan.final_experiments.rq1_training import (
    BktConfig,
    PfaConfig,
    bkt_prepared_negative_log_likelihood,
    fit_bkt,
    fit_regularized_pfa,
)


def synthetic_frames() -> tuple[pd.DataFrame, pd.DataFrame]:
    rows: list[dict[str, int | str]] = []
    patterns = {
        1: [0, 1, 1, 1, 1, 1],
        2: [0, 0, 1, 1, 1, 1],
        3: [1, 0, 1, 1, 1, 1],
        4: [0, 1, 0, 1, 1, 1],
        5: [0, 1, 1, 0, 1, 1],
        6: [1, 0, 0, 1, 1, 1],
    }
    for learner, labels in patterns.items():
        split = "train" if learner <= 4 else "validation"
        successes = 0
        failures = 0
        for order, label in enumerate(labels, start=1):
            rows.append(
                {
                    "student_id": learner,
                    "skill_id": 10,
                    "interaction_order": order,
                    "event_sequence_index": order,
                    "correct": label,
                    "prior_successes": successes,
                    "prior_failures": failures,
                    "prior_opportunities": successes + failures,
                    "learner_split": split,
                }
            )
            successes += label
            failures += 1 - label
    # Skill 99 is intentionally sparse and must use the pooled BKT fallback.
    rows.extend(
        [
            {
                "student_id": 1,
                "skill_id": 99,
                "interaction_order": 7,
                "event_sequence_index": 7,
                "correct": 0,
                "prior_successes": 0,
                "prior_failures": 0,
                "prior_opportunities": 0,
                "learner_split": "train",
            },
            {
                "student_id": 5,
                "skill_id": 99,
                "interaction_order": 7,
                "event_sequence_index": 7,
                "correct": 1,
                "prior_successes": 0,
                "prior_failures": 0,
                "prior_opportunities": 0,
                "learner_split": "validation",
            },
        ]
    )
    frame = pd.DataFrame(rows)
    return (
        frame.loc[frame["learner_split"] == "train"].reset_index(drop=True),
        frame.loc[frame["learner_split"] == "validation"].reset_index(drop=True),
    )


class Rq1TrainingTests(unittest.TestCase):
    def test_prepared_bkt_likelihood_matches_reference(self) -> None:
        sequences = [np.array([0, 1, 1]), np.array([1]), np.array([1, 0])]
        parameters = BktParameters(0.2, 0.1, 0.2, 0.1)
        expected = bkt_negative_log_likelihood(sequences, parameters)
        actual = bkt_prepared_negative_log_likelihood(sequences, parameters)
        self.assertAlmostEqual(actual, expected, places=10)

    def test_training_rejects_test_rows(self) -> None:
        train, validation = synthetic_frames()
        validation.loc[0, "learner_split"] = "test"
        with self.assertRaisesRegex(ValueError, "test split"):
            fit_regularized_pfa(train, validation, PfaConfig(c_values=(0.1,)))

    def test_regularized_pfa_is_deterministic_and_supports_unseen_skill(self) -> None:
        train, validation = synthetic_frames()
        config = PfaConfig(c_values=(0.1, 1.0), maxiter=250)
        first = fit_regularized_pfa(train, validation, config)
        second = fit_regularized_pfa(train, validation, config)
        self.assertEqual(first.selected_c, second.selected_c)
        self.assertAlmostEqual(first.validation_log_loss, second.validation_log_loss)
        unseen = validation.iloc[[0]].copy()
        unseen["skill_id"] = 777
        probability = first.model.predict(unseen)[0]
        self.assertTrue(np.isfinite(probability))
        self.assertGreater(probability, 0.0)
        self.assertLess(probability, 1.0)

    def test_fitted_bkt_records_sparse_skill_fallback(self) -> None:
        train, validation = synthetic_frames()
        config = BktConfig(
            shrinkage_values=(1.0,),
            minimum_interactions=(4,),
            starts=(BktParameters(0.2, 0.1, 0.2, 0.1),),
            maxiter=250,
        )
        result = fit_bkt(train, validation, config)
        self.assertEqual(result.selected_minimum_interactions, 4)
        self.assertEqual(result.fallback_reasons[99], "below_minimum_interactions")
        probabilities = result.predict(validation)
        self.assertEqual(len(probabilities), len(validation))
        self.assertTrue(np.isfinite(probabilities).all())


if __name__ == "__main__":
    unittest.main()
