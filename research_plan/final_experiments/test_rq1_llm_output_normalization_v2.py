import unittest

from research_plan.final_experiments import rq1_llm_output_normalization_v2 as v2


class OutputNormalizationV2Tests(unittest.TestCase):
    def test_accepts_bare_strict_json(self):
        result = v2.parse_probability_v2('{"probability_correct":0.57}')
        self.assertEqual(result, {
            'status': v2.VALID,
            'probability': 0.57,
            'normalization': v2.NONE,
        })

    def test_accepts_exact_single_json_fence(self):
        result = v2.parse_probability_v2(
            '```json\n{"probability_correct": 0.88}\n```')
        self.assertEqual(result['status'], v2.VALID)
        self.assertEqual(result['probability'], 0.88)
        self.assertEqual(result['normalization'], v2.FENCE)

    def test_accepts_exact_single_unlabelled_fence(self):
        result = v2.parse_probability_v2(
            '```\n{"probability_correct": 0.78}\n```')
        self.assertEqual(result['status'], v2.VALID)
        self.assertEqual(result['normalization'], v2.FENCE)

    def test_rejects_prose_before_or_after_fence(self):
        for text in (
            'answer:\n```json\n{"probability_correct":0.5}\n```',
            '```json\n{"probability_correct":0.5}\n```\nthanks',
        ):
            self.assertEqual(v2.parse_probability_v2(text)['status'], v2.INVALID)

    def test_rejects_multiple_objects_and_nested_fences(self):
        for text in (
            '{"probability_correct":0.5}{"probability_correct":0.6}',
            '```json\n```\n{"probability_correct":0.5}\n```\n```',
        ):
            self.assertEqual(v2.parse_probability_v2(text)['status'], v2.INVALID)

    def test_rejects_semantic_numeric_recovery(self):
        for text in ('probability=0.5', '50%', '1/2', '{"probability_correct":"0.5"}'):
            self.assertEqual(v2.parse_probability_v2(text)['status'], v2.INVALID)

    def test_rejects_extra_duplicate_boolean_and_out_of_range_fields(self):
        for text in (
            '{"probability_correct":0.5,"reason":"x"}',
            '{"probability_correct":0.5,"probability_correct":0.6}',
            '{"probability_correct":true}',
            '{"probability_correct":1.1}',
        ):
            self.assertEqual(v2.parse_probability_v2(text)['status'], v2.INVALID)

    def test_language_label_is_exact_and_model_agnostic(self):
        for text in (
            '```JSON\n{"probability_correct":0.5}\n```',
            '``` json\n{"probability_correct":0.5}\n```',
            '```javascript\n{"probability_correct":0.5}\n```',
        ):
            self.assertEqual(v2.parse_probability_v2(text)['status'], v2.INVALID)


if __name__ == '__main__':
    unittest.main()
