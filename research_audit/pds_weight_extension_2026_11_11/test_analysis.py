"""Hand-constructed paired-analysis fixtures; no learner generator is called."""

import unittest

from analysis import cell_means
from bootstrap import bootstrap
from producer import policy_name
from schedule import cells, checkpoints


class SyntheticFixtureArchive:
    def verify_completion(self):
        return None

    def load_payload(self, chunk_id):
        parts = chunk_id.split("--")
        cell_id, graph, rep = parts[0], int(parts[1][1:]), int(parts[2][1:])
        split = "validation"
        records = {}
        for alpha, primary in ((None, .2), (0.0, .2), (.35, .3)):
            records["G-M" if alpha is None else policy_name(alpha)] = {
                "record": {"primary": primary, "primary_reason": None,
                           "true_weak_count": 2, "actual_actions": 2}}
        return {"split": split, "cell_id": cell_id,
                "graph_draw_id": graph, "replication_id": rep,
                "weights": [0.0, .35],
                "traces": [{"learner_id": learner, "policies": records}
                           for learner in range(1, 21)]}


class AnalysisFixtureTests(unittest.TestCase):
    def test_equal_upper_unit_means_for_all_ten_cells(self):
        means, audit = cell_means(SyntheticFixtureArchive(), "validation", (0.0, .35))
        self.assertEqual(audit["checkpoints"], len(checkpoints("validation")))
        self.assertEqual(set(means[.35]), {cell.source_cell_id for cell in cells("validation")})
        for value in means[.35].values():
            self.assertAlmostEqual(value, .1)
        for value in means[0.0].values():
            self.assertEqual(value, 0.0)
        plan, intervals = bootstrap(audit, "validation", (0.0, .35), draws=20)
        self.assertEqual(plan["draws"], 20)
        self.assertEqual(plan["groups"]["B_STRONG--PARTIAL_HIGH9"]["unit"], "G20")
        lo, hi = intervals["weights"]["0.35"]["overall_ci95_unadjusted"]
        self.assertAlmostEqual(lo, .1)
        self.assertAlmostEqual(hi, .1)


if __name__ == "__main__":
    unittest.main()
