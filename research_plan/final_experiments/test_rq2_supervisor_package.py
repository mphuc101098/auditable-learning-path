"""Contract tests for the Step 09C computational closure package."""

from __future__ import annotations

import json
import tempfile
import unittest
import zipfile
from pathlib import Path

from research_plan.final_experiments.rq2_supervisor_package import (
    CASE_IDS,
    DISTRIBUTION_FILES,
    build_supervisor_package,
)


ROOT = Path(__file__).resolve().parents[2]
REQUEST = Path(
    "artifacts/local"
    "STEP_09C_RQ2_COMPUTATIONAL_CLOSURE_AND_SUPERVISOR_PACKAGE_CODEX_REQUEST.md"
)


class Rq2SupervisorPackageTests(unittest.TestCase):
    def test_package_is_structural_blinded_and_deterministic(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            base = Path(temp_dir)
            manifest = build_supervisor_package(
                root=ROOT,
                supervisor_dir=base / "supervisor_review",
                closure_path=base / "RQ2_COMPUTATIONAL_CLOSURE.md",
                report_path=base / "STEP_09C_REPORT.md",
                next_request_path=base / "NEXT_REQUEST_DRAFT.md",
                request_path=REQUEST,
            )

            self.assertEqual(manifest["status"], "WAITING_HUMAN")
            self.assertEqual(manifest["expert_evidence_status"], "NOT_USED")
            self.assertEqual(
                manifest["authentic_learner_evidence_status"],
                "NOT_AVAILABLE_CURRENTLY",
            )
            self.assertTrue(manifest["source_artifacts_unchanged"])

            distribution = base / "supervisor_review" / "distribution"
            zip_path = distribution / "RQ2_SUPERVISOR_REVIEW_PACKAGE.zip"
            with zipfile.ZipFile(zip_path) as archive:
                self.assertEqual(set(archive.namelist()), set(DISTRIBUTION_FILES))
                public_text = "\n".join(
                    archive.read(name).decode("utf-8") for name in archive.namelist()
                )
            self.assertNotIn("BLINDING_KEY", public_text)
            self.assertNotIn("personal expert rating", public_text.lower())

    def test_closure_separates_design_from_observation_and_claims(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            base = Path(temp_dir)
            build_supervisor_package(
                root=ROOT,
                supervisor_dir=base / "supervisor_review",
                closure_path=base / "RQ2_COMPUTATIONAL_CLOSURE.md",
                report_path=base / "STEP_09C_REPORT.md",
                next_request_path=base / "NEXT_REQUEST_DRAFT.md",
                request_path=REQUEST,
            )
            closure = (base / "RQ2_COMPUTATIONAL_CLOSURE.md").read_text(encoding="utf-8")
            self.assertIn("## Guaranteed By Design", closure)
            self.assertIn("## Observed Synthetic Result", closure)
            self.assertIn("Pedagogical superiority has not been established", closure)
            self.assertIn("L0 = 0.30", closure)
            self.assertIn("B1/B3/P membership equal: 100/100", closure)

    def test_representative_appendix_preserves_all_frozen_cases(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            base = Path(temp_dir)
            build_supervisor_package(
                root=ROOT,
                supervisor_dir=base / "supervisor_review",
                closure_path=base / "RQ2_COMPUTATIONAL_CLOSURE.md",
                report_path=base / "STEP_09C_REPORT.md",
                next_request_path=base / "NEXT_REQUEST_DRAFT.md",
                request_path=REQUEST,
            )
            appendix = (
                base / "supervisor_review" / "RQ2_REPRESENTATIVE_CASES.md"
            ).read_text(encoding="utf-8")
            for case_id in CASE_IDS:
                self.assertEqual(appendix.count(f"## {case_id}"), 1)
            self.assertIn("SYN2-041 remains an empty recommendation", appendix)
            self.assertNotIn("real student", appendix.lower())

    def test_manifest_records_required_evidence_statuses(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            base = Path(temp_dir)
            build_supervisor_package(
                root=ROOT,
                supervisor_dir=base / "supervisor_review",
                closure_path=base / "RQ2_COMPUTATIONAL_CLOSURE.md",
                report_path=base / "STEP_09C_REPORT.md",
                next_request_path=base / "NEXT_REQUEST_DRAFT.md",
                request_path=REQUEST,
            )
            payload = json.loads(
                (base / "supervisor_review" / "SUPERVISOR_PACKAGE_MANIFEST.json").read_text(
                    encoding="utf-8"
                )
            )
            self.assertEqual(payload["rq2_computational_evidence_status"], "PRELIMINARY_CLOSED")
            self.assertFalse(payload["rq2_fully_closed"])
            self.assertFalse(payload["final_manuscript_integration_authorized"])


if __name__ == "__main__":
    unittest.main()
