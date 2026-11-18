"""No research sampling: held-out access and source binding fixtures."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import runner
from simulation_v2.gate_p_archive import GatePArchiveError


class RunnerGuardTests(unittest.TestCase):
    def test_heldout_refuses_missing_validation_completion(self):
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            with patch.object(runner, "ARCHIVE_BASE", base / "d"), patch.object(
                    runner, "BACKUP_BASE", base / "c"):
                with self.assertRaises(GatePArchiveError):
                    runner.selected_weight()

    def test_split_binding_contains_source_hashes_and_distinct_ids(self):
        val = runner.binding("validation")
        self.assertEqual(len(val["expected_ids"]), 800)
        self.assertEqual(len(val["source_sha256"]), len(runner.SOURCE_FILES))
        heldout = runner.binding("heldout", "a" * 64)
        self.assertFalse(set(val["expected_ids"]) & set(heldout["expected_ids"]))

    def test_release_check_fails_closed_without_manifest(self):
        with tempfile.TemporaryDirectory() as temporary:
            with patch.object(runner, "RELEASE_FILE", Path(temporary) / "missing.json"):
                with self.assertRaisesRegex(GatePArchiveError, "missing"):
                    runner.release_check()


if __name__ == "__main__":
    unittest.main()
