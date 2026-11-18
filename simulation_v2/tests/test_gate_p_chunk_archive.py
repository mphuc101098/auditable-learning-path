"""No research learners or outcomes: these are fixed archive payload fixtures."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from simulation_v2.gate_p_archive import GatePArchiveError
from simulation_v2.gate_p_chunk_archive import StudyChunkArchive
from simulation_v2.gate_p_plan import build_plan


BINDING = {"expected_ids": ["TOY_1", "TOY_2"], "master_seed": 7,
           "protocol_sha256": "a" * 64, "implementation_sha256": "b" * 64}


class StudyChunkArchiveFixtureTests(unittest.TestCase):
    def test_frozen_checkpoint_plan_has_no_research_data(self) -> None:
        plan = build_plan()
        self.assertEqual((plan["planned_cells"], plan["planned_condition_graph_rows"],
                          plan["planned_replication_checkpoints"]), (98, 1124, 7840))
        self.assertEqual(plan["status"], "PLANNED_NOT_EXECUTED")
        self.assertEqual((plan["learner_artifacts"], plan["outcome_artifacts"]),
                         ("NOT_AVAILABLE", "NOT_AVAILABLE"))

    def test_partial_restart_complete_and_no_overwrite(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            archive = StudyChunkArchive(root, BINDING)
            archive.save("TOY_1", {"chunk_id": "TOY_1", "fixture": True})
            with self.assertRaisesRegex(GatePArchiveError, "incomplete"):
                archive.complete()
            restarted = StudyChunkArchive(root, BINDING)
            restarted.save("TOY_2", {"chunk_id": "TOY_2", "fixture": True})
            restarted.complete()
            self.assertEqual(len(StudyChunkArchive(root, BINDING).inspect()), 2)
            with self.assertRaises(GatePArchiveError):
                restarted.save("TOY_1", {"chunk_id": "TOY_1", "fixture": False})

    def test_corruption_seed_change_and_failed_chunk_preserved(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            archive = StudyChunkArchive(root, BINDING)
            with self.assertRaises(GatePArchiveError):
                StudyChunkArchive(root, {**BINDING, "master_seed": 8})
            archive.save("TOY_1", {"chunk_id": "TOY_1", "fixture": True})
            path = root / "chunks" / "TOY_1.json"
            wrapper = json.loads(path.read_bytes())
            wrapper["payload"]["fixture"] = False
            path.write_text(json.dumps(wrapper), encoding="utf-8")
            with self.assertRaisesRegex(GatePArchiveError, "checksum"):
                StudyChunkArchive(root, BINDING)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            archive = StudyChunkArchive(root, BINDING)
            archive.fail("TOY_1", "fixture interruption")
            with self.assertRaises(GatePArchiveError):
                archive.save("TOY_1", {"chunk_id": "TOY_1"})
            with self.assertRaises(GatePArchiveError):
                archive.complete()
            self.assertIn("fixture interruption", (root / "failures" / "TOY_1.json").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
