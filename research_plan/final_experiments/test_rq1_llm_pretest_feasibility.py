import unittest

from research_plan.final_experiments import rq1_llm_pretest_feasibility as step12m


class ProjectionContractTests(unittest.TestCase):
    def test_projection_uses_actual_test_prompt_proxy_and_validation_reliability(self):
        validation = {
            "attempted": 100,
            "valid": 99,
            "mean_latency_ms": 1000,
            "input_tokens": 250,
            "output_tokens": 50,
            "prompt_chars_with_usage": 500,
            "failures": {"PROVIDER_HTTP_ERROR": 1},
        }
        projected = step12m.project_model(
            "model-a", validation, test_targets=1000, test_prompt_chars=10_000
        )
        self.assertEqual(projected["projected_base_dispatches"], 1000)
        self.assertEqual(projected["projected_input_tokens"], 5000)
        self.assertEqual(projected["projected_output_tokens"], 500)
        self.assertEqual(projected["projected_first_shot_valid"], 990)
        self.assertEqual(projected["projected_failure_PROVIDER_HTTP_ERROR"], 10)
        self.assertEqual(projected["estimated_cost"], "NOT_COMPUTED")

    def test_combined_projection_sums_workload_without_inventing_cost(self):
        rows = [
            {"projected_base_dispatches": 10, "projected_input_tokens": 100,
             "projected_output_tokens": 20, "projected_total_tokens": 120,
             "projected_serial_seconds": 5, "projected_first_shot_valid": 9},
            {"projected_base_dispatches": 10, "projected_input_tokens": 200,
             "projected_output_tokens": 30, "projected_total_tokens": 230,
             "projected_serial_seconds": 7, "projected_first_shot_valid": 10},
        ]
        combined = step12m.combine_projection("two", rows)
        self.assertEqual(combined["projected_base_dispatches"], 20)
        self.assertEqual(combined["projected_total_tokens"], 350)
        self.assertEqual(combined["projected_serial_seconds"], 12)
        self.assertEqual(combined["estimated_cost"], "NOT_COMPUTED")

    def test_primary_recommendation_uses_only_technical_fields(self):
        rows = [
            {"model": "stable", "validation_reliability": 1.0,
             "schema_failure_rate": 0.0, "identity_exact": True,
             "projected_total_tokens": 500},
            {"model": "unstable-best-auc", "validation_reliability": 0.1,
             "schema_failure_rate": 0.9, "identity_exact": True,
             "projected_total_tokens": 100},
        ]
        selected = step12m.rank_by_technical_criteria(rows)
        self.assertEqual(selected, ["stable", "unstable-best-auc"])


if __name__ == "__main__":
    unittest.main()
