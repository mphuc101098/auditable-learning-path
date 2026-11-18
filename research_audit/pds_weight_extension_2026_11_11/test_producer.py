"""Inert input-injection tests for the extension producer."""

import tempfile
import unittest
from pathlib import Path

from simulation_v2.contracts import LatentState, LearnerParameters, ObservedResponses
from simulation_v2.graph import DecisionGraph
from simulation_v2.gate_p_preflight import GRAPH_FILE, GRAPH_SHA
from simulation_v2.graph import load_decision_graph
from simulation_v2.preexecution_producer import SuppliedLearner
from simulation_v2.rng import Streams

from producer import policy_name, produce_checkpoint
from archive import ExtensionArchive
from schedule import ExtensionCell
from selection import WEIGHTS


class ProducerFixtureTests(unittest.TestCase):
    def setUp(self):
        self.graph = DecisionGraph(frozenset(("A", "B", "C")), frozenset((("A", "C"),)))
        self.cell = ExtensionCell("V2-001", "PDS-VALIDATION-V2-001", "A0", "NONE", 5, "validation")
        self.item = SuppliedLearner(
            1, LatentState({"A": .2, "B": .3, "C": .4}),
            ObservedResponses({key: (False,) * 6 for key in self.graph.nodes}),
            LearnerParameters({key: 1.0 for key in self.graph.nodes}, 1.0),
        )

    def test_paired_policy_results_share_input_and_zero_matches_control(self):
        result = produce_checkpoint(self.cell, 1, 1, (self.item,), self.graph, None,
                                    Streams(20261111), expected_learners=1)
        self.assertEqual(len(result["traces"]), 1)
        policies = result["traces"][0]["policies"]
        self.assertEqual(len(policies), len(WEIGHTS) + 1)
        self.assertEqual(policies["G-M"]["path"], policies[policy_name(0.0)]["path"])
        self.assertEqual(policies["G-M"]["record"]["primary"],
                         policies[policy_name(0.0)]["record"]["primary"])

    def test_wrong_learner_count_is_rejected(self):
        with self.assertRaises(ValueError):
            produce_checkpoint(self.cell, 1, 1, (self.item,), self.graph, None,
                               Streams(20261111))

    def test_heldout_policy_subset_has_no_grid_search_arms(self):
        result = produce_checkpoint(self.cell, 1, 1, (self.item,), self.graph, None,
                                    Streams(20261112), expected_learners=1,
                                    weights=(0.0, .35))
        self.assertEqual(set(result["traces"][0]["policies"]),
                         {"G-M", policy_name(0.0), policy_name(.35)})

    def test_full_domain_hand_constructed_checkpoint_and_backups(self):
        graph = load_decision_graph(GRAPH_FILE, GRAPH_SHA)
        nodes = sorted(graph.nodes)
        supplied = tuple(SuppliedLearner(
            learner, LatentState({node: .2 for node in nodes}),
            ObservedResponses({node: (False,) * 6 for node in nodes}),
            LearnerParameters({node: 1.0 for node in nodes}, 1.0),
        ) for learner in range(1, 21))
        payload = produce_checkpoint(self.cell, 1, 1, supplied, graph, None,
                                     Streams(7))
        chunk_id = f"{self.cell.cell_id}--g01--r01"
        payload["chunk_id"] = chunk_id
        with tempfile.TemporaryDirectory() as root:
            root = Path(root)
            archive = ExtensionArchive(root / "archive", root / "backup", {
                "schema": "pds-extension-binding-v1", "expected_ids": [chunk_id],
                "fixture_only": True,
            })
            archive.save(chunk_id, payload)
            archive.backup(chunk_id)
            archive.complete()
            self.assertEqual(len(archive.load_payload(chunk_id)["traces"]), 20)


if __name__ == "__main__":
    unittest.main()
