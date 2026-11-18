"""Inert checks for the original PDS policy on a micro coefficient grid."""

import unittest

from simulation_v2.contracts import EstimatedMastery, EstimatedWeakSet, PolicyView
from simulation_v2.graph import DecisionGraph
from simulation_v2.policies import full_path

from offline_development import BETAS, candidate_path
from path_breakpoints import first_crossover
from weighted_policy import weighted_path


class FineGridTests(unittest.TestCase):
    def setUp(self):
        graph = DecisionGraph(frozenset({"A", "B", "C"}), frozenset({("A", "C")}))
        mastery = EstimatedMastery({"A": .1, "B": .2, "C": .3})
        self.view = PolicyView(mastery, EstimatedWeakSet(frozenset({"B", "C"})), graph)

    def test_zero_is_graph_filtered_mastery(self):
        self.assertEqual(candidate_path(self.view, 0), full_path("G-M", self.view))

    def test_positive_pds_can_change_order(self):
        self.assertEqual(candidate_path(self.view, 0).concepts, ("B", "C"))
        self.assertEqual(candidate_path(self.view, .02).concepts, ("B", "C"))
        self.assertNotIn("A", candidate_path(self.view, .02).concepts)

    def test_reference_equivalence_remains_outside_new_grid(self):
        self.assertEqual(weighted_path(self.view, .35), full_path("P", self.view))
        with self.assertRaises(ValueError):
            candidate_path(self.view, .35)

    def test_grid_is_fixed_and_nonnegative(self):
        self.assertEqual(BETAS, (0, .0001, .0005, .001, .0025, .005, .01, .015, .02))

    def test_first_breakpoint_matches_path_change(self):
        self.assertAlmostEqual(first_crossover(self.view), 1 / 9)
        self.assertEqual(weighted_path(self.view, .11), full_path("G-M", self.view))
        self.assertNotEqual(weighted_path(self.view, .12), full_path("G-M", self.view))

    def test_equal_mastery_can_have_zero_breakpoint(self):
        view = PolicyView(EstimatedMastery({"A": .1, "B": .2, "C": .2}),
                          EstimatedWeakSet(frozenset({"B", "C"})), self.view.decision_graph)
        self.assertEqual(first_crossover(view), 0)
        self.assertNotEqual(weighted_path(view, .0001), full_path("G-M", view))


if __name__ == "__main__":
    unittest.main()
