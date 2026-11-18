"""Contract tests for the Step 10C supplementary computational closure."""

from __future__ import annotations

import tempfile
import unittest
import zipfile
from pathlib import Path

from research_plan.final_experiments.rq2_step10c import (
    BASELINE_SEEDS,
    SENSITIVITY_WEIGHTS,
    build_priority_sensitivity,
    build_supplementary_baselines,
    build_supervisor_distribution_v2,
    load_frozen_inputs,
    verify_frozen_integrity,
)


ROOT = Path(__file__).resolve().parents[2]


class Step10CContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        verify_frozen_integrity(ROOT)
        cls.inputs = load_frozen_inputs(ROOT)

    def test_supplementary_baselines_follow_frozen_contracts(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            output = Path(temp_dir)
            summary = build_supplementary_baselines(self.inputs, output)

            self.assertEqual(BASELINE_SEEDS, (20260824, 20260825, 20260826, 20260827, 20260828))
            self.assertEqual(summary["B0"]["status"], "EXECUTED_SUPPLEMENTARY")
            self.assertEqual(summary["B2"]["status"], "EXECUTED_SUPPLEMENTARY")
            self.assertEqual(summary["B0"]["path_record_count"], 500)
            self.assertEqual(summary["B2"]["path_record_count"], 100)
            self.assertEqual(summary["B0"]["membership_change_count"], 0)
            self.assertGreaterEqual(summary["B2"]["prerequisite_concepts_added_total"], 0)
            self.assertEqual(summary["B2"]["hard_violation_count_total"], 0)
            self.assertEqual(len((output / "B0_paths.jsonl").read_text(encoding="utf-8").splitlines()), 500)
            self.assertEqual(len((output / "B2_paths.jsonl").read_text(encoding="utf-8").splitlines()), 100)

    def test_priority_sensitivity_preserves_canonical_path_contract(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            output = Path(temp_dir)
            summary = build_priority_sensitivity(self.inputs, output)

            self.assertEqual(SENSITIVITY_WEIGHTS, (0.0, 0.2, 0.35, 0.5, 0.7))
            self.assertTrue(summary["canonical_paths_byte_semantically_equal"])
            self.assertEqual(summary["post_hoc_retuning"], False)
            for weight in SENSITIVITY_WEIGHTS:
                row = summary["by_lambda"][f"{weight:.2f}"]
                self.assertEqual(row["membership_change_count"], 0)
                self.assertEqual(row["path_length_change_count"], 0)
                self.assertEqual(row["hard_violation_change_count"], 0)
            self.assertEqual(len((output / "priority_sensitivity.csv").read_text(encoding="utf-8").splitlines()), 501)

    def test_distribution_v2_is_allowlisted_and_excludes_private_evidence(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            base = Path(temp_dir)
            supervisor = base / "supervisor"
            sensitivity = base / "sensitivity"
            baselines = base / "baselines"
            for directory in (supervisor, sensitivity, baselines):
                directory.mkdir(parents=True)

            required = {
                "SUPERVISOR_CASE_ORIENTED_SUMMARY.md": supervisor,
                "SUPERVISOR_FEEDBACK_COMPLIANCE_MATRIX.md": supervisor,
                "FINAL_EXPERIMENTAL_PROTOCOL_TABLE.md": supervisor,
                "RQ2_KEY_RESULTS_TABLE.md": supervisor,
                "PATH_LENGTH_SEMANTICS_CLARIFICATION.md": supervisor,
                "PRIORITY_SENSITIVITY_REPORT.md": sensitivity,
                "SUPPLEMENTARY_BASELINE_RESULTS.md": baselines,
                "CLAIM_EVIDENCE_MATRIX.md": supervisor,
                "CURRENT_LIMITATIONS.md": supervisor,
                "SUPERVISOR_DECISION_SHEET.md": supervisor,
            }
            for name, directory in required.items():
                (directory / name).write_text(f"# {name}\n", encoding="utf-8")

            distribution = base / "distribution_v2"
            result = build_supervisor_distribution_v2(
                supervisor_dir=supervisor,
                sensitivity_dir=sensitivity,
                baseline_dir=baselines,
                distribution_dir=distribution,
            )
            with zipfile.ZipFile(result["zip_path"]) as archive:
                names = set(archive.namelist())
            self.assertEqual(names, set(required))
            self.assertFalse(any("BLINDING" in name.upper() for name in names))
            self.assertFalse(any("RATING" in name.upper() for name in names))


if __name__ == "__main__":
    unittest.main()
