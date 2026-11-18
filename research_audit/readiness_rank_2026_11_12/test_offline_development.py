"""Inert policy tests; no research learner generation or archive writes."""

import unittest

from simulation_v2.contracts import EstimatedMastery, EstimatedWeakSet, PolicyView
from simulation_v2.graph import DecisionGraph
from simulation_v2.policies import full_path

from offline_development import readiness_path


class ReadinessPathTests(unittest.TestCase):
    def setUp(self):
        graph = DecisionGraph(frozenset({"A", "B", "C"}), frozenset({("A", "C")}))
        mastery = EstimatedMastery({"A": .15, "B": .32, "C": .20})
        self.view = PolicyView(mastery, EstimatedWeakSet(frozenset({"B", "C"})), graph)

    def test_zero_matches_graph_mastery(self):
        self.assertEqual(readiness_path(self.view, 0), full_path("G-M", self.view))

    def test_parent_readiness_can_change_rank_without_inserting_parent(self):
        self.assertEqual(readiness_path(self.view, 0).concepts, ("C", "B"))
        self.assertEqual(readiness_path(self.view, .35).concepts, ("B", "C"))
        self.assertNotIn("A", readiness_path(self.view, .35).concepts)

    def test_full_weak_ancestor_order(self):
        graph = DecisionGraph(frozenset({"A", "B", "C"}),
                              frozenset({("A", "B"), ("B", "C")}))
        view = PolicyView(EstimatedMastery({"A": .8, "B": .9, "C": .1}),
                          EstimatedWeakSet(frozenset({"A", "C"})), graph)
        self.assertEqual(readiness_path(view, .7).concepts, ("A", "C"))

    def test_rejects_unplanned_weight(self):
        with self.assertRaises(ValueError):
            readiness_path(self.view, 1.0)


if __name__ == "__main__":
    unittest.main()
