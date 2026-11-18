"""Manually constructed records only; no research learner or outcome generation."""

from __future__ import annotations

import hashlib
import json
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from simulation_v2.contracts import OutcomeRecord
from simulation_v2.gate_p_archive import GatePArchiveError
from simulation_v2.preexecution_outcome_archive import FrozenOutcomeArchive
from simulation_v2.rng import canonical_bytes
from simulation_v2.statistics import pair_rows


POLICIES = ("RANDOM", "B1", "B3", "P", "G-M", "G-R", "G-PDS")
PROVENANCE = {str(i): hashlib.sha256(f"hand-fixture-{i}".encode()).hexdigest() for i in range(1, 21)}


def rows(cell_id: str = "V2-001", budget: int = 5) -> list[OutcomeRecord]:
    factors = ("core", "A0", "NONE", budget, None, None, None)
    return [OutcomeRecord(cell_id, 1, 1, learner, policy, budget, .1, None, 2, 1, 2, factors)
            for learner in range(1, 21) for policy in POLICIES]


class FrozenOutcomeArchiveFixtureTests(unittest.TestCase):
    def test_complete_vector_restart_and_immutable_checkpoint(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            archive = FrozenOutcomeArchive(root, fixture_only=True)
            self.assertEqual(len(archive.store.expected), 7840)
            archive.save("V2-001", 1, 1, rows(), PROVENANCE)
            wrapper = json.loads((root / "chunks/V2-001--g01--r01.json").read_bytes())
            self.assertEqual(wrapper["payload"]["graph_sha256"], archive.source_graph_hash)
            self.assertEqual(len(FrozenOutcomeArchive(root, fixture_only=True).inspect()), 1)
            loaded = FrozenOutcomeArchive(root, fixture_only=True).load_checkpoint("V2-001", 1, 1)
            self.assertEqual(len(loaded), 140)
            self.assertEqual(len(pair_rows(loaded, "P", "B3")), 20)
            with self.assertRaises(GatePArchiveError):
                archive.save("V2-001", 1, 1, rows(), PROVENANCE)
            with self.assertRaisesRegex(GatePArchiveError, "incomplete"):
                archive.complete()

    def test_wrong_cell_graph_replication_and_factor(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            archive = FrozenOutcomeArchive(Path(directory), fixture_only=True)
            for cell, graph, rep in (("V2-999", 1, 1), ("V2-001", 21, 1), ("V2-001", 1, 5)):
                with self.subTest(cell=cell, graph=graph, rep=rep), self.assertRaises(GatePArchiveError):
                    archive.save(cell, graph, rep, rows(), PROVENANCE)
            bad = rows()
            bad[0] = replace(bad[0], condition_factors=("core", "B_WEAK", "NONE", 5, None, None, None))
            with self.assertRaisesRegex(GatePArchiveError, "identity/factors"):
                archive.save("V2-001", 1, 1, bad, PROVENANCE)

    def test_incomplete_duplicate_and_asymmetric_policy_vector(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            archive = FrozenOutcomeArchive(Path(directory), fixture_only=True)
            with self.assertRaisesRegex(GatePArchiveError, "20 complete"):
                archive.save("V2-001", 1, 1, rows()[:-1], PROVENANCE)
            duplicate = rows()
            duplicate[-1] = duplicate[0]
            with self.assertRaisesRegex(GatePArchiveError, "duplicate"):
                archive.save("V2-001", 1, 1, duplicate, PROVENANCE)
            asymmetric = rows()
            asymmetric[0] = replace(asymmetric[0], primary=None, primary_reason="EMPTY_BASELINE_TRUE_WEAK_SET", true_weak_count=0)
            with self.assertRaisesRegex(GatePArchiveError, "disagree"):
                archive.save("V2-001", 1, 1, asymmetric, PROVENANCE)

    def test_invalid_primary_and_valid_empty_baseline(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            archive = FrozenOutcomeArchive(Path(directory), fixture_only=True)
            bad = rows()
            bad[0] = replace(bad[0], primary=1.1)
            with self.assertRaisesRegex(GatePArchiveError, "scientific outcome"):
                archive.save("V2-001", 1, 1, bad, PROVENANCE)
            empty = [replace(row, primary=None, primary_reason="EMPTY_BASELINE_TRUE_WEAK_SET", true_weak_count=0)
                     for row in rows()]
            archive.save("V2-001", 1, 1, empty, PROVENANCE)
            self.assertEqual(len(archive.inspect()), 1)

    def test_cross_budget_learner_pairing_and_run_binding(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            archive = FrozenOutcomeArchive(root, fixture_only=True)
            archive.save("V2-001", 1, 1, rows(), PROVENANCE)
            altered = {**PROVENANCE, "1": "a" * 64}
            with self.assertRaisesRegex(GatePArchiveError, "cross-budget"):
                archive.save("V2-002", 1, 1, rows("V2-002", 10), altered)
            archive.save("V2-002", 1, 1, rows("V2-002", 10), PROVENANCE)
            self.assertEqual(len(FrozenOutcomeArchive(root, fixture_only=True).inspect()), 2)
            binding = json.loads((root / "binding.json").read_bytes())
            binding["master_seed"] = 8
            (root / "binding.json").write_bytes(canonical_bytes(binding))
            with self.assertRaises(GatePArchiveError):
                FrozenOutcomeArchive(root, fixture_only=True)

    def test_corrupt_checksum_and_semantically_invalid_rehash_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            archive = FrozenOutcomeArchive(root, fixture_only=True)
            archive.save("V2-001", 1, 1, rows(), PROVENANCE)
            target = root / "chunks/V2-001--g01--r01.json"
            wrapper = json.loads(target.read_bytes())
            wrapper["payload"]["rows"][0]["primary"] = 1.2
            target.write_bytes(canonical_bytes(wrapper))
            with self.assertRaisesRegex(GatePArchiveError, "checksum"):
                FrozenOutcomeArchive(root, fixture_only=True)
            wrapper["payload_sha256"] = hashlib.sha256(canonical_bytes(wrapper["payload"])).hexdigest()
            target.write_bytes(canonical_bytes(wrapper))
            with self.assertRaisesRegex(GatePArchiveError, "scientific outcome"):
                FrozenOutcomeArchive(root, fixture_only=True)

    def test_failed_checkpoint_retained_and_not_replaced(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            archive = FrozenOutcomeArchive(root, fixture_only=True)
            archive.fail("V2-001", 1, 1, "hand-fixture interruption")
            with self.assertRaises(GatePArchiveError):
                archive.save("V2-001", 1, 1, rows(), PROVENANCE)
            with self.assertRaises(GatePArchiveError):
                archive.complete()
            self.assertIn("hand-fixture interruption", (root / "failures/V2-001--g01--r01.json").read_text())

    def test_mismatch_graph_identity_rejected_on_restart(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            archive = FrozenOutcomeArchive(root, fixture_only=True)
            archive.save("V2-001", 1, 1, rows(), PROVENANCE)
            target = root / "chunks/V2-001--g01--r01.json"
            wrapper = json.loads(target.read_bytes())
            wrapper["payload"]["graph_sha256"] = "f" * 64
            wrapper["payload_sha256"] = hashlib.sha256(canonical_bytes(wrapper["payload"])).hexdigest()
            target.write_bytes(canonical_bytes(wrapper))
            with self.assertRaisesRegex(GatePArchiveError, "Graph/hash"):
                FrozenOutcomeArchive(root, fixture_only=True)

    def test_interrupted_temp_file_and_missing_committed_checkpoint(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            archive = FrozenOutcomeArchive(root, fixture_only=True)
            (root / "chunks/.gate-p-interrupted.tmp").write_text("partial", encoding="utf-8")
            with self.assertRaisesRegex(GatePArchiveError, "missing"):
                archive.load_checkpoint("V2-001", 1, 1)
            archive.save("V2-001", 1, 1, rows(), PROVENANCE)
            (root / "chunks/V2-001--g01--r01.json").unlink()
            with self.assertRaisesRegex(GatePArchiveError, "missing"):
                FrozenOutcomeArchive(root, fixture_only=True).load_checkpoint("V2-001", 1, 1)

    def test_wrong_learner_provenance_and_budget_record_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            archive = FrozenOutcomeArchive(Path(directory), fixture_only=True)
            incomplete = {key: value for key, value in PROVENANCE.items() if key != "20"}
            with self.assertRaisesRegex(GatePArchiveError, "provenance"):
                archive.save("V2-001", 1, 1, rows(), incomplete)
            bad = rows()
            bad[0] = replace(bad[0], budget=10)
            with self.assertRaisesRegex(GatePArchiveError, "identity/factors"):
                archive.save("V2-001", 1, 1, bad, PROVENANCE)

    def test_frozen_mismatch_graph_draw_binding(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            archive = FrozenOutcomeArchive(Path(directory), fixture_only=True)
            fixture = [replace(row, cell_id="V2-005",
                               condition_factors=("core", "B_WEAK", "MISSING6", 5, None, None, None))
                       for row in rows()]
            archive.save("V2-005", 1, 1, fixture, PROVENANCE)
            wrapper = json.loads((Path(directory) / "chunks/V2-005--g01--r01.json").read_bytes())
            self.assertEqual(wrapper["payload"]["graph_sha256"],
                             archive.graph_hashes[("MISSING6", 1)])


if __name__ == "__main__":
    unittest.main()
