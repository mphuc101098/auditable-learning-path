from __future__ import annotations

import unittest
from collections import Counter
from pathlib import Path

from research_plan.final_experiments.rq2_real_cohort import (
    EXPECTED_INSTRUMENT_SHA256,
    EXPECTED_RAW_SHA256,
    build_real_cohort,
    read_csv_rows,
    validate_event_semantics,
)


REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
RAW_PATH = Path(r"artifacts/local")
INSTRUMENT_PATH = (
    REPOSITORY_ROOT
    / "final_research/rq2/adjudicated/historical_pack_1_adjudicated.json"
)
GRAPH_PATH = (
    REPOSITORY_ROOT
    / "final_research/rq2/adjudicated/knowledge_graph_adjudicated.json"
)


@unittest.skipUnless(RAW_PATH.is_file(), "exact real-cohort candidate is unavailable")
class Rq2RealCohortIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.result = build_real_cohort(
            raw_path=RAW_PATH,
            instrument_path=INSTRUMENT_PATH,
            graph_path=GRAPH_PATH,
        )

    def test_exact_raw_fingerprint_and_profile(self) -> None:
        audit = self.result["rawAudit"]
        self.assertEqual(audit["rawSha256"], EXPECTED_RAW_SHA256)
        self.assertEqual(audit["rawEventCount"], 9033)
        self.assertEqual(audit["learnerCount"], 52)
        self.assertEqual(audit["attemptCount"], 52)
        self.assertEqual(audit["eventTypeDistribution"]["answer"], 7632)
        self.assertEqual(audit["eventTypeDistribution"]["answer_change"], 702)
        self.assertEqual(audit["eventTypeDistribution"]["mark_for_review"], 589)
        self.assertEqual(audit["eventTypeDistribution"]["attempt_start"], 52)
        self.assertEqual(audit["eventTypeDistribution"]["attempt_submit"], 49)
        self.assertEqual(audit["eventTypeDistribution"]["tab_switch"], 9)
        self.assertEqual(audit["questionPositionCoverage"], {
            "count": 150,
            "minimum": 1,
            "maximum": 150,
            "positionToItemIsUnique": True,
        })
        self.assertEqual(audit["columnTypes"]["event_no"], "integer")
        self.assertEqual(audit["columnTypes"]["event_time"], "ISO-8601 datetime")

    def test_event_semantics_are_deterministic(self) -> None:
        semantics = self.result["eventSemantics"]
        self.assertTrue(semantics["oneAnswerPerAttemptItem"])
        self.assertTrue(semantics["answerChangeFinalMatchesAnswer"])
        self.assertEqual(semantics["answerChangeCount"], 702)
        self.assertEqual(semantics["answerChangeMismatchCount"], 0)
        self.assertEqual(semantics["duplicateAnswerPairCount"], 0)

    def test_primary_complete_case_counts(self) -> None:
        primary = self.result["primaryCohort"]
        self.assertEqual(primary["learnerCount"], 49)
        self.assertEqual(primary["attemptCount"], 49)
        self.assertEqual(primary["historicalResponseCount"], 7350)
        self.assertEqual(primary["finalScoringResponseCount"], 7252)
        self.assertEqual(primary["inProgressAttemptCount"], 2)
        self.assertEqual(primary["abandonedAttemptCount"], 1)
        completion = self.result["qualityAudit"]["answeredItemCountByLearner"]
        self.assertEqual(Counter(completion.values()), Counter({150: 49, 137: 1, 130: 1, 15: 1}))

    def test_instrument_exclusions_remaps_and_answer_key_are_applied(self) -> None:
        self.assertEqual(self.result["instrument"]["sha256"], EXPECTED_INSTRUMENT_SHA256)
        historical = self.result["historicalResponses"]
        scoring = self.result["scoringResponses"]
        excluded = [row for row in historical if row["item_id"] in {"Q017", "Q026"}]
        self.assertEqual(len(excluded), 98)
        self.assertTrue(all(row["included_in_final_scoring"] == "false" for row in excluded))
        self.assertFalse(any(row["item_id"] in {"Q017", "Q026"} for row in scoring))
        self.assertEqual({row["concept_id"] for row in scoring if row["item_id"] == "Q005"}, {"C21"})
        self.assertEqual({row["concept_id"] for row in scoring if row["item_id"] == "Q125"}, {"C25"})
        self.assertTrue(all(row["correct"] in {"0", "1"} for row in historical))

    def test_all_primary_learners_cover_all_28_concepts(self) -> None:
        coverage = self.result["conceptCoverage"]
        self.assertEqual(coverage["globalConceptCount"], 28)
        self.assertTrue(coverage["allGraphConceptsRepresented"])
        self.assertEqual(coverage["learnersWithMissingConcepts"], {})
        self.assertTrue(all(len(counts) == 28 for counts in coverage["responsesPerLearnerConcept"].values()))

    def test_wrong_raw_fingerprint_fails_closed(self) -> None:
        with self.assertRaisesRegex(ValueError, "raw source SHA-256 mismatch"):
            build_real_cohort(
                raw_path=RAW_PATH,
                instrument_path=INSTRUMENT_PATH,
                graph_path=GRAPH_PATH,
                expected_raw_sha256="0" * 64,
            )


class Rq2RealCohortSemanticsTests(unittest.TestCase):
    def test_answer_change_mismatch_fails_closed(self) -> None:
        rows = [
            {
                "attempt_id": "A1",
                "item_id": "Q001",
                "event_type": "answer",
                "value": "A",
            },
            {
                "attempt_id": "A1",
                "item_id": "Q001",
                "event_type": "answer_change",
                "value": "B->C",
            },
        ]
        with self.assertRaisesRegex(ValueError, "answer_change final value"):
            validate_event_semantics(rows)

    @unittest.skipUnless(RAW_PATH.is_file(), "exact real-cohort candidate is unavailable")
    def test_raw_file_remains_read_only_input(self) -> None:
        before = RAW_PATH.read_bytes()
        read_csv_rows(RAW_PATH)
        self.assertEqual(RAW_PATH.read_bytes(), before)


if __name__ == "__main__":
    unittest.main()
