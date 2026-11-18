from __future__ import annotations

import unittest
from pathlib import Path


REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
RAW_PATH = Path(r"artifacts/local")
INSTRUMENT_PATH = (
    REPOSITORY_ROOT
    / "final_research/rq2/adjudicated/historical_pack_1_adjudicated.json"
)


@unittest.skipUnless(RAW_PATH.is_file(), "candidate source is unavailable")
class Rq2CaseStudyEvidenceTests(unittest.TestCase):
    def test_unresolved_source_never_yields_an_eligible_case(self) -> None:
        from research_plan.final_experiments.rq2_case_study_evidence import (
            audit_candidate_attempts,
        )

        result = audit_candidate_attempts(
            raw_path=RAW_PATH,
            instrument_path=INSTRUMENT_PATH,
            provenance_class="UNRESOLVED",
        )
        rows = result["attempts"]
        self.assertEqual(len(rows), 52)
        self.assertEqual(sum(row["technically_complete"] for row in rows), 49)
        self.assertEqual(sum(row["eligible"] for row in rows), 0)
        self.assertTrue(
            all("PROVENANCE_UNRESOLVED" in row["eligibility_reasons"] for row in rows)
        )

    def test_completed_attempts_bind_the_frozen_instrument_without_rewriting(self) -> None:
        from research_plan.final_experiments.rq2_case_study_evidence import (
            audit_candidate_attempts,
        )

        before = RAW_PATH.read_bytes()
        result = audit_candidate_attempts(
            raw_path=RAW_PATH,
            instrument_path=INSTRUMENT_PATH,
            provenance_class="UNRESOLVED",
        )
        completed = [row for row in result["attempts"] if row["technically_complete"]]
        self.assertEqual(len(completed), 49)
        for row in completed:
            self.assertEqual(row["raw_item_count"], 150)
            self.assertEqual(row["recognized_item_count"], 150)
            self.assertEqual(row["missing_item_count"], 0)
            self.assertEqual(row["duplicate_item_count"], 0)
            self.assertEqual(row["excluded_item_count"], 2)
            self.assertEqual(row["potentially_scorable_item_count"], 148)
            self.assertEqual(row["ordering_source"], "event_time,event_no,question_position,item_id")
        self.assertEqual(RAW_PATH.read_bytes(), before)

    def test_multiple_attempts_are_reported_without_selecting_one(self) -> None:
        from research_plan.final_experiments.rq2_case_study_evidence import (
            audit_candidate_attempts,
        )

        result = audit_candidate_attempts(
            raw_path=RAW_PATH,
            instrument_path=INSTRUMENT_PATH,
            provenance_class="UNRESOLVED",
        )
        self.assertEqual(result["multipleAttemptLearnerCount"], 0)
        self.assertEqual(result["attemptSelectionApplied"], False)

    def test_wrong_raw_fingerprint_fails_closed(self) -> None:
        from research_plan.final_experiments.rq2_case_study_evidence import (
            audit_candidate_attempts,
        )

        with self.assertRaisesRegex(ValueError, "raw source SHA-256 mismatch"):
            audit_candidate_attempts(
                raw_path=RAW_PATH,
                instrument_path=INSTRUMENT_PATH,
                provenance_class="UNRESOLVED",
                expected_raw_sha256="0" * 64,
            )


if __name__ == "__main__":
    unittest.main()
