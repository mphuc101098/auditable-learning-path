from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from research_plan.final_experiments.protocol_gate import ProtocolGateError


class Rq2FinalAblationTests(unittest.TestCase):
    def test_authorization_rejects_a_manifest_hash_mismatch(self) -> None:
        from research_plan.final_experiments.rq2_final_ablation import (
            validate_step05_authorization,
        )

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            authorization = {
                "status": "AUTHORIZED",
                "authorized_step": "STEP_05",
                "protocol_version": "rq2-2.0.0-verified-real",
                "protocolVersion": "rq2-2.0.0-verified-real",
                "protocol_manifest_sha256": "wrong",
                "protocolManifestSha256": "wrong",
                "authorization_scope": "FINAL_RQ2_ABLATION_AND_PAIRED_COMPARISONS_ONLY",
                "sensitivity_authorized": False,
                "expert_package_authorized": False,
                "rq3_authorized": False,
            }
            path = root / "STEP_05_AUTHORIZATION.json"
            path.write_text(json.dumps(authorization), encoding="utf-8")
            with self.assertRaisesRegex(ProtocolGateError, "manifest SHA"):
                validate_step05_authorization(
                    path,
                    expected_protocol_version="rq2-2.0.0-verified-real",
                    expected_manifest_sha256="a" * 64,
                    expected_bindings={},
                )

    def test_final_attempt_is_one_shot_after_completion(self) -> None:
        from research_plan.final_experiments.rq2_final_ablation import (
            begin_rq2_final_attempt,
            finish_rq2_final_attempt,
        )

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            marker = begin_rq2_final_attempt(
                root,
                protocol_version="rq2-2.0.0-verified-real",
                protocol_manifest_sha256="a" * 64,
                authorization_sha256="b" * 64,
            )
            finish_rq2_final_attempt(marker, status="COMPLETE", details={"learners": 49})
            with self.assertRaisesRegex(ProtocolGateError, "cannot be rerun"):
                begin_rq2_final_attempt(
                    root,
                    protocol_version="rq2-2.0.0-verified-real",
                    protocol_manifest_sha256="a" * 64,
                    authorization_sha256="b" * 64,
                )

    def test_case_selection_is_deterministic_and_ignores_method_results(self) -> None:
        from research_plan.final_experiments.rq2_final_ablation import select_case_studies

        learners = [
            {
                "learnerId": f"L{index:02d}",
                "states": {
                    f"C{concept:02d}": "gap" if concept <= index else "strong"
                    for concept in range(1, 9)
                },
            }
            for index in range(1, 9)
        ]
        first = select_case_studies(learners)
        second = select_case_studies(list(reversed(learners)))
        self.assertEqual(first, second)
        self.assertEqual(len(first), 4)
        self.assertEqual(len({row["learner_id"] for row in first}), 4)
        self.assertTrue(all("method" not in row for row in first))

    def test_metric_export_keeps_explicit_na_rows_and_metric_types(self) -> None:
        from research_plan.final_experiments.rq2_final_ablation import flatten_metric_records

        rows = flatten_metric_records(
            [
                {
                    "learnerId": "L01",
                    "method": "PROPOSED",
                    "metrics": {
                        "need_alignment_at_5": 0.75,
                        "prerequisite_coverage": None,
                        "concept_path_length": 4,
                    },
                }
            ]
        )
        self.assertEqual(len(rows), 3)
        by_metric = {row["metric_id"]: row for row in rows}
        self.assertEqual(by_metric["need_alignment_at_5"]["metric_type"], "variable comparative metric")
        self.assertEqual(by_metric["concept_path_length"]["metric_type"], "structural/invariant check")
        self.assertEqual(by_metric["prerequisite_coverage"]["status"], "NA")
        self.assertEqual(by_metric["prerequisite_coverage"]["method"], "P")

    def test_contribution_decision_does_not_turn_null_results_into_support(self) -> None:
        from research_plan.final_experiments.rq2_final_ablation import contribution_decision

        null_rows = [
            {
                "comparison": "B1_vs_B3",
                "comparisonScope": "primary",
                "metric": "need_alignment_at_5",
                "meanDifference": -0.1,
                "bootstrapCi95Low": -0.3,
                "bootstrapCi95High": 0.1,
                "holmAdjustedP": 0.2,
                "status": "OK",
            }
        ]
        self.assertEqual(contribution_decision(null_rows, "B1_vs_B3"), "NOT SUPPORTED")

    def test_contribution_decision_accepts_only_adjusted_favorable_evidence(self) -> None:
        from research_plan.final_experiments.rq2_final_ablation import contribution_decision

        supported_rows = [
            {
                "comparison": "B3_vs_PROPOSED",
                "comparisonScope": "primary",
                "metric": "need_alignment_at_5",
                "meanDifference": -0.2,
                "bootstrapCi95Low": -0.3,
                "bootstrapCi95High": -0.1,
                "holmAdjustedP": 0.01,
                "status": "OK",
            }
        ]
        self.assertEqual(contribution_decision(supported_rows, "B3_vs_PROPOSED"), "SUPPORTED")


if __name__ == "__main__":
    unittest.main()
