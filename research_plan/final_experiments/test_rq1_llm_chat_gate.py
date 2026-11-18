import copy
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path
from unittest.mock import Mock

from research_plan.final_experiments import rq1_llm_chat_gate as gate


class ContractTests(unittest.TestCase):
    def test_chat_body_uses_documented_fields_only(self):
        body = gate.chat_body('gpt-5.4-xhigh', 'system', 'user')
        self.assertEqual(body, {
            'model': 'gpt-5.4-xhigh',
            'messages': [
                {'role': 'system', 'content': 'system'},
                {'role': 'user', 'content': 'user'},
            ],
            'max_tokens': 2048,
            'temperature': 0,
            'top_p': 1,
            'stream': False,
        })
        self.assertNotIn('max_output_tokens', body)

    def test_strict_response_parser(self):
        good = {'choices': [{'message': {'content': '{"probability_correct":0.7}'}, 'finish_reason': 'stop'}],
                'usage': {'prompt_tokens': 9, 'completion_tokens': 3, 'total_tokens': 12},
                'model': 'gpt-5.4-xhigh'}
        result = gate.classify_response(good, 200, 'gpt-5.4-xhigh')
        self.assertEqual(result['category'], gate.VALID)
        self.assertEqual(result['probability'], .7)
        for invalid in ('not json', '{}', '{"probability_correct":true}', '{"probability_correct":1.1}'):
            bad = copy.deepcopy(good)
            bad['choices'][0]['message']['content'] = invalid
            self.assertEqual(gate.classify_response(bad, 200, 'gpt-5.4-xhigh')['category'], gate.INVALID)

    def test_reported_model_substitution_rejected(self):
        raw = {'choices': [{'message': {'content': '{"probability_correct":0.7}'}, 'finish_reason': 'stop'}],
               'model': 'replacement'}
        self.assertEqual(gate.classify_response(raw, 200, 'gpt-5.4-xhigh')['category'], gate.HTTP_ERROR)

    def test_missing_usage_is_not_inferred_as_zero(self):
        raw = {'choices': [{'message': {'content': '{"probability_correct":0.7}'}, 'finish_reason': 'stop'}]}
        result = gate.classify_response(raw, 200, 'gpt-5.4-xhigh')
        self.assertIsNone(result['input_tokens'])
        self.assertIsNone(result['output_tokens'])
        self.assertIsNone(result['total_tokens'])

    def test_outbound_message_contains_only_allowed_evidence(self):
        payload = {'history': [{'skill_id': 17, 'outcome': 1, 'sequence_order': 900}],
                   'target_skill_id': 21}
        message = gate.build_user_message(payload)
        self.assertEqual(message, 'Historical interactions:\n1. skill=S17, correct=1\n\nTarget skill:\nS21')
        self.assertNotIn('900', message)

    def test_legacy_env_key_is_reused_without_export(self):
        with tempfile.TemporaryDirectory() as temp, patch.dict('os.environ', {
                'GEMINI_API_KEY': 'secret-test-value',
                'GEMINI_BASE_URL': 'https://api.shopaikey.com'}, clear=True):
            public, key = gate.read_configuration(Path(temp))
        self.assertEqual(key, 'secret-test-value')
        self.assertEqual(public['credential_variable'], 'GEMINI_API_KEY')
        self.assertNotIn('secret-test-value', repr(public))


class CacheAndGateTests(unittest.TestCase):
    def test_cache_hit_never_dispatches(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            body = gate.chat_body('gpt-5.4-xhigh', 's', 'u')
            call = Mock(return_value={'category': gate.VALID, 'probability': .4})
            first = gate.dispatch_once(root, 'CASE_001', 'gpt-5.4-xhigh', body, call)
            second = gate.dispatch_once(root, 'CASE_001', 'gpt-5.4-xhigh', body, call)
            self.assertEqual(call.call_count, 1)
            self.assertEqual(first, second)
            self.assertTrue(second['cache_hit'])

    def test_gate_blocks_cases_2_to_100_if_any_case1_fails(self):
        models = gate.MODELS
        calls = {model: Mock(return_value={'category': gate.VALID, 'probability': .5}) for model in models}
        calls['claude-sonnet-4-6'] = Mock(return_value={'category': gate.HTTP_ERROR, 'probability': None})
        with tempfile.TemporaryDirectory() as temp:
            result = gate.run_cases(Path(temp), [{'case_id': 'CASE_001', 'system': 's', 'user': 'u'},
                                                  {'case_id': 'CASE_002', 'system': 's', 'user': 'u'}], calls)
        self.assertEqual(result['gate_status'], 'BLOCKED')
        self.assertEqual(sum(call.call_count for call in calls.values()), 4)

    def test_all_valid_case1_opens_remaining_cases_and_reuses_cache(self):
        calls = {model: Mock(return_value={'category': gate.VALID, 'probability': .5}) for model in gate.MODELS}
        cases = [{'case_id': f'CASE_{index:03d}', 'system': 's', 'user': f'u{index}'} for index in range(1, 4)]
        with tempfile.TemporaryDirectory() as temp:
            result = gate.run_cases(Path(temp), cases, calls)
        self.assertEqual(result['gate_status'], 'PASS')
        self.assertEqual(sum(call.call_count for call in calls.values()), 12)

    def test_cache_key_binds_transport_and_generation_config(self):
        body = gate.chat_body('deepseek-v4-flash', 's', 'u')
        key = gate.cache_key('deepseek-v4-flash', body)
        changed = copy.deepcopy(body)
        changed['max_tokens'] = 1024
        self.assertNotEqual(key, gate.cache_key('deepseek-v4-flash', changed))


if __name__ == '__main__':
    unittest.main()
