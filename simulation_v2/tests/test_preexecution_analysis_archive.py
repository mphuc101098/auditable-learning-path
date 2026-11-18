"""Schema and precondition fixtures only; no significance test is computed."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from simulation_v2.gate_p_archive import GatePArchiveError
from simulation_v2.preexecution_analysis_archive import AnalysisArtifactArchive, validate_analysis_artifact
from simulation_v2.preexecution_outcome_archive import FrozenOutcomeArchive


def hand_fixture(run_id: str) -> dict[str, object]:
    result = {"effect": 0.0, "raw_p": 0.5, "holm_p": 0.5, "ci95": [0.0, 0.0],
              "bootstrap_plan_sha256": "a" * 64}
    return {"schema_version": "frozen-analysis-artifact-v1", "run_id": run_id, "status": "COMPLETE",
            "checkpoint_complete_sha256": "b" * 64, "analysis_source_sha256": "c" * 64,
            "analysis_adapter_sha256": "d" * 64,
            "hypotheses": {f"H{i:02}": dict(result) for i in range(1, 17)}}


class AnalysisArchiveFixtureTests(unittest.TestCase):
    def test_incomplete_or_invalid_ledger_fails_closed(self) -> None:
        fixture = hand_fixture("fixture")
        validate_analysis_artifact(fixture, "fixture")
        del fixture["hypotheses"]["H16"]
        with self.assertRaisesRegex(GatePArchiveError, "H01-H16"):
            validate_analysis_artifact(fixture, "fixture")
        fixture = hand_fixture("fixture")
        fixture["hypotheses"]["H01"].pop("bootstrap_plan_sha256")
        with self.assertRaisesRegex(GatePArchiveError, "incomplete"):
            validate_analysis_artifact(fixture, "fixture")

    def test_unexecuted_study_cannot_store_analysis(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            outcomes = FrozenOutcomeArchive(Path(directory))
            analysis = AnalysisArtifactArchive(outcomes)
            with self.assertRaisesRegex(GatePArchiveError, "all frozen checkpoints"):
                analysis.save(hand_fixture(outcomes.run_id))
            self.assertFalse((Path(directory) / "analysis.json").exists())

    def test_fixture_scalar_archive_cannot_be_promoted_to_analysis(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            outcomes = FrozenOutcomeArchive(Path(directory), fixture_only=True)
            analysis = AnalysisArtifactArchive(outcomes)
            with self.assertRaisesRegex(GatePArchiveError, "fixture-only"):
                analysis.save(hand_fixture(outcomes.run_id))


if __name__ == "__main__":
    unittest.main()
