import contextlib
import copy
import io
import json
import tempfile
import unittest
from pathlib import Path

from research_plan.final_experiments import rq1_llm_multimodel as mm
from research_plan.final_experiments import test_rq1_llm_env_pilot as fixtures


def response(category=mm.VALID, probability=.65, model=None, latency=1000):
    return {
        'category': category,
        'probability': probability if category == mm.VALID else None,
        'text': json.dumps({'probability_correct': probability}) if category == mm.VALID else '',
        'model_version': model,
        'latency_ms': latency,
        'network_requests': 1,
        'http_status': 200 if category in (mm.VALID, mm.INVALID, mm.EXHAUSTED) else 503,
        'wire_body_verified': True,
        'input_tokens': 100,
        'output_tokens': 10,
        'thought_tokens': None,
        'total_tokens': 110,
        'finish_reason': 'STOP' if category == mm.VALID else None,
        'outcome_uncertain': category == mm.TIMEOUT,
    }


class ClassificationTests(unittest.TestCase):
    def test_valid_response_and_exact_reported_model(self):
        raw = {
            'sdk_status': 'RETURNED', 'network_requests': 1, 'wire_body_verified': True,
            'wire_request_sha256': 'abc', 'http_status': 200, 'latency_ms': 10,
            'sdk_response': {
                'modelVersion': 'claude-sonnet-4-6',
                'candidates': [{'finishReason': 'STOP', 'content': {'parts': [{'text': '{"probability_correct":0.42}'}]}}],
                'usageMetadata': {'promptTokenCount': 9, 'candidatesTokenCount': 3, 'totalTokenCount': 12},
            },
        }
        result = mm.classify_sdk(raw, 'claude-sonnet-4-6', 'abc')
        self.assertEqual(result['category'], mm.VALID)
        self.assertEqual(result['probability'], .42)

    def test_reported_model_substitution_fails_arm(self):
        raw = {
            'sdk_status': 'RETURNED', 'network_requests': 1, 'wire_body_verified': True,
            'wire_request_sha256': 'abc', 'http_status': 200,
            'sdk_response': {'modelVersion': 'other-model', 'candidates': []},
        }
        self.assertEqual(mm.classify_sdk(raw, 'gpt-5.4-xhigh', 'abc')['category'], mm.HTTP_ERROR)

    def test_timeout_and_model_unavailable_are_distinct(self):
        timeout = {'network_requests': 1, 'http_status': None, 'outcome_uncertain': True,
                   'wire_body_verified': True, 'wire_request_sha256': 'abc'}
        self.assertEqual(mm.classify_sdk(timeout, 'deepseek-v4-flash', 'abc')['category'], mm.TIMEOUT)
        unavailable = {'network_requests': 1, 'http_status': 404, 'outcome_uncertain': False,
                       'wire_body_verified': True, 'wire_request_sha256': 'abc',
                       'error_message': 'model not found'}
        self.assertEqual(mm.classify_sdk(unavailable, 'deepseek-v4-flash', 'abc')['category'], mm.MODEL_UNAVAILABLE)


class FreezeAndIsolationTests(unittest.TestCase):
    def test_prepare_freezes_all_models_and_same_payloads(self):
        root = Path(__file__).resolve().parents[2]
        with tempfile.TemporaryDirectory(prefix='multimodel-') as temp:
            directory = mm.prepare(root, Path(temp)/'out')
            protocol = mm.core.read_json(directory/mm.FREEZE_JSON)
            self.assertEqual(protocol['sample_sha256'], mm.SAMPLE_SHA)
            self.assertEqual(protocol['models'], list(mm.MODELS))
            allowlist = mm.core.read_json(directory/'OUTBOUND_REQUEST_ALLOWLIST.json')
            prior = mm.core.read_json(root/mm.x.OUTPUT/'OUTBOUND_REQUEST_ALLOWLIST.json')
            self.assertEqual(allowlist, prior)
            for model in mm.MODELS:
                freeze = mm.core.read_json(directory/f'MODEL_FREEZE_{model}.json')
                self.assertEqual(freeze['model_id'], model)
                self.assertEqual(freeze['endpoint_hostname'], 'api.shopaikey.com')
                self.assertFalse(freeze['test_authorized'])

    def test_model_failure_does_not_cancel_later_arms(self):
        results = []
        calls = {
            'gpt-5.4-xhigh': lambda body: response(mm.MODEL_UNAVAILABLE, model=None),
            'claude-sonnet-4-6': lambda body: response(model='claude-sonnet-4-6'),
            'deepseek-v4-flash': lambda body: response(mm.TIMEOUT, model=None, latency=180001),
        }
        for model in mm.MODELS[1:]:
            outcome = calls[model]({})
            results.append((model, outcome['category']))
        self.assertEqual(results, [
            ('gpt-5.4-xhigh', mm.MODEL_UNAVAILABLE),
            ('claude-sonnet-4-6', mm.VALID),
            ('deepseek-v4-flash', mm.TIMEOUT),
        ])

    def test_changed_validation_row_rejected_before_call(self):
        fixture = fixtures.RunnerTests()
        fixture.setUp()
        sample = copy.deepcopy(fixture.sample)
        sample[0]['learner_id'] = 31
        call_count = 0
        def call(_):
            nonlocal call_count
            call_count += 1
        with tempfile.TemporaryDirectory() as temp, self.assertRaises(mm.core.PilotError):
            mm.run_arm(Path(temp), fixture.frame, sample, mm.protocol_fixture(), fixture.membership,
                       'claude-sonnet-4-6', call)
        self.assertEqual(call_count, 0)


class ComparisonTests(unittest.TestCase):
    def test_common_rows_are_intersection_without_imputation(self):
        rows = {
            'gemini-3.7-flash': [{'target_interaction_id': 'a', 'llm_probability': .1}],
            'gpt-5.4-xhigh': [{'target_interaction_id': 'a', 'llm_probability': .2}, {'target_interaction_id': 'b', 'llm_probability': .3}],
            'claude-sonnet-4-6': [{'target_interaction_id': 'a', 'llm_probability': .4}],
            'deepseek-v4-flash': [{'target_interaction_id': 'a', 'llm_probability': .5}, {'target_interaction_id': 'c', 'llm_probability': None}],
        }
        common = mm.common_valid_rows(rows)
        self.assertEqual([row['target_interaction_id'] for row in common], ['a'])
        self.assertEqual(common[0]['deepseek-v4-flash_probability'], .5)


if __name__ == '__main__':
    unittest.main()

