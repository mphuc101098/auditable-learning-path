"""Fixed bytes and temporary directories only; no Simulation V2 execution."""

from __future__ import annotations

import hashlib
import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from simulation_v2.fixture_backup import (BackupError, BackupIdentity, backup_archive,
                                           restore_backup, verify_backup, verify_restore)
from simulation_v2.rng import canonical_bytes


def fixture(root: Path) -> tuple[Path, BackupIdentity]:
    source = root / "source"
    (source / "chunks").mkdir(parents=True)
    binding = {"frozen_protocol_sha256": "a" * 64, "original_graph_sha256": "b" * 64,
               "schema_version": "fixed-fixture"}
    content = canonical_bytes(binding)
    (source / "binding.json").write_bytes(content)
    (source / "chunks/fixture.json").write_bytes(b'{"fixed":true}')
    return source, BackupIdentity(hashlib.sha256(content).hexdigest(), "a" * 64, "b" * 64)


def disposable_copy(version: Path, root: Path) -> Path:
    target = root / version.name
    shutil.copytree(version, target)
    return target


class FixtureBackupTests(unittest.TestCase):
    def test_roundtrip_and_restart(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, identity = fixture(root)
            version = backup_archive(source, root / "backup", "fixture-v1", identity)
            self.assertEqual(len(verify_backup(version, identity)["files"]), 2)
            restored = restore_backup(version, root / "restore", identity)
            self.assertEqual((restored / "chunks/fixture.json").read_bytes(), b'{"fixed":true}')
            self.assertEqual(verify_restore(restored.parent, identity), verify_backup(version, identity))

    def test_duplicate_backup_identifier_and_overwrite_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, identity = fixture(root)
            version = backup_archive(source, root / "backup", "fixture-v1", identity)
            with self.assertRaisesRegex(BackupError, "duplicate"):
                backup_archive(source, root / "backup", "fixture-v1", identity)
            self.assertEqual(verify_backup(version, identity)["label"], "fixture-v1")

    def test_two_immutable_versions(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, identity = fixture(root)
            first = backup_archive(source, root / "backup", "fixture-v1", identity)
            second = backup_archive(source, root / "backup", "fixture-v2", identity)
            self.assertNotEqual(first, second)
            self.assertEqual(len(verify_backup(first, identity)["files"]), 2)
            self.assertEqual(len(verify_backup(second, identity)["files"]), 2)

    def test_interrupted_backup_retained_and_valid_version_unchanged(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, identity = fixture(root)
            first = backup_archive(source, root / "backup", "fixture-v1", identity)
            second = backup_archive(source, root / "backup", "fixture-v2", identity)
            (second.parent / ("." + second.name + ".partial")).mkdir()
            with self.assertRaisesRegex(BackupError, "duplicate"):
                backup_archive(source, root / "backup", "fixture-v2", identity)
            self.assertEqual(verify_backup(first, identity)["label"], "fixture-v1")
            self.assertEqual(verify_backup(second, identity)["label"], "fixture-v2")

    def test_copy_failure_marks_partial_and_preserves_previous_backup(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, identity = fixture(root)
            first = backup_archive(source, root / "backup", "fixture-v1", identity)
            with patch("simulation_v2.fixture_backup._copy_checked", side_effect=OSError("fixture interruption")):
                with self.assertRaisesRegex(OSError, "fixture interruption"):
                    backup_archive(source, root / "backup", "fixture-v2", identity)
            partials = list((root / "backup").glob(".*.partial"))
            self.assertEqual(len(partials), 1)
            self.assertTrue((partials[0] / "FAILED.json").is_file())
            self.assertFalse((partials[0] / "COMPLETE.json").exists())
            self.assertEqual(verify_backup(first, identity)["label"], "fixture-v1")

    def test_incomplete_manifest_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, identity = fixture(root)
            version = backup_archive(source, root / "backup", "fixture-v1", identity)
            changed = disposable_copy(version, root / "tamper")
            manifest = json.loads((changed / "manifest.json").read_bytes())
            manifest["files"].pop()
            content = canonical_bytes(manifest)
            (changed / "manifest.json").write_bytes(content)
            (changed / "COMPLETE.json").write_bytes(canonical_bytes({
                "manifest_sha256": hashlib.sha256(content).hexdigest(), "status": "COMPLETE"}))
            with self.assertRaises(BackupError):
                verify_backup(changed, identity)

    def test_missing_file_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, identity = fixture(root)
            version = backup_archive(source, root / "backup", "fixture-v1", identity)
            changed = disposable_copy(version, root / "tamper")
            (changed / "archive/chunks/fixture.json").unlink()
            with self.assertRaisesRegex(BackupError, "missing or size"):
                verify_backup(changed, identity)

    def test_corrupted_file_and_incorrect_checksum_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, identity = fixture(root)
            version = backup_archive(source, root / "backup", "fixture-v1", identity)
            changed = disposable_copy(version, root / "tamper")
            (changed / "archive/chunks/fixture.json").write_bytes(b'{"fixed":null}')
            with self.assertRaisesRegex(BackupError, "checksum"):
                verify_backup(changed, identity)
            self.assertEqual(len(verify_backup(version, identity)["files"]), 2)

    def test_missing_completion_marker_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, identity = fixture(root)
            version = backup_archive(source, root / "backup", "fixture-v1", identity)
            changed = disposable_copy(version, root / "tamper")
            (changed / "COMPLETE.json").unlink()
            with self.assertRaisesRegex(BackupError, "marker"):
                verify_backup(changed, identity)

    def test_incorrect_manifest_checksum_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, identity = fixture(root)
            version = backup_archive(source, root / "backup", "fixture-v1", identity)
            changed = disposable_copy(version, root / "tamper")
            (changed / "COMPLETE.json").write_bytes(canonical_bytes({
                "manifest_sha256": "0" * 64, "status": "COMPLETE"}))
            with self.assertRaisesRegex(BackupError, "marker checksum"):
                verify_backup(changed, identity)

    def test_source_binding_change_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, identity = fixture(root)
            (source / "binding.json").write_bytes(b'{"changed":true}')
            with self.assertRaisesRegex(BackupError, "binding"):
                backup_archive(source, root / "backup", "fixture-v1", identity)

    def test_partial_restore_and_duplicate_restore_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, identity = fixture(root)
            version = backup_archive(source, root / "backup", "fixture-v1", identity)
            restored = restore_backup(version, root / "restore", identity)
            with self.assertRaisesRegex(BackupError, "duplicate"):
                restore_backup(version, root / "restore", identity)
            (root / "other-restore" / ("." + version.name + ".partial")).mkdir(parents=True)
            with self.assertRaisesRegex(BackupError, "duplicate"):
                restore_backup(version, root / "other-restore", identity)
            self.assertEqual(len(verify_restore(restored.parent, identity)["files"]), 2)

    def test_restore_failure_marks_partial_without_completion(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, identity = fixture(root)
            version = backup_archive(source, root / "backup", "fixture-v1", identity)
            with patch("simulation_v2.fixture_backup._copy_checked", side_effect=OSError("fixture restore interruption")):
                with self.assertRaisesRegex(OSError, "fixture restore interruption"):
                    restore_backup(version, root / "restore", identity)
            partials = list((root / "restore").glob(".*.partial"))
            self.assertEqual(len(partials), 1)
            self.assertTrue((partials[0] / "FAILED.json").is_file())
            self.assertFalse((partials[0] / "RESTORE_COMPLETE.json").exists())
            self.assertEqual(len(verify_backup(version, identity)["files"]), 2)

    def test_invalid_restore_destination_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, identity = fixture(root)
            version = backup_archive(source, root / "backup", "fixture-v1", identity)
            with self.assertRaisesRegex(BackupError, "separate"):
                restore_backup(version, version / "archive", identity)
