"""Final orchestration fixtures; no research learner is generated."""

from __future__ import annotations

import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from simulation_v2 import gate_e_runner as runner
from simulation_v2 import production_checkpoint_backup as research_backup
from simulation_v2.gate_p_archive import GatePArchiveError
from simulation_v2.gate_p_chunk_archive import StudyChunkArchive
from simulation_v2.contracts import LatentState
from simulation_v2.preexecution_outcome_archive import FrozenOutcomeArchive
from simulation_v2.production_checkpoint_backup import (
    backup_checkpoint, verify_checkpoint_backup, verify_research_backups,
)
from simulation_v2.tests.test_preexecution_producer import supplied_inputs


class ProductionOrchestrationFixtureTests(unittest.TestCase):
    def test_multi_checkpoint_pair_restart_and_two_research_versions(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            archive = FrozenOutcomeArchive(root / "archive")
            backup = root / "backups"
            first = "V2-001--g01--r01"
            second = "V2-002--g01--r01"
            supplied = supplied_inputs()
            with patch.object(runner, "draw_input_for_cell", side_effect=AssertionError("real generator called")):
                result = runner.run_fixture_orchestration(archive, backup, {first: supplied})
                self.assertEqual(result["completed"], 1)
                self.assertIsNone(result["analysis_handoff_sha256"])
                reopened = FrozenOutcomeArchive(root / "archive")
                result = runner.run_fixture_orchestration(reopened, backup, {
                    first: supplied, second: supplied,
                })
            self.assertEqual(result["completed"], 2)
            self.assertEqual(verify_research_backups(reopened, backup), 2)
            for version in ("v1", "v2"):
                version_root = backup / f"research-{archive.run_id}" / version
                self.assertTrue((version_root / "checkpoints" / f"{first}.json").is_file())
                self.assertTrue((version_root / "receipts" / f"{second}.json").is_file())
                self.assertEqual((version_root / "checkpoints" / f"{second}.json").read_bytes(),
                                 (root / "archive" / "chunks" / f"{second}.json").read_bytes())
            with self.assertRaisesRegex(GatePArchiveError, "statistical handoff"):
                runner.analysis_handoff_sha256(reopened)

    def test_committed_checkpoint_backup_failure_recovers_without_recalculation(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            archive = FrozenOutcomeArchive(root / "archive")
            backup = root / "backups"
            chunk = "V2-001--g01--r01"
            supplied = supplied_inputs()
            original = runner.backup_checkpoint
            with patch.object(runner, "backup_checkpoint", side_effect=OSError("D unavailable")):
                with self.assertRaisesRegex(OSError, "D unavailable"):
                    runner.run_fixture_orchestration(archive, backup, {chunk: supplied})
            before = (archive.store.root / "chunks" / f"{chunk}.json").read_bytes()
            self.assertEqual(len(archive.inspect()), 1)
            with patch.object(runner, "fixture_checkpoint", side_effect=AssertionError("duplicate computation")):
                result = runner.run_fixture_orchestration(FrozenOutcomeArchive(root / "archive"), backup,
                                                          {chunk: supplied})
            self.assertEqual(result["completed"], 1)
            self.assertEqual(before, (archive.store.root / "chunks" / f"{chunk}.json").read_bytes())
            self.assertEqual(len(original(archive, backup, chunk)), 2)

    def test_corrupt_backup_and_failed_producer_fail_closed(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            archive = FrozenOutcomeArchive(root / "archive")
            backup = root / "backups"
            chunk = "V2-001--g01--r01"
            runner.run_fixture_orchestration(archive, backup, {chunk: supplied_inputs()})
            path = backup / f"research-{archive.run_id}" / "v2" / "checkpoints" / f"{chunk}.json"
            path.write_bytes(path.read_bytes() + b"corrupt")
            with self.assertRaisesRegex(GatePArchiveError, "checksum"):
                verify_checkpoint_backup(archive, backup, chunk)
            with self.assertRaises(GatePArchiveError):
                runner.run_fixture_orchestration(FrozenOutcomeArchive(root / "archive"), backup,
                                                 {chunk: supplied_inputs()})

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            archive = FrozenOutcomeArchive(root / "archive")
            with self.assertRaises(Exception):
                runner.run_fixture_orchestration(archive, root / "backups",
                                                 {"V2-001--g01--r01": ()})
            self.assertTrue((archive.store.root / "failures" / "V2-001--g01--r01.json").is_file())
            with self.assertRaisesRegex(GatePArchiveError, "failed checkpoint"):
                runner.run_fixture_orchestration(FrozenOutcomeArchive(root / "archive"), root / "backups",
                                                 {"V2-001--g01--r01": supplied_inputs()})

    def test_interrupted_staging_and_cross_budget_input_mismatch(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            archive = FrozenOutcomeArchive(root / "archive")
            backup = root / "backups"
            first = "V2-001--g01--r01"
            second = "V2-002--g01--r01"
            supplied = supplied_inputs()
            runner.run_fixture_orchestration(archive, backup, {first: supplied})
            staging = backup / f"research-{archive.run_id}" / "v1" / "checkpoints" / ".pending.json.pending"
            staging.write_bytes(b"interrupted")
            with self.assertRaisesRegex(GatePArchiveError, "interrupted research backup"):
                runner.run_fixture_orchestration(FrozenOutcomeArchive(root / "archive"), backup,
                                                 {second: supplied})
            staging.unlink()
            altered = list(supplied)
            changed = dict(altered[0].baseline.values)
            changed["C01"] = .3
            altered[0] = replace(altered[0], baseline=LatentState(changed))
            with self.assertRaisesRegex(GatePArchiveError, "pairing changed"):
                runner.run_fixture_orchestration(FrozenOutcomeArchive(root / "archive"), backup,
                                                 {second: tuple(altered)})
            self.assertTrue((archive.store.root / "failures" / f"{second}.json").is_file())


class PO01CompletionContractTests(unittest.TestCase):
    """Two-checkpoint mock of the archive boundary, never a study completion."""

    def _archive(self, root: Path) -> SimpleNamespace:
        ids = ("V2-001--g01--r01", "V2-002--g01--r01")
        store = StudyChunkArchive(root / "archive", {"expected_ids": ids, "run_id": "po01-fixture"})
        for chunk_id in ids:
            store.save(chunk_id, {"chunk_id": chunk_id, "fixture": True})
        archive = SimpleNamespace(store=store, run_id="po01-fixture", inspect=store.inspect,
                                  _validate_payload=lambda _payload: None)
        backup_root = root / "backups"
        for chunk_id in ids:
            research_backup.backup_checkpoint(archive, backup_root, chunk_id)
        return archive

    def test_local_complete_without_either_backup_marker_is_not_handoff(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            archive = self._archive(root)
            backup_root = root / "backups"
            archive.store.complete()
            with self.assertRaisesRegex(GatePArchiveError, "both complete research backups"):
                runner.analysis_handoff_sha256(archive, backup_root)
            with self.assertRaisesRegex(GatePArchiveError, "explicit existing backup root"):
                runner.analysis_handoff_sha256(archive)

    def test_missing_v1_or_v2_completion_marker_is_rejected(self) -> None:
        for missing in ("v1", "v2"):
            with self.subTest(missing=missing), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                archive = self._archive(root)
                backup_root = root / "backups"
                research_backup.prepare_backup_completion(archive, backup_root)
                archive.store.complete()
                (backup_root / "research-po01-fixture" / missing / "complete.json").unlink()
                with self.assertRaisesRegex(GatePArchiveError, "both complete research backups"):
                    runner.analysis_handoff_sha256(archive, backup_root)

    def test_corrupt_receipt_and_checkpoint_rejected(self) -> None:
        for kind in ("receipt", "checkpoint"):
            with self.subTest(kind=kind), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                archive = self._archive(root)
                backup_root = root / "backups"
                research_backup.prepare_backup_completion(archive, backup_root)
                archive.store.complete()
                version = backup_root / "research-po01-fixture" / "v2"
                if kind == "receipt":
                    target = version / "receipts" / "V2-001--g01--r01.json"
                else:
                    target = version / "checkpoints" / "V2-001--g01--r01.json"
                target.write_bytes(target.read_bytes() + b"tampered")
                with self.assertRaises(GatePArchiveError):
                    runner.analysis_handoff_sha256(archive, backup_root)

    def test_failed_second_completion_copy_then_restart_without_recomputation(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            archive = self._archive(root)
            backup_root = root / "backups"
            original = research_backup._write_once

            def fail_second(path: Path, value: object) -> str:
                if path.parent.name == "v2" and path.name == "complete.json":
                    raise OSError("fixture D completion interruption")
                return original(path, value)

            first_checkpoint = archive.store.root / "chunks" / "V2-001--g01--r01.json"
            before = first_checkpoint.read_bytes()
            with patch.object(research_backup, "_write_once", side_effect=fail_second):
                with self.assertRaisesRegex(OSError, "completion interruption"):
                    research_backup.prepare_backup_completion(archive, backup_root)
            self.assertFalse((archive.store.root / "complete.json").exists())
            with self.assertRaisesRegex(GatePArchiveError, "all frozen checkpoints"):
                runner.analysis_handoff_sha256(archive, backup_root)
            self.assertTrue((backup_root / "research-po01-fixture" / "v1" / "complete.json").exists())
            self.assertFalse((backup_root / "research-po01-fixture" / "v2" / "complete.json").exists())
            research_backup.prepare_backup_completion(archive, backup_root)
            archive.store.complete()
            self.assertEqual(before, first_checkpoint.read_bytes())
            self.assertEqual(runner.analysis_handoff_sha256(archive, backup_root),
                             research_backup.verify_backup_completion(archive, backup_root))

    def test_both_complete_versions_are_required_and_verified(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            archive = self._archive(root)
            backup_root = root / "backups"
            prepared = research_backup.prepare_backup_completion(archive, backup_root)
            with self.assertRaisesRegex(GatePArchiveError, "all frozen checkpoints"):
                runner.analysis_handoff_sha256(archive, backup_root)
            archive.store.complete()
            self.assertEqual(runner.analysis_handoff_sha256(archive, backup_root), prepared)
            for version in ("v1", "v2"):
                marker = backup_root / "research-po01-fixture" / version / "complete.json"
                self.assertEqual(marker.read_bytes(), (archive.store.root / "complete.json").read_bytes())


if __name__ == "__main__":
    unittest.main()
