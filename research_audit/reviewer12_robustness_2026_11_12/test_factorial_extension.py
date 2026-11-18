"""Inert fixture tests; these do not run a research checkpoint."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from research_audit.pds_weight_extension_2026_11_11.archive import ExtensionArchive
from simulation_v2.graph import DecisionGraph
from simulation_v2.rng import Streams

from research_audit.reviewer12_robustness_2026_11_12.factorial_extension import (
    Cell, Profile, cells, checkpoint_id, expected_ids, produce_checkpoint, profiles,
)
from research_audit.reviewer12_robustness_2026_11_12.summarize_factorial import summaries


class FactorialFixtureTests(unittest.TestCase):
    @staticmethod
    def graph() -> DecisionGraph:
        nodes = frozenset(f"T{i:02}" for i in range(28))
        edges = frozenset((f"T{i:02}", f"T{i + 1:02}") for i in range(27))
        return DecisionGraph(nodes, edges)

    def test_schedule_is_exact_and_unique(self) -> None:
        self.assertEqual(len(profiles()), 9)
        self.assertEqual(len(cells()), 10)
        self.assertEqual(len(expected_ids()), 7200)
        self.assertEqual(len(set(expected_ids())), 7200)
        self.assertEqual({p.noise_sd for p in profiles()}, {.005, .01, .02})

    def test_budget_pair_reuses_learner_inputs(self) -> None:
        graph = self.graph()
        streams = Streams(777)
        profile = profiles()[0]
        low = produce_checkpoint(profile, cells()[0], 1, 1, graph, None, streams, learners=2)
        high = produce_checkpoint(profile, cells()[1], 1, 1, graph, None, streams, learners=2)
        for left, right in zip(low["traces"], high["traces"], strict=True):
            self.assertEqual(left["baseline"], right["baseline"])
            self.assertEqual(left["observations"], right["observations"])
            self.assertEqual(left["mastery"], right["mastery"])
            self.assertEqual(set(left["policies"]), {"B1", "B3", "P", "G-M"})
            self.assertEqual({v["record"]["primary_reason"] for v in left["policies"].values()},
                             {v["record"]["primary_reason"] for v in right["policies"].values()})

    def test_common_baseline_across_factorial_profiles(self) -> None:
        graph = self.graph()
        streams = Streams(777)
        low = produce_checkpoint(profiles()[1], cells()[0], 1, 1, graph, None, streams, learners=1)
        high = produce_checkpoint(profiles()[-1], cells()[0], 1, 1, graph, None, streams, learners=1)
        self.assertEqual(low["traces"][0]["baseline"], high["traces"][0]["baseline"])
        self.assertEqual(low["traces"][0]["parameters"], high["traces"][0]["parameters"])

    def test_unknown_profile_and_graph_rejected(self) -> None:
        graph = self.graph()
        streams = Streams(777)
        with self.assertRaisesRegex(ValueError, "checkpoint factors"):
            produce_checkpoint(Profile("UNFROZEN", .09, 1.2, .01), cells()[0],
                               1, 1, graph, None, streams, learners=1)
        with self.assertRaisesRegex(ValueError, "environment Graph"):
            produce_checkpoint(profiles()[0], cells()[2], 1, 1,
                               graph, None, streams, learners=1)

    def test_write_once_and_two_backups(self) -> None:
        profile, cell = profiles()[0], cells()[0]
        cid = checkpoint_id(profile, cell, 1, 1)
        payload = produce_checkpoint(profile, cell, 1, 1, self.graph(), None,
                                     Streams(777), learners=1)
        payload["chunk_id"] = cid
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            archive = ExtensionArchive(root / "archive", root / "backup", {
                "schema": "pds-extension-binding-v1", "expected_ids": [cid],
                "fixture": True,
            })
            archive.save(cid, payload)
            archive.backup(cid)
            self.assertEqual(archive.load_payload(cid), payload)
            self.assertTrue(archive.complete())
            archive.verify_completion()
            with self.assertRaisesRegex(Exception, "immutable"):
                archive.save(cid, payload)

    def test_factorial_interaction_sign_and_inventory(self) -> None:
        rows = []
        for profile in profiles():
            for cell in cells():
                high_eta = profile.eta == .16
                high_noise = profile.noise_sd == .02
                value = 1.0 if high_eta and high_noise else 0.0
                for contrast in ("P-G-M", "P-B3", "B3-B1"):
                    rows.append({"profile": profile.profile_id, "cell": cell.source_id,
                                 "contrast": contrast, "mean": value})
        result = summaries(rows)
        self.assertEqual(len(result["profile_summary"]), 27)
        self.assertEqual(len(result["cell_interactions"]), 120)
        eta_noise = [item for item in result["interaction_summary"]
                     if item["contrast"] == "P-G-M" and item["interaction"] == "etaxnoise"]
        self.assertEqual(eta_noise[0]["equal_ten_cell_mean"], 1.0)


if __name__ == "__main__":
    unittest.main()
