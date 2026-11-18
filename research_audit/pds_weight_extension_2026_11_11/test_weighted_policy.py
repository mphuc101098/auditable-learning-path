"""Small hand-constructed fixture tests; no research learners or outcomes."""

import unittest

from simulation_v2.contracts import ContractError, EstimatedMastery, EstimatedWeakSet, PolicyView
from simulation_v2.graph import DecisionGraph
from simulation_v2.policies import full_path

from weighted_policy import weighted_path


class WeightedPathFixtureTests(unittest.TestCase):
    def setUp(self):
        graph = DecisionGraph(
            frozenset(('A', 'B', 'C', 'D')),
            frozenset((('A', 'C'), ('B', 'C'), ('C', 'D'))),
        )
        mastery = EstimatedMastery({'A': .2, 'B': .4, 'C': .3, 'D': .1})
        self.view = PolicyView(mastery, EstimatedWeakSet(frozenset(graph.nodes)), graph)

    def test_zero_matches_graph_filtered_mastery(self):
        self.assertEqual(weighted_path(self.view, 0), full_path('G-M', self.view))

    def test_reference_matches_frozen_p(self):
        self.assertEqual(weighted_path(self.view, .35), full_path('P', self.view))

    def test_all_grid_weights_preserve_weak_ancestor_order(self):
        for alpha in (0, .175, .35, .525, .70):
            path = weighted_path(self.view, alpha).concepts
            self.assertEqual(set(path), set(self.view.weak.concepts))
            self.assertLess(path.index('A'), path.index('C'))
            self.assertLess(path.index('B'), path.index('C'))
            self.assertLess(path.index('C'), path.index('D'))

    def test_rejects_invalid_weight(self):
        for alpha in (-.01, float('nan'), float('inf'), True, '0.35'):
            with self.subTest(alpha=alpha), self.assertRaises(ContractError):
                weighted_path(self.view, alpha)


if __name__ == '__main__':
    unittest.main()
