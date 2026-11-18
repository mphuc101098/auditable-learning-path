from __future__ import annotations

import tempfile
import unittest
import json
from pathlib import Path

import pandas as pd

from research_plan.final_experiments.protocol_gate import ProtocolGateError
from research_plan.final_experiments.protocol_gate import sha256_file
from research_plan.final_experiments.rq1_orchestrator import run_rq1
from research_plan.final_experiments.rq1_methods import BktParameters
from research_plan.final_experiments.rq1_training import BktConfig, PfaConfig
from research_plan.final_experiments.test_rq1_training import synthetic_frames


class Rq1OrchestratorTests(unittest.TestCase):
    def test_final_mode_checks_freeze_before_dataset(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with self.assertRaisesRegex(ProtocolGateError, "RQ1 freeze record"):
                run_rq1(
                    mode="final",
                    repo_root=root,
                    dataset_path=root / "does-not-exist.csv",
                    output_root=root / "outputs",
                )

    def test_unknown_mode_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with self.assertRaisesRegex(ValueError, "mode"):
                run_rq1(
                    mode="preview",
                    repo_root=root,
                    dataset_path=root / "data.csv",
                    output_root=root / "outputs",
                )

    def test_dry_run_loads_only_train_and_validation_and_writes_diagnostics(self) -> None:
        train, validation = synthetic_frames()
        test = validation.copy()
        test["student_id"] = test["student_id"] + 1000
        test["learner_split"] = "test"
        frame = pd.concat([train, validation, test], ignore_index=True)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "research_protocol").mkdir()
            (root / "research_protocol" / "rq1_protocol.md").write_text(
                "Protocol version: test-only\n",
                encoding="utf-8",
            )
            dataset = root / "dataset.csv"
            frame.to_csv(dataset, index=False)
            target = run_rq1(
                mode="dry-run",
                repo_root=root,
                dataset_path=dataset,
                output_root=root / "outputs",
                expected_sha256=sha256_file(dataset),
                pfa_config=PfaConfig(c_values=(0.1,), maxiter=250),
                bkt_config=BktConfig(
                    shrinkage_values=(1.0,),
                    minimum_interactions=(4,),
                    starts=(BktParameters(0.2, 0.1, 0.2, 0.1),),
                    maxiter=250,
                ),
            )
            manifest = json.loads((target / "run_manifest.json").read_text())
            self.assertEqual(manifest["data_accessed_splits"], ["train", "validation"])
            self.assertEqual(manifest["test_rows_loaded"], 0)
            self.assertFalse((target / "test_predictions.csv.gz").exists())
            self.assertTrue((target / "pfa_fit_diagnostics.md").is_file())
            self.assertTrue((target / "bkt_parameters.csv").is_file())


if __name__ == "__main__":
    unittest.main()
