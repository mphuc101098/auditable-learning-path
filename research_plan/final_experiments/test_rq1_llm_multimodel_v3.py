import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

from research_plan.final_experiments import rq1_llm_multimodel_v3 as v3


class V3ContractTests(unittest.TestCase):
    def test_revised_matrix_replaces_xhigh_with_distinct_gpt54(self):
        self.assertEqual(v3.MODELS_V3, (
            'gemini-3.7-flash', 'gpt-5.4',
            'claude-sonnet-4-6', 'deepseek-v4-flash'))
        self.assertNotIn('gpt-5.4-xhigh', v3.MODELS_V3)

    def test_chat_body_uses_gpt54_without_alias_fields(self):
        body = v3.chat_body_v3('gpt-5.4', 'system', 'user')
        self.assertEqual(body['model'], 'gpt-5.4')
        self.assertEqual(body['max_tokens'], 2048)
        self.assertNotIn('reasoning_effort', body)

    def test_parser_v2_is_applied_model_agnostically(self):
        result = {'category': v3.base.INVALID, 'text':
                  '```json\n{"probability_correct":0.61}\n```',
                  'reported_model': 'gpt-5.4', 'requested_model': 'gpt-5.4'}
        parsed = v3.apply_parser_v2(result)
        self.assertEqual(parsed['category'], v3.base.VALID)
        self.assertEqual(parsed['probability'], .61)
        self.assertEqual(parsed['normalization'], v3.normalization.FENCE)

    def test_gate_passes_only_with_three_reused_and_new_gpt_pass(self):
        reused = {model: {'category': v3.base.VALID} for model in v3.REUSED_CASE1_MODELS}
        self.assertEqual(v3.recompute_gate(reused, {'category': v3.base.VALID}), 'PASS')
        self.assertEqual(v3.recompute_gate(reused, {'category': v3.base.INVALID}), 'BLOCKED')

    def test_new_gpt_cache_does_not_reuse_xhigh_cache_key(self):
        gpt = v3.chat_body_v3('gpt-5.4', 's', 'u')
        xhigh = dict(gpt, model='gpt-5.4-xhigh')
        self.assertNotEqual(v3.base.cache_key('gpt-5.4', gpt),
                            v3.base.cache_key('gpt-5.4-xhigh', xhigh))

    def test_failed_new_gpt_gate_opens_no_later_cases(self):
        with tempfile.TemporaryDirectory() as temp:
            call = Mock(return_value={'category': v3.base.INVALID, 'probability': None})
            outcome = v3.run_new_gpt_gate(
                Path(temp), {'case_id': 'CASE_001', 'system': 's', 'user': 'u'}, call)
        self.assertEqual(outcome['gate_status'], 'BLOCKED')
        self.assertEqual(call.call_count, 1)


if __name__ == '__main__':
    unittest.main()
