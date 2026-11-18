"""Offline safety tests. No external API calls."""
import tempfile
import unittest
import io
import json
import urllib.error
from pathlib import Path
from unittest.mock import Mock, patch

from research_plan.final_experiments import rq1_llm_heldout_balanced as base
from research_plan.final_experiments import rq1_gemini_transport_recovery as recovery


class RecoveryTests(unittest.TestCase):
    def body(self):
        return base.chat_body(recovery.MODEL, base.SYSTEM_PROMPT, "Historical interactions:\n1. skill=S01, correct=1\n\nTarget skill:\nS01")

    def test_eligibility_is_only_http_infrastructure(self):
        for category, status in [(base.RATE_LIMIT, 429), (base.HTTP_ERROR, 524)]:
            self.assertEqual(recovery.eligibility(dict(category=category, http_status=status, probability=None, text=""))[0], "ELIGIBLE")
        for category, status in [(base.CREDENTIAL, 403), (base.HTTP_ERROR, 200), (base.INVALID, 200)]:
            self.assertNotEqual(recovery.eligibility(dict(category=category, http_status=status, probability=None))[0], "ELIGIBLE")

    def test_semantic_response_and_valid_cases_never_eligible(self):
        for row in [dict(category=base.VALID, probability=.5), dict(category=base.RATE_LIMIT, http_status=429, text='{"probability_correct":0.5}')]:
            self.assertNotEqual(recovery.eligibility(row)[0], "ELIGIBLE")

    def test_outcome_cannot_affect_eligibility(self):
        a = dict(category=base.RATE_LIMIT, http_status=429, probability=None)
        self.assertEqual(recovery.eligibility(a), recovery.eligibility(dict(a, actual=1, bkt_probability=.99)))

    def test_dispatch_once_and_failure_no_retry(self):
        with tempfile.TemporaryDirectory() as tmp:
            call = Mock(return_value=dict(category=base.RATE_LIMIT, probability=None))
            for _ in range(2):
                recovery.dispatch_once(Path(tmp), "CASE_0001", self.body(), call)
            self.assertEqual(call.call_count, 1)
            self.assertEqual(len(list(Path(tmp).rglob('*.dispatch.json'))), 1)

    def test_orphan_receipt_never_replayed(self):
        with tempfile.TemporaryDirectory() as tmp:
            paths = recovery.paths(Path(tmp), "CASE_0001")
            base.write_json_atomic(paths['receipt'], dict(request_sha256=base.digest(self.body())))
            call = Mock()
            result = recovery.dispatch_once(Path(tmp), "CASE_0001", self.body(), call)
            call.assert_not_called()
            self.assertEqual(result['category'], base.TIMEOUT)

    def test_changed_body_on_resume_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            recovery.dispatch_once(Path(tmp), "CASE_0001", self.body(), Mock(return_value=dict(category=base.VALID, probability=.3)))
            changed = dict(self.body(), max_tokens=10)
            with self.assertRaises(RuntimeError):
                recovery.dispatch_once(Path(tmp), "CASE_0001", changed, Mock())

    def test_exception_after_reservation_is_terminal(self):
        with tempfile.TemporaryDirectory() as tmp:
            call = Mock(side_effect=TimeoutError())
            result = recovery.dispatch_once(Path(tmp), "CASE_0001", self.body(), call)
            self.assertEqual(result['category'], base.TIMEOUT)
            recovery.dispatch_once(Path(tmp), "CASE_0001", self.body(), call)
            self.assertEqual(call.call_count, 1)

    def test_original_valid_always_wins(self):
        self.assertEqual(recovery.eventual(dict(category=base.VALID, probability=.2), dict(category=base.VALID, probability=.8)), (.2, "ORIGINAL_FIRST_SHOT"))
        self.assertEqual(recovery.eventual(dict(category=base.RATE_LIMIT), dict(category=base.VALID, probability=.8)), (.8, "RECOVERY_VALID"))
        self.assertEqual(recovery.eventual(dict(category=base.RATE_LIMIT), None), (None, "MISSING"))

    def test_fail_safe(self):
        self.assertEqual(recovery.stop_reason(dict(category=base.RATE_LIMIT), 2), None)
        self.assertIsNotNone(recovery.stop_reason(dict(category=base.RATE_LIMIT), 3))
        for row in [dict(category=base.CREDENTIAL), dict(category=base.HTTP_ERROR, infrastructure_signal="POOL_OR_BILLING_UNAVAILABLE"), dict(category=base.IDENTITY_MISMATCH)]:
            self.assertIsNotNone(recovery.stop_reason(row, 0))

    def test_billing_detector(self):
        for message in ['insufficient balance', 'credential pool unavailable', 'quota exhausted', 'billing required', 'no available channel', 'POOL EXHAUSTED']:
            self.assertTrue(recovery.has_billing_signal(message))
        self.assertFalse(recovery.has_billing_signal('{"probability_correct":0.3}'))

    def test_redaction(self):
        clean = recovery.sanitize('key=very-secret-value Authorization: Bearer sk-testsecretvalue', 'very-secret-value')
        self.assertNotIn('very-secret-value', clean)
        self.assertNotIn('sk-testsecretvalue', clean)

    def test_exclusive_lock(self):
        with tempfile.TemporaryDirectory() as tmp:
            lock = Path(tmp) / 'run.lock'
            with recovery.run_lock(lock):
                with self.assertRaises(RuntimeError):
                    with recovery.run_lock(lock):
                        self.fail('second runner acquired lock')
            self.assertFalse(lock.exists())

    def test_request_configuration_unchanged(self):
        self.assertEqual(set(self.body()), {'model', 'messages', 'max_tokens', 'temperature', 'top_p', 'stream'})
        self.assertEqual(self.body()['max_tokens'], 2048)
        self.assertEqual(self.body()['model'], 'gemini-3.7-flash')

    def execute_fixture(self, tmp, responses, *, restored=False):
        cases = [dict(case_id=f'CASE_{i:04d}', user=self.body()['messages'][1]['content']) for i in range(1, 6)]
        originals = {c['case_id']: dict(category=base.RATE_LIMIT, http_status=429) for c in cases}
        rows = [dict(case_id=c['case_id'], eligibility='ELIGIBLE', original_request_sha256=base.digest(self.body())) for c in cases]
        with patch.object(recovery, 'OUTPUT', Path(tmp)), patch.object(base.transport, 'read_configuration', return_value=({'endpoint': base.ENDPOINT}, 'fake-local-key')), patch.object(recovery, 'provider_call', side_effect=responses) as call:
            progress = recovery.execute(cases, originals, rows, {'freeze_sha256': 'test'}, restored)
            return progress, call.call_count

    def test_execution_stops_after_third_rate_limit(self):
        with tempfile.TemporaryDirectory() as tmp:
            progress, calls = self.execute_fixture(tmp, [dict(category=base.RATE_LIMIT)] * 3)
            self.assertEqual(calls, 3)
            self.assertEqual(progress['status'], 'PAUSED_INFRASTRUCTURE')
            with self.assertRaisesRegex(RuntimeError, 'CAPACITY_RESTORATION'):
                self.execute_fixture(tmp, [])

    def test_resume_only_never_dispatched(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.execute_fixture(tmp, [dict(category=base.RATE_LIMIT)] * 3)
            _, calls = self.execute_fixture(tmp, [dict(category=base.VALID, probability=.5)] * 2, restored=True)
            self.assertEqual(calls, 2)
            self.assertEqual(len(list(Path(tmp).rglob('*.dispatch.json'))), 5)

    def test_billing_stops_immediately_and_persists(self):
        with tempfile.TemporaryDirectory() as tmp:
            progress, calls = self.execute_fixture(tmp, [dict(category=base.HTTP_ERROR, infrastructure_signal='POOL_OR_BILLING_UNAVAILABLE')])
            self.assertEqual(calls, 1)
            self.assertEqual(progress['status'], 'PAUSED_INFRASTRUCTURE')
            terminal = base.read_json(next(Path(tmp).rglob('*.result.json')))
            self.assertEqual(terminal['category'], base.HTTP_ERROR)

    def test_http_error_body_preserved_and_redacted(self):
        raw = json.dumps({'error': {'message': 'insufficient balance: fake-secret-key'}}).encode()
        error = urllib.error.HTTPError(base.ENDPOINT, 402, 'Payment required', {}, io.BytesIO(raw))
        with patch.object(recovery.urllib.request, 'build_opener') as build:
            build.return_value.open.side_effect = error
            result = recovery.provider_call(self.body(), 'fake-secret-key')
        self.assertEqual(result['infrastructure_signal'], 'POOL_OR_BILLING_UNAVAILABLE')
        self.assertIn('[REDACTED]', result['raw_http_body_redacted'])
        self.assertNotIn('fake-secret-key', json.dumps(result))

    def test_http_success_and_timeout_transport(self):
        response = Mock()
        response.status = 200
        response.read.return_value = json.dumps({'model': recovery.MODEL, 'choices': [{'message': {'content': '{"probability_correct":0.5}'}, 'finish_reason': 'stop'}], 'usage': {'prompt_tokens': 10, 'completion_tokens': 8, 'total_tokens': 18}}).encode()
        context = Mock()
        context.__enter__ = Mock(return_value=response)
        context.__exit__ = Mock(return_value=False)
        with patch.object(recovery.urllib.request, 'build_opener') as build:
            build.return_value.open.return_value = context
            result = recovery.provider_call(self.body(), 'fake-secret-key')
            self.assertEqual(result['category'], base.VALID)
            self.assertEqual(result['total_tokens'], 18)
            self.assertEqual(build.return_value.open.call_args.kwargs['timeout'], 180)
            build.return_value.open.side_effect = TimeoutError()
            result = recovery.provider_call(self.body(), 'fake-secret-key')
            self.assertEqual(result['category'], base.TIMEOUT)

    def test_invalid_http200_body_is_not_semantically_repaired(self):
        response = Mock(status=200)
        response.read.return_value = b'<html>gateway error</html>'
        context = Mock()
        context.__enter__ = Mock(return_value=response)
        context.__exit__ = Mock(return_value=False)
        with patch.object(recovery.urllib.request, 'build_opener') as build:
            build.return_value.open.return_value = context
            result = recovery.provider_call(self.body(), 'fake-secret-key')
        self.assertEqual(result['category'], base.HTTP_ERROR)
        self.assertIsNone(result['probability'])

    def test_changed_case_cache_and_unauthorized_case_rejected(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(recovery, 'OUTPUT', Path(tmp)):
            recovery.dispatch_once(Path(tmp) / 'cache', 'CASE_0001', self.body(), Mock(return_value=dict(category=base.VALID, probability=.5)))
            with self.assertRaisesRegex(RuntimeError, 'UNAUTHORIZED_RECOVERY_CACHE'):
                recovery.cached_results([])
            with self.assertRaisesRegex(RuntimeError, 'RECOVERY_RECEIPT_HASH_CHANGED'):
                recovery.cached_results([dict(case_id='CASE_0001', eligibility='ELIGIBLE', original_request_sha256='wrong')])


if __name__ == '__main__':
    unittest.main()
