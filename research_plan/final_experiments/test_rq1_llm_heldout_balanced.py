from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

import numpy as np
import pandas as pd

from research_plan.final_experiments import rq1_llm_heldout_balanced as heldout


class PayloadContractTests(unittest.TestCase):
    def test_target_and_future_rows_are_excluded_from_history(self) -> None:
        learner = pd.DataFrame(
            [
                dict(student_id=7, interaction_order=1, event_sequence_index=1, skill_id=10, correct=1),
                dict(student_id=7, interaction_order=2, event_sequence_index=1, skill_id=11, correct=1),
                dict(student_id=7, interaction_order=3, event_sequence_index=2, skill_id=12, correct=0),
                dict(student_id=7, interaction_order=4, event_sequence_index=3, skill_id=13, correct=1),
            ]
        )
        payload = heldout.build_target_payload(
            learner,
            target_event_sequence=2,
            target_skill_id=12,
        )
        self.assertEqual(payload["target_skill_id"], 12)
        self.assertEqual(
            payload["history"],
            [
                {"skill_id": 10, "outcome": 1, "sequence_order": 1},
                {"skill_id": 11, "outcome": 1, "sequence_order": 2},
            ],
        )
        message = heldout.build_user_message(payload)
        self.assertNotIn("student", message.lower())
        self.assertNotIn("outcome=0", message)

    def test_payload_allowlist_rejects_local_or_ground_truth_fields(self) -> None:
        payload = {
            "history": [{"skill_id": 1, "outcome": 1, "sequence_order": 1}],
            "target_skill_id": 2,
            "local_learner_id": 99,
        }
        with self.assertRaisesRegex(heldout.Step12MCError, "OUTBOUND_INPUT_ALLOWLIST"):
            heldout.build_user_message(payload)


class OneShotCacheTests(unittest.TestCase):
    def test_cached_pair_is_never_dispatched_twice(self) -> None:
        body = heldout.chat_body("claude-sonnet-4-6", "system", "user")
        call = Mock(
            return_value={
                "category": heldout.VALID,
                "probability": 0.7,
                "reported_model": "claude-sonnet-4-6",
            }
        )
        with tempfile.TemporaryDirectory() as temp:
            first = heldout.dispatch_once(Path(temp), "CASE_0001", body, call)
            second = heldout.dispatch_once(Path(temp), "CASE_0001", body, call)
        self.assertEqual(first["category"], heldout.VALID)
        self.assertTrue(second["cache_hit"])
        self.assertEqual(call.call_count, 1)

    def test_orphaned_dispatch_receipt_is_terminal_and_not_replayed(self) -> None:
        body = heldout.chat_body("claude-sonnet-4-6", "system", "user")
        with tempfile.TemporaryDirectory() as temp:
            cache = Path(temp)
            paths = heldout.cache_paths(cache, "CASE_0001", body)
            paths["receipt"].parent.mkdir(parents=True)
            heldout.write_json_atomic(
                paths["receipt"],
                {"request_sha256": heldout.digest(body), "reserved_at": "before-crash"},
            )
            call = Mock()
            result = heldout.dispatch_once(cache, "CASE_0001", body, call)
            self.assertTrue(paths["result"].exists())
        self.assertEqual(result["category"], heldout.TIMEOUT)
        self.assertEqual(call.call_count, 0)


class ResponseAndOrderingTests(unittest.TestCase):
    def test_model_identity_mismatch_is_terminal(self) -> None:
        normalized = heldout.normalize_provider_result(
            {
                "category": heldout.HTTP_ERROR,
                "reported_model": "other-model",
                "requested_model": "claude-sonnet-4-6",
                "technical_detail": "REPORTED_MODEL_SUBSTITUTION_REJECTED",
                "text": '{"probability_correct":0.5}',
            },
            requested_model="claude-sonnet-4-6",
        )
        self.assertEqual(normalized["category"], heldout.IDENTITY_MISMATCH)
        self.assertIsNone(normalized["probability"])

    def test_execution_plan_is_claude_then_gemini_and_never_other_models(self) -> None:
        cases = [{"case_id": "CASE_0001"}, {"case_id": "CASE_0002"}]
        plan = heldout.execution_plan(cases)
        self.assertEqual(
            [(row["model"], row["case_id"]) for row in plan],
            [
                ("claude-sonnet-4-6", "CASE_0001"),
                ("claude-sonnet-4-6", "CASE_0002"),
                ("gemini-3.7-flash", "CASE_0001"),
                ("gemini-3.7-flash", "CASE_0002"),
            ],
        )
        self.assertLessEqual(len(plan), heldout.MAX_LOGICAL_DISPATCHES)


class StatisticalContractTests(unittest.TestCase):
    def test_primary_bootstrap_uses_positive_llm_better_orientation_and_five_holm_tests(self) -> None:
        frame = pd.DataFrame(
            {
                "student_id": np.repeat(np.arange(1, 7), 4),
                "actual": np.tile([0, 1, 0, 1], 6),
                "bkt_probability": np.full(24, 0.5),
                "llm_probability": np.tile([0.1, 0.9, 0.2, 0.8], 6),
            }
        )
        metrics, bootstrap = heldout.paired_analysis(
            frame,
            model_name="claude-sonnet-4-6",
            replicates=50,
            seed=20260818,
            adjust_holm=True,
        )
        self.assertEqual(set(metrics["metric"]), set(heldout.METRICS))
        self.assertEqual(set(bootstrap["metric"]), set(heldout.METRICS))
        self.assertTrue((bootstrap["difference"] > 0).all())
        self.assertTrue(bootstrap["holm_adjusted_p"].notna().all())
        self.assertEqual(set(bootstrap["holm_family_size"]), {5})


if __name__ == "__main__":
    unittest.main()
