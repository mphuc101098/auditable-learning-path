"""Step 12M-B tests use structural fixtures only; no outcome is required."""
import unittest

import pandas as pd

from research_plan.final_experiments import rq1_llm_balanced_subset as step12mb


def fixture() -> pd.DataFrame:
    return pd.DataFrame([
        # Co-tagged first event: neither row has strictly prior history.
        dict(student_id=1, interaction_order=1, event_sequence_index=1, skill_id=10),
        dict(student_id=1, interaction_order=2, event_sequence_index=1, skill_id=11),
        dict(student_id=1, interaction_order=3, event_sequence_index=2, skill_id=12),
        dict(student_id=1, interaction_order=4, event_sequence_index=3, skill_id=13),
        # This learner has no eligible target.
        dict(student_id=2, interaction_order=1, event_sequence_index=1, skill_id=20),
        # This learner has three eligible targets.
        dict(student_id=3, interaction_order=1, event_sequence_index=1, skill_id=30),
        dict(student_id=3, interaction_order=2, event_sequence_index=2, skill_id=31),
        dict(student_id=3, interaction_order=3, event_sequence_index=3, skill_id=32),
        dict(student_id=3, interaction_order=4, event_sequence_index=4, skill_id=33),
    ])


class EligibilityTests(unittest.TestCase):
    def test_strictly_prior_event_semantics_and_cotag_exclusion(self):
        audit = step12mb.audit_eligibility(fixture())
        first = audit.loc[audit.student_id.eq(1)].sort_values("interaction_order")
        self.assertEqual(first.eligible.tolist(), [False, False, True, True])
        self.assertEqual(first.primary_reason.tolist(), [
            "NO_PRIOR_HISTORY", "NO_PRIOR_HISTORY", "ELIGIBLE", "ELIGIBLE"
        ])
        self.assertEqual(first.history_length.tolist(), [0, 0, 2, 3])

    def test_structural_output_never_carries_outcomes_or_predictions(self):
        frame = fixture().assign(correct=1, bkt_probability=0.9, pfa_probability=0.8)
        audit = step12mb.audit_eligibility(frame)
        forbidden = {"correct", "bkt_probability", "pfa_probability"}
        self.assertFalse(forbidden.intersection(audit.columns))

    def test_missing_and_invalid_skill_have_explicit_primary_reasons(self):
        frame = pd.DataFrame([
            dict(student_id=1, interaction_order=1, event_sequence_index=1, skill_id=1),
            dict(student_id=1, interaction_order=2, event_sequence_index=2, skill_id=None),
            dict(student_id=1, interaction_order=3, event_sequence_index=3, skill_id=0),
        ])
        audit = step12mb.audit_eligibility(frame).sort_values("interaction_order")
        self.assertEqual(audit.primary_reason.tolist(), [
            "NO_PRIOR_HISTORY", "MISSING_TARGET_SKILL", "INVALID_SKILL_ID"
        ])

    def test_duplicate_canonical_target_is_rejected(self):
        frame = fixture()
        duplicate = pd.concat([frame, frame.iloc[[0]]], ignore_index=True)
        with self.assertRaisesRegex(step12mb.Step12MBError, "DUPLICATE_CANONICAL_TARGET"):
            step12mb.audit_eligibility(duplicate)


class BalancedSelectionTests(unittest.TestCase):
    def test_round_robin_represents_every_positive_learner_before_round_two(self):
        audit = step12mb.audit_eligibility(fixture())
        subset = step12mb.balanced_round_robin(audit, target_size=3, seed=20260904)
        self.assertEqual(len(subset), 3)
        first_round = subset.loc[subset.selection_round.eq(1)]
        self.assertEqual(set(first_round.student_id), {1, 3})
        self.assertEqual(sorted(subset.groupby("student_id").size().tolist()), [1, 2])
        self.assertNotIn(2, set(subset.student_id))

    def test_selection_is_deterministic_and_uses_only_eligible_rows(self):
        audit = step12mb.audit_eligibility(fixture())
        one = step12mb.balanced_round_robin(audit, target_size=5, seed=20260904)
        two = step12mb.balanced_round_robin(audit.sample(frac=1, random_state=99), target_size=5, seed=20260904)
        self.assertEqual(step12mb.canonical_subset_digest(one), step12mb.canonical_subset_digest(two))
        self.assertTrue(one.eligible.all())
        self.assertEqual(one.subset_order.tolist(), list(range(1, 6)))

    def test_insufficient_pool_fails_closed(self):
        audit = step12mb.audit_eligibility(fixture())
        with self.assertRaisesRegex(step12mb.Step12MBError, "ELIGIBLE_POOL_TOO_SMALL"):
            step12mb.balanced_round_robin(audit, target_size=6, seed=20260904)


if __name__ == "__main__":
    unittest.main()
