from __future__ import annotations

import unittest

from research_plan.final_experiments.rq2_methods import HardGraph
from research_plan.final_experiments.rq2_sensitivity import run_priority_sensitivity


class Rq2SensitivityTests(unittest.TestCase):
    def test_default_weight_is_identical_to_itself(self) -> None:
        graph = HardGraph.from_relations(
            concepts={"A", "B", "C"},
            relations=[("A", "C", "prerequisite")],
        )
        learners = [{"learnerId": "L1", "mastery": {"A": 0.4, "B": 0.2, "C": 0.3}, "weakConcepts": ["A", "B", "C"]}]
        rows = run_priority_sensitivity(learners, graph)
        default = next(row for row in rows if row["weight"] == 0.35)
        self.assertEqual(default["spearman"], 1.0)
        self.assertEqual(default["jaccard_at_5"], 1.0)
        self.assertEqual(default["path_order_stability"], 1.0)
        self.assertEqual({row["weight"] for row in rows}, {0.0, 0.175, 0.35, 0.525, 0.70})


if __name__ == "__main__":
    unittest.main()
