"""Offline tests for the frozen 951-case continuation. No external calls."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from research_plan.final_experiments import rq1_llm_heldout_balanced as base
from research_plan.final_experiments import rq1_gemini_transport_recovery as prior
from research_plan.final_experiments import rq1_gemini_recovery_completion as step


class CompletionTests(unittest.TestCase):
    def auth(self):
        return dict(HUMAN_CAPACITY_RESTORED='YES', confirmation_id='human-01',
                    continuation_set_sha256=step.CASE_SHA, statement='explicit human confirmation',
                    recorded_at='2026-09-05T06:00:00Z', maximum_new_dispatches=951)

    def fixtures(self, count=5):
        cases = [dict(case_id=f'CASE_{i:04d}', user='historical evidence') for i in range(1, count+1)]
        rows = [dict(case_id=c['case_id'], original_request_sha256=base.digest(base.chat_body(prior.MODEL, base.SYSTEM_PROMPT, c['user']))) for c in cases]
        originals = {c['case_id']: dict(category=base.RATE_LIMIT, http_status=429, probability=None) for c in cases}
        return cases, rows, originals

    def test_explicit_capacity_required(self):
        step.require_capacity(self.auth(), {})
        for value in ['NO', None, True]:
            with self.assertRaises(RuntimeError):
                step.require_capacity(dict(self.auth(), HUMAN_CAPACITY_RESTORED=value), {})

    def test_pause_requires_new_confirmation(self):
        previous = dict(status='PAUSED_INFRASTRUCTURE', confirmation_id='human-01')
        with self.assertRaises(RuntimeError):
            step.require_capacity(self.auth(), previous)
        step.require_capacity(dict(self.auth(), confirmation_id='human-02'), previous)

    def test_wrong_scope_rejected(self):
        with self.assertRaises(RuntimeError):
            step.require_capacity(dict(self.auth(), continuation_set_sha256='wrong'), {})

    def test_mixed_infrastructure_streak(self):
        streak = 0
        for row in [dict(category=base.HTTP_ERROR, http_status=502), dict(category=base.RATE_LIMIT, http_status=429), dict(category=base.HTTP_ERROR, http_status=524)]:
            streak, reason = step.advance_safety(row, streak)
        self.assertEqual(streak, 3)
        self.assertEqual(reason, 'THREE_CONSECUTIVE_INFRASTRUCTURE_FAILURES')

    def test_success_resets_streak_and_semantic_not_repaired(self):
        for category in (base.VALID, base.INVALID):
            streak, reason = step.advance_safety(dict(category=category), 2)
            self.assertEqual((streak, reason), (0, None))

    def test_billing_and_identity_stop_immediately(self):
        for row in [dict(category=base.HTTP_ERROR, infrastructure_signal='POOL_OR_BILLING_UNAVAILABLE'), dict(category=base.CREDENTIAL), dict(category=base.IDENTITY_MISMATCH)]:
            self.assertIsNotNone(step.advance_safety(row, 0)[1])

    def run_fixture(self, output, provider, originals=None):
        cases, rows, default_originals = self.fixtures()
        return step.run_sequence(output, cases, rows, originals or default_originals, self.auth(), provider)

    def test_manifest_precedes_external_call_and_stops_at_three(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp)
            sequence = iter([dict(category=base.HTTP_ERROR, http_status=502), dict(category=base.RATE_LIMIT, http_status=429), dict(category=base.HTTP_ERROR, http_status=524)])
            def call(body):
                manifest = base.read_json(output / step.MANIFEST)
                self.assertEqual(manifest['HUMAN_CAPACITY_RESTORED'], 'YES')
                self.assertEqual(manifest['capacity_confirmation_status'], 'RECEIVED')
                self.assertEqual(manifest['continuation_set_sha256'], step.CASE_SHA)
                return next(sequence)
            provider = Mock(side_effect=call)
            result = self.run_fixture(output, provider)
            self.assertEqual(result['status'], 'PAUSED_INFRASTRUCTURE')
            self.assertEqual(provider.call_count, 3)
            self.assertEqual(len(list((output / 'cache').rglob('*.dispatch.json'))), 3)

    def test_prior_valid_never_dispatched(self):
        with tempfile.TemporaryDirectory() as tmp:
            _, _, originals = self.fixtures()
            originals['CASE_0001'] = dict(category=base.VALID, probability=.5)
            provider = Mock()
            with self.assertRaises(RuntimeError):
                self.run_fixture(Path(tmp), provider, originals)
            provider.assert_not_called()

    def test_existing_failure_receipt_never_retried(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp)
            cases, _, _ = self.fixtures()
            body = base.chat_body(prior.MODEL, base.SYSTEM_PROMPT, cases[0]['user'])
            prior.dispatch_once(output / 'cache', 'CASE_0001', body, Mock(return_value=dict(category=base.HTTP_ERROR)))
            provider = Mock(return_value=dict(category=base.VALID, probability=.5))
            result = self.run_fixture(output, provider)
            self.assertEqual(provider.call_count, 4)
            self.assertEqual(result['continuation_attempted'], 5)

    def test_request_hash_mismatch_rejected(self):
        cases, rows, originals = self.fixtures()
        rows[0]['original_request_sha256'] = 'wrong'
        with tempfile.TemporaryDirectory() as tmp:
            provider = Mock()
            with self.assertRaises(RuntimeError):
                step.run_sequence(Path(tmp), cases, rows, originals, self.auth(), provider)
            provider.assert_not_called()


if __name__ == '__main__':
    unittest.main()
