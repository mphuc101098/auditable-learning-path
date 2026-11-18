"""Archive/restart tests use only hand-constructed records in temporary folders."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from simulation_v2.gate_p_archive import GatePArchiveError, GraphArchive


BINDING = {"expected_ids": ["TOY-01", "TOY-02"], "master_seed": 7,
           "source_sha256": "a" * 64, "protocol_sha256": "b" * 64}


def toy(record_id: str) -> dict[str, object]:
    return {"record_id": record_id, "edges": [["A", "B"]], "status": "VALIDATED_TOY"}


class GatePArchiveFixtureTests(unittest.TestCase):
    def test_partial_restart_and_completion_are_explicit(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            archive = GraphArchive(root, BINDING)
            archive.save("TOY-01", toy("TOY-01"))
            with self.assertRaisesRegex(GatePArchiveError, "incomplete"):
                archive.complete()
            restarted = GraphArchive(root, BINDING)
            self.assertEqual(set(restarted.inspect()), {"TOY-01"})
            restarted.save("TOY-02", toy("TOY-02"))
            restarted.complete()
            self.assertEqual(set(GraphArchive(root, BINDING).inspect()), {"TOY-01", "TOY-02"})
            with self.assertRaises(GatePArchiveError):
                restarted.save("TOY-01", toy("TOY-01"))

    def test_interrupted_temp_write_never_looks_complete(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            GraphArchive(root, BINDING)
            (root / "graph_variants" / ".gate-p-interrupted.tmp").write_text("partial", encoding="utf-8")
            restarted = GraphArchive(root, BINDING)
            self.assertEqual(restarted.inspect(), {})
            self.assertFalse((root / "complete.json").exists())

    def test_missing_record_and_corrupt_checksum_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            archive = GraphArchive(root, BINDING)
            archive.save("TOY-01", toy("TOY-01"))
            archive.save("TOY-02", toy("TOY-02"))
            archive.complete()
            (root / "graph_variants" / "TOY-02.json").unlink()
            with self.assertRaisesRegex(GatePArchiveError, "complete marker"):
                GraphArchive(root, BINDING)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            archive = GraphArchive(root, BINDING)
            archive.save("TOY-01", toy("TOY-01"))
            path = root / "graph_variants" / "TOY-01.json"
            wrapper = json.loads(path.read_text(encoding="utf-8"))
            wrapper["payload"]["edges"] = [["B", "A"]]
            path.write_text(json.dumps(wrapper), encoding="utf-8")
            with self.assertRaisesRegex(GatePArchiveError, "checksum"):
                GraphArchive(root, BINDING)

    def test_duplicate_id_and_overwrite_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            archive = GraphArchive(root, BINDING)
            archive.save("TOY-01", toy("TOY-01"))
            with self.assertRaises(GatePArchiveError):
                archive.save("TOY-01", toy("TOY-01"))
            (root / "graph_variants" / "TOY-02.json").write_bytes(
                (root / "graph_variants" / "TOY-01.json").read_bytes()
            )
            with self.assertRaisesRegex(GatePArchiveError, "identifier"):
                GraphArchive(root, BINDING)

    def test_seed_change_and_failed_draw_replacement_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            archive = GraphArchive(root, BINDING)
            with self.assertRaisesRegex(GatePArchiveError, "binding changed"):
                GraphArchive(root, {**BINDING, "master_seed": 8})
            archive.fail("TOY-01", "toy infeasible edit")
            with self.assertRaisesRegex(GatePArchiveError, "failed graph draw"):
                archive.save("TOY-01", toy("TOY-01"))
            with self.assertRaises(GatePArchiveError):
                archive.fail("TOY-01", "replacement failure")
            restarted = GraphArchive(root, BINDING)
            self.assertEqual(restarted.inspect(), {})
            self.assertIn("toy infeasible edit", (root / "failures" / "TOY-01.json").read_text(encoding="utf-8"))
            with self.assertRaises(GatePArchiveError):
                restarted.complete()


if __name__ == "__main__":
    unittest.main()
