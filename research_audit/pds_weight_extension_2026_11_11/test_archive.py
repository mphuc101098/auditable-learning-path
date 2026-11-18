"""Fixture-only archive, backup, corruption and restart tests."""

import tempfile
import unittest
from pathlib import Path

from simulation_v2.gate_p_archive import GatePArchiveError

from archive import ExtensionArchive


class ArchiveTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.chunk_id = "PDS-VALIDATION-V2-001--g01--r01"
        self.binding = {"schema": "pds-extension-binding-v1", "expected_ids": [self.chunk_id],
                        "seed": 20261111}
        self.archive = ExtensionArchive(self.root / "archive", self.root / "backup", self.binding)
        self.payload = {"schema": "pds-extension-checkpoint-v1", "chunk_id": self.chunk_id,
                        "traces": [{"learner_id": 1, "fixture": True}]}

    def test_write_once_restart_and_two_version_completion(self):
        digest = self.archive.save(self.chunk_id, self.payload)
        with self.assertRaises(GatePArchiveError):
            self.archive.save(self.chunk_id, self.payload)
        restarted = ExtensionArchive(self.root / "archive", self.root / "backup", self.binding)
        self.assertEqual(restarted.inspect()[self.chunk_id], digest)
        restarted.backup(self.chunk_id)
        restarted.complete()
        restarted.verify_completion()

    def test_missing_or_corrupt_backup_blocks_completion(self):
        self.archive.save(self.chunk_id, self.payload)
        with self.assertRaises(GatePArchiveError):
            self.archive.complete()
        self.archive.backup(self.chunk_id)
        target = self.root / "backup" / "v2" / "chunks" / f"{self.chunk_id}.json"
        target.write_bytes(b"corrupt")
        with self.assertRaises(GatePArchiveError):
            self.archive.complete()

    def test_corrupt_local_checkpoint_blocks_restart(self):
        self.archive.save(self.chunk_id, self.payload)
        (self.root / "archive" / "chunks" / f"{self.chunk_id}.json").write_bytes(b"corrupt")
        with self.assertRaises((GatePArchiveError, ValueError)):
            ExtensionArchive(self.root / "archive", self.root / "backup", self.binding)

    def test_source_binding_drift_blocks_restart(self):
        changed = {**self.binding, "seed": 20261112}
        with self.assertRaises(GatePArchiveError):
            ExtensionArchive(self.root / "archive", self.root / "backup", changed)


if __name__ == "__main__":
    unittest.main()
