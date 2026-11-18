from __future__ import annotations

import json
import unittest
from pathlib import Path

from research_plan.final_experiments.rq2_learner_state import (
    LearnerStateContractError,
    load_response_rows,
    materialize_learner_states,
)


class Rq2LearnerStateTests(unittest.TestCase):
    def setUp(self) -> None:
        self.config = {
            "schemaVersion": "1.0.0",
            "estimator": "fixed_bkt",
            "estimatorVersion": "bkt-graph-v1",
            "parameters": {
                "initialMastery": 0.30,
                "learn": 0.09,
                "guess": 0.20,
                "slip": 0.10,
            },
            "statusThresholds": {"developing": 0.50, "strong": 0.80},
            "ordering": ["event_time", "raw_event_no", "question_position", "item_id"],
            "mappingVersion": "historical-pack-1.0.0-adjudicated-step02",
            "expectedConceptIds": ["C01", "C21"],
            "expectedLearnerCount": 1,
            "excludedItemIds": ["Q017", "Q026"],
            "requiredRemaps": {"Q005": "C21"},
            "missingConceptPolicy": "error",
            "roundingDecimals": 12,
            "sourceResponseSha256": "a" * 64,
            "instrumentSha256": "b" * 64,
            "graphSha256": "c" * 64,
        }
        self.rows = [
            {
                "student_id": "L1",
                "attempt_id": "A1",
                "question_position": "1",
                "item_id": "Q001",
                "correct": "1",
                "concept_id": "C01",
                "event_time": "2026-08-06 10:00:00",
                "included_in_final_scoring": "true",
                "raw_event_no": "2",
                "raw_lms_record_id": "R1",
            },
            {
                "student_id": "L1",
                "attempt_id": "A1",
                "question_position": "5",
                "item_id": "Q005",
                "correct": "0",
                "concept_id": "C21",
                "event_time": "2026-08-06 10:00:05",
                "included_in_final_scoring": "true",
                "raw_event_no": "6",
                "raw_lms_record_id": "R2",
            },
        ]

    def test_transformer_is_deterministic_and_auditable(self) -> None:
        first = materialize_learner_states(self.rows, self.config)
        second = materialize_learner_states(list(reversed(self.rows)), self.config)
        self.assertEqual(first, second)
        self.assertEqual(first["learnerCount"], 1)
        self.assertEqual(first["conceptCount"], 2)
        learner = first["learners"][0]
        self.assertEqual(set(learner["mastery"]), {"C01", "C21"})
        states = {row["conceptId"]: row for row in learner["conceptStates"]}
        self.assertEqual(states["C01"]["evidenceCount"], 1)
        self.assertEqual(states["C21"]["orderedEvidence"][0]["itemId"], "Q005")
        self.assertEqual(states["C21"]["sourceResponseSha256"], "a" * 64)
        self.assertEqual(states["C21"]["instrumentSha256"], "b" * 64)

    def test_excluded_item_and_wrong_required_remap_fail_closed(self) -> None:
        excluded = [{**self.rows[0], "item_id": "Q017"}, self.rows[1]]
        with self.assertRaisesRegex(LearnerStateContractError, "excluded item"):
            materialize_learner_states(excluded, self.config)
        wrong_remap = [self.rows[0], {**self.rows[1], "concept_id": "C01"}]
        with self.assertRaisesRegex(LearnerStateContractError, "required remap"):
            materialize_learner_states(wrong_remap, self.config)

    def test_missing_concept_fails_closed(self) -> None:
        with self.assertRaisesRegex(LearnerStateContractError, "missing concept evidence"):
            materialize_learner_states(self.rows[:1], self.config)

    def test_verified_real_cohort_contract_is_49_by_28(self) -> None:
        repo = Path(__file__).resolve().parents[2]
        config = json.loads(
            (repo / "final_research" / "rq2" / "rq2_learner_state_config.json").read_text(
                encoding="utf-8"
            )
        )
        rows = load_response_rows(
            repo / "final_research" / "rq2" / "real_cohort" / "responses_rq2_scoring_148.csv"
        )
        payload = materialize_learner_states(rows, config)
        self.assertEqual(payload["learnerCount"], 49)
        self.assertEqual(payload["conceptCount"], 28)
        self.assertEqual(len(payload["learners"]), 49)
        self.assertTrue(all(len(row["conceptStates"]) == 28 for row in payload["learners"]))
        self.assertTrue(
            all(
                set(row["mastery"]) == set(config["expectedConceptIds"])
                for row in payload["learners"]
            )
        )


if __name__ == "__main__":
    unittest.main()
