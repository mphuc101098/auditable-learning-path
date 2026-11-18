from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from research_plan.final_experiments.protocol_gate import ProtocolGateError


class Rq2Step06SensitivityTests(unittest.TestCase):
    def test_authorization_rejects_step05_output_hash_drift(self) -> None:
        from research_plan.final_experiments.rq2_step06_sensitivity import (
            validate_step06_authorization,
        )

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "STEP_06_AUTHORIZATION.json"
            path.write_text(
                json.dumps(
                    {
                        "status": "AUTHORIZED",
                        "authorized_step": "STEP_06",
                        "protocol_version": "rq2-2.0.0-verified-real",
                        "protocol_manifest_sha256": "a" * 64,
                        "step05_authorization_sha256": "b" * 64,
                        "step05_final_run_id": "run-1",
                        "authorization_scope": "RQ2_PRIORITY_PATH_SENSITIVITY_ONLY",
                        "step05_output_hashes": {"x": "wrong"},
                        "expert_package_authorized": False,
                        "rq3_authorized": False,
                    }
                ),
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ProtocolGateError, "STEP 05 output"):
                validate_step06_authorization(
                    path,
                    expected_protocol_version="rq2-2.0.0-verified-real",
                    expected_manifest_sha256="a" * 64,
                    expected_step05_authorization_sha256="b" * 64,
                    expected_step05_run_id="run-1",
                    expected_step05_output_hashes={"x": "c" * 64},
                )

    def test_grid_and_reference_are_exact(self) -> None:
        from research_plan.final_experiments.rq2_step06_sensitivity import (
            REFERENCE_ALPHA,
            SENSITIVITY_GRID,
            validate_grid,
        )

        self.assertEqual(SENSITIVITY_GRID, (0.0, 0.175, 0.35, 0.525, 0.70))
        self.assertEqual(REFERENCE_ALPHA, 0.35)
        validate_grid(SENSITIVITY_GRID, REFERENCE_ALPHA)
        with self.assertRaisesRegex(ProtocolGateError, "BREAK-06-GRID"):
            validate_grid((0.0, 0.35, 0.70), REFERENCE_ALPHA)

    def test_sensitivity_attempt_is_one_shot(self) -> None:
        from research_plan.final_experiments.rq2_step06_sensitivity import (
            begin_step06_attempt,
            finish_step06_attempt,
        )

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            marker = begin_step06_attempt(root, authorization_sha256="a" * 64)
            finish_step06_attempt(marker, status="COMPLETE")
            with self.assertRaisesRegex(ProtocolGateError, "cannot be rerun"):
                begin_step06_attempt(root, authorization_sha256="a" * 64)

    def test_learner_metric_rows_reference_alpha_per_learner(self) -> None:
        from research_plan.final_experiments.rq2_step06_sensitivity import (
            learner_metric_rows,
        )

        raw = [
            {
                "learnerId": "L1",
                "weight": alpha,
                "referenceWeight": 0.35,
                "path": ["A", "B"],
                "spearman": value,
                "jaccard_at_5": 1.0,
                "path_order_stability": 1.0,
                "concept_path_length": 2,
                "need_alignment_at_5": value,
                "prerequisite_coverage": None,
            }
            for alpha, value in ((0.0, 0.8), (0.35, 1.0))
        ]
        rows = learner_metric_rows(raw)
        target = next(
            row
            for row in rows
            if row["alpha"] == 0.0 and row["metric_id"] == "need_alignment_at_5"
        )
        self.assertEqual(target["reference_value"], 1.0)
        self.assertAlmostEqual(target["difference"], -0.2)
        na_row = next(
            row
            for row in rows
            if row["alpha"] == 0.0 and row["metric_id"] == "prerequisite_coverage"
        )
        self.assertEqual(na_row["status"], "NA")

    def test_robustness_rule_is_declared_before_outcomes(self) -> None:
        from research_plan.final_experiments.rq2_step06_sensitivity import robustness_decision

        robust = [
            {
                "alpha": alpha,
                "spearman": 0.95,
                "jaccard_at_5": 0.96,
                "path_order_stability": 0.94,
                "need_alignment_at_5_difference": 0.02,
                "concept_path_length_difference": 0.0,
                "prerequisite_coverage_difference": 0.0,
            }
            for alpha in (0.0, 0.175, 0.525, 0.70)
        ]
        partial = [dict(row, spearman=0.75) for row in robust]
        sensitive = [dict(row, spearman=0.50) for row in robust]
        self.assertEqual(robustness_decision(robust), "ROBUST")
        self.assertEqual(robustness_decision(partial), "PARTIALLY_ROBUST")
        self.assertEqual(robustness_decision(sensitive), "SENSITIVE")


if __name__ == "__main__":
    unittest.main()
