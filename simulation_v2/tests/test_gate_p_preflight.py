"""Graph-only preflight fixtures; never load the 28-node research Graph here."""

from __future__ import annotations

import unittest

from simulation_v2.gate_p_preflight import GatePPreflightError, _closure, _payload
from simulation_v2.graph import DecisionGraph, transform
from simulation_v2.rng import Streams, canonical_bytes


class GatePPreflightFixtureTests(unittest.TestCase):
    def test_toy_graph_record_serialization_and_replay(self) -> None:
        nodes = frozenset("ABCDE")
        source = DecisionGraph(nodes, frozenset((a, b) for a in nodes for b in nodes if a < b))
        first_graph, first_record = transform(source, "MISSING6", 1, Streams(17))
        replay_graph, replay_record = transform(source, "MISSING6", 1, Streams(17))
        first = _payload(source, first_graph, first_record, None)
        replay = _payload(source, replay_graph, replay_record, None)
        self.assertEqual(canonical_bytes(first), canonical_bytes(replay))
        self.assertEqual(first["accepted_count"], 6)
        self.assertEqual(len(first["direct_removed"]), 6)
        self.assertEqual(first["nodes"], sorted(nodes))

    def test_independent_graph_checker_rejects_cycle(self) -> None:
        with self.assertRaisesRegex(GatePPreflightError, "cycle"):
            _closure({"A", "B"}, {("A", "B"), ("B", "A")})
        self.assertEqual(_closure({"A", "B", "C"}, {("A", "B"), ("B", "C")}),
                         {("A", "B"), ("B", "C"), ("A", "C")})


if __name__ == "__main__":
    unittest.main()
