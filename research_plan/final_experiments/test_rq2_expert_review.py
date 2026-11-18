from __future__ import annotations

import unittest

from research_plan.final_experiments.rq2_expert_review import generate_blinded_review_package


class Rq2ExpertReviewTests(unittest.TestCase):
    def test_generator_selects_strata_and_hides_method_names(self) -> None:
        learners = [
            {
                "learnerId": f"L{index:02d}",
                "totalScore": float(index),
                "rootGaps": ["C01"] if index % 2 == 0 else [],
                "evidence": {"weakConcepts": ["C01"]},
            }
            for index in range(30)
        ]
        paths = {
            learner["learnerId"]: {
                method: ["C01"] for method in ("B0", "B1", "B2", "B3", "PROPOSED")
            }
            for learner in learners
        }
        package, key = generate_blinded_review_package(learners, paths, seed=20260824)
        self.assertEqual(len(package["cases"]), 15)
        self.assertGreaterEqual(sum(bool(case["rootGaps"]) for case in package["cases"]), 5)
        self.assertEqual({case["scoreStratum"] for case in package["cases"]}, {"low", "middle", "high"})
        self.assertNotIn("PROPOSED", str(package))
        self.assertIn("PROPOSED", str(key))
        self.assertEqual(package["requiredExpertCount"], 2)
        self.assertEqual(
            package["evaluationFields"],
            [
                "appropriateness",
                "prerequisite_ordering",
                "personalization_weakness_match",
                "efficiency_path_length_reasonableness",
                "usefulness",
                "overall_rating",
                "preferred_path",
                "comment",
            ],
        )
        self.assertTrue(all(case["preferredPath"] is None for case in package["cases"]))
        self.assertTrue(all(case["comment"] == "" for case in package["cases"]))


if __name__ == "__main__":
    unittest.main()
