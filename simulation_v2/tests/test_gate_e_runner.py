"""Gate E preparation tests use manual inputs and never enable study execution."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from simulation_v2 import gate_e_runner as runner
from simulation_v2.gate_p_archive import GatePArchiveError
from simulation_v2.preexecution_outcome_archive import FrozenOutcomeArchive
from simulation_v2.tests.test_preexecution_producer import supplied_inputs


class GateERunnerFixtureTests(unittest.TestCase):
    def test_frozen_schedule_and_unconditional_execution_guard(self) -> None:
        plan = runner.frozen_schedule()
        self.assertEqual(plan["planned_cells"], 98)
        self.assertEqual(plan["planned_replication_checkpoints"], 7840)
        self.assertEqual(len(set(plan["expected_ids"])), 7840)
        self.assertEqual(plan["master_seed"], 20261014)
        # The runner now refuses before any authorization step when no archive parent is
        # given; the test checks that this refusal still happens (fail closed).
        with self.assertRaisesRegex(runner.GateEPreparationError, "archive parent is required"):
            runner.run_production()

    def test_missing_independent_review_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            with patch.object(runner, "STEP_03_REVIEW", Path(directory) / "missing.md"):
                with self.assertRaisesRegex(runner.GateEPreparationError, "review"):
                    runner.verify_reviewed_sources()

    def test_altered_step03_source_hash_rejected(self) -> None:
        original_sha = runner._sha
        producer = runner.ROOT / "simulation_v2/preexecution_producer.py"

        def simulated_sha(path: Path) -> str:
            if path == Path(__file__):
                return runner.EXPECTED_REVIEW_SHA
            if path == producer:
                return "0" * 64
            return original_sha(path)

        # The reviewed source ZIP checked by source_checks() is excluded from the public
        # package (it contains machine paths); the producer-hash check under test follows it.
        with patch.object(runner, "STEP_03_REVIEW", Path(__file__)), patch.object(
            runner, "_sha", side_effect=simulated_sha
        ), patch.object(runner, "source_checks", return_value=()):
            with self.assertRaisesRegex(runner.GateEPreparationError, "producer source"):
                runner.verify_reviewed_sources()

    def test_backup_destination_versions_and_capacity(self) -> None:
        # Temporary archive and backup folders share one volume, so the same-volume
        # requirement (four checkpoint copies plus the margin) applies.
        enough = lambda _path: SimpleNamespace(free=runner.SAME_VOLUME_MIN_FREE_BYTES)
        low = lambda _path: SimpleNamespace(free=23 * 1024**3)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            backup = root / "backups"
            with self.assertRaisesRegex(runner.GateEPreparationError, "missing"):
                runner.check_resources(root, backup, free_bytes=enough)
            backup.mkdir()
            with self.assertRaisesRegex(runner.GateEPreparationError, "insufficient"):
                runner.check_resources(root, backup, free_bytes=low)
            with self.assertRaisesRegex(runner.GateEPreparationError, "fewer than two"):
                runner.check_resources(root, backup, free_bytes=enough)
            for name in ("fixture-first", "fixture-second"):
                (backup / name).mkdir()
                (backup / name / "COMPLETE.json").write_text("{}", encoding="utf-8")
            with self.assertRaises(Exception):
                runner.check_resources(root, backup, free_bytes=enough)
            with patch.object(runner, "verify_backup", return_value={}):
                self.assertGreaterEqual(runner.check_resources(root, backup, free_bytes=enough)[
                    "backup_free_bytes"], runner.MIN_FREE_BYTES)

    def test_manual_fixture_dispatch_budget_pair_graph_modes_and_restart(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            archive = FrozenOutcomeArchive(root)
            inputs = supplied_inputs()
            self.assertIsNone(archive._environment_graph(archive.cells["V2-001"], 1))
            exact = archive._environment_graph(archive.cells["V2-003"], 1)
            mismatch = archive._environment_graph(archive.cells["V2-005"], 1)
            self.assertEqual(exact.hash(), archive.source_graph_hash)
            self.assertEqual(mismatch.hash(), archive.graph_hashes[("MISSING6", 1)])
            runner.fixture_checkpoint(archive, "V2-001", 1, 1, inputs)
            runner.fixture_checkpoint(archive, "V2-002", 1, 1, inputs)
            runner.fixture_checkpoint(archive, "V2-005", 1, 1, inputs)
            (root / "chunks/.interrupted.tmp").write_text("fixture interruption", encoding="utf-8")
            reopened = FrozenOutcomeArchive(root)
            snapshot = runner.restart_snapshot(reopened)
            self.assertEqual(snapshot["completed"], 3)
            self.assertEqual(snapshot["pending"], 7837)
            self.assertFalse(snapshot["analysis_ready"])
            self.assertEqual(len(reopened.load_checkpoint("V2-005", 1, 1)), 140)
            with self.assertRaisesRegex(GatePArchiveError, "statistical handoff"):
                runner.analysis_handoff_sha256(reopened)
            with self.assertRaises(GatePArchiveError):
                runner.fixture_checkpoint(reopened, "V2-001", 1, 1, inputs)
            with self.assertRaisesRegex(GatePArchiveError, "incomplete"):
                reopened.complete()
            reopened.fail("V2-004", 1, 1, "manual fixture interruption")
            with self.assertRaisesRegex(GatePArchiveError, "failed checkpoint"):
                runner.restart_snapshot(FrozenOutcomeArchive(root))

    def test_corrupt_checkpoint_rejected_on_restart(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            archive = FrozenOutcomeArchive(root)
            runner.fixture_checkpoint(archive, "V2-001", 1, 1, supplied_inputs())
            path = root / "chunks/V2-001--g01--r01.json"
            wrapper = json.loads(path.read_bytes())
            wrapper["payload"]["traces"][0]["baseline"]["C01"] = .9
            path.write_text(json.dumps(wrapper), encoding="utf-8")
            with self.assertRaisesRegex(GatePArchiveError, "checksum"):
                FrozenOutcomeArchive(root)

    def test_manual_checkpoint_backup_is_write_once_and_verified(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            archive = FrozenOutcomeArchive(root / "archive")
            checksum, version = runner.fixture_checkpoint_with_backup(
                archive, "V2-001", 1, 1, supplied_inputs(), root / "backups",
            )
            self.assertEqual(len(checksum), 64)
            self.assertTrue((version / "COMPLETE.json").is_file())
            self.assertEqual(len(FrozenOutcomeArchive(version / "archive").inspect()), 1)
            with self.assertRaises(GatePArchiveError):
                runner.fixture_checkpoint_with_backup(
                    archive, "V2-001", 1, 1, supplied_inputs(), root / "backups",
                )


if __name__ == "__main__":
    unittest.main()
