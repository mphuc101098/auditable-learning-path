"""Contract tests for the Step 08S blinded expert-review package."""

from __future__ import annotations

import unittest

from research_plan.final_experiments.rq2_expert_review_package import (
    CASE_IDS,
    METHODS,
    build_balanced_blinding,
    build_form_rows,
    scan_text_for_identity_leakage,
)


class ExpertReviewPackageTests(unittest.TestCase):
    def test_blinding_is_deterministic_case_specific_and_balanced(self) -> None:
        first = build_balanced_blinding(CASE_IDS)
        second = build_balanced_blinding(list(CASE_IDS))
        self.assertEqual(first, second)
        self.assertGreater(len({tuple(sorted(mapping.items())) for mapping in first.values()}), 1)

        for method in METHODS:
            counts = {
                label: sum(mapping[method] == label for mapping in first.values())
                for label in ("Path A", "Path B", "Path C")
            }
            self.assertLessEqual(max(counts.values()) - min(counts.values()), 1)

    def test_public_leakage_scan_rejects_method_identity(self) -> None:
        self.assertEqual(scan_text_for_identity_leakage("Anonymous Path A"), [])
        findings = scan_text_for_identity_leakage(
            "B1 Mastery-only and Learner State + Graph + Priority"
        )
        self.assertGreaterEqual(len(findings), 4)

    def test_blank_form_rows_have_expected_shape_and_no_ratings(self) -> None:
        rows = build_form_rows("EXP-01", CASE_IDS)
        self.assertEqual(len(rows["path_ratings"]), 30)
        self.assertEqual(len(rows["case_preferences"]), 10)
        self.assertEqual(len(rows["attestation"]), 1)
        self.assertNotIn("trace_ratings", rows)
        for row in rows["path_ratings"]:
            self.assertEqual(row["appropriateness"], "")
            self.assertEqual(row["overall_quality"], "")
            self.assertEqual(row["trace_clarity"], "")
            self.assertEqual(row["trace_sufficiency"], "")
            self.assertEqual(row["trace_comment"], "")
        for row in rows["case_preferences"]:
            self.assertEqual(row["no_path_needed"], "")

    def test_reviewer_attestation_uses_fast_finish_contract(self) -> None:
        row = build_form_rows("EXP-01", CASE_IDS)["attestation"][0]
        self.assertEqual(
            list(row),
            [
                "reviewer_code",
                "role",
                "domain_expertise",
                "years_relevant_experience",
                "review_date",
                "independent_review",
                "conflict_of_interest",
                "consent_to_anonymized_research_use",
            ],
        )

    def test_zero_weak_case_is_retained_for_no_path_decision(self) -> None:
        preferences = build_form_rows("EXP-01", CASE_IDS)["case_preferences"]
        control = next(row for row in preferences if row["case_id"] == "SYN2-041")
        self.assertIn("no_path_needed", control)
        self.assertEqual(control["preferred_path"], "")
        self.assertEqual(control["no_path_needed"], "")


if __name__ == "__main__":
    unittest.main()
