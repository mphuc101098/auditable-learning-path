from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from research_plan.final_experiments.protocol_gate import ProtocolGateError


class Rq2Step07ExpertPackageTests(unittest.TestCase):
    def test_scale_amendment_requires_exact_hash_and_human_approval(self) -> None:
        from research_plan.final_experiments.rq2_step07_expert_package import (
            validate_scale_amendment,
        )

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "scale.md"
            path.write_text("HUMAN DECISION = APPROVE_EXPERT_SCALE_ANCHORS_V1", encoding="utf-8")
            with self.assertRaisesRegex(ProtocolGateError, "BREAK-07R-AMENDMENT"):
                validate_scale_amendment(path, "0" * 64)

    def test_scale_amendment_accepts_approved_dimension_headings(self) -> None:
        from research_plan.final_experiments.rq2_step07_expert_package import (
            validate_scale_amendment,
        )

        text = "\n".join(
            (
                "## 3. APPROPRIATENESS - 1 to 5",
                "## 4. PREREQUISITE ORDERING - 1 to 5",
                "## 5. PERSONALIZATION / WEAKNESS MATCH - 1 to 5",
                "## 6. EFFICIENCY / PATH-LENGTH REASONABLENESS - 1 to 5",
                "## 7. USEFULNESS - 1 to 5",
                "## 8. OVERALL RATING - 1 to 5",
                "1 = weakest anchor",
                "2 = weak anchor",
                "3 = neutral anchor",
                "4 = strong anchor",
                "5 = strongest anchor",
                "HUMAN DECISION = APPROVE_EXPERT_SCALE_ANCHORS_V1",
            )
        )
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "scale.md"
            path.write_text(text, encoding="utf-8")
            from research_plan.final_experiments.rq2_step07_expert_package import sha256_file

            expected_hash = sha256_file(path)
            self.assertEqual(validate_scale_amendment(path, expected_hash), text)

    def test_reviewer_rows_are_blank_and_cover_five_paths_per_case(self) -> None:
        from research_plan.final_experiments.rq2_step07_expert_package import (
            JUDGMENT_FIELDS,
            build_reviewer_rows,
        )

        cases = [
            {
                "caseId": f"CASE-{index:03d}",
                "scoreStratum": "low",
                "paths": [
                    {"label": f"Path {letter}", "conceptPath": ["C01"]}
                    for letter in "ABCDE"
                ],
            }
            for index in range(1, 16)
        ]
        rows = build_reviewer_rows("EXP-01", cases, {"C01": "HTML structure"})
        self.assertEqual(len(rows), 91)
        self.assertEqual(sum(row["row_type"] == "PATH_RATING" for row in rows), 75)
        self.assertEqual(sum(row["row_type"] == "CASE_PREFERENCE" for row in rows), 15)
        self.assertEqual(sum(row["row_type"] == "ATTESTATION" for row in rows), 1)
        self.assertTrue(all(not row[field] for row in rows for field in JUDGMENT_FIELDS))

    def test_leakage_scan_rejects_method_and_outcome_names(self) -> None:
        from research_plan.final_experiments.rq2_step07_expert_package import assert_no_leakage

        assert_no_leakage("Path A | C01 HTML structure")
        with self.assertRaisesRegex(ProtocolGateError, "BREAK-07R-BLINDING"):
            assert_no_leakage("This is the PROPOSED winner")
        with self.assertRaisesRegex(ProtocolGateError, "BREAK-07R-BLINDING"):
            assert_no_leakage("Priority contribution = SUPPORTED")

    def test_blind_key_must_map_each_case_label_once(self) -> None:
        from research_plan.final_experiments.rq2_step07_expert_package import (
            validate_blind_key,
        )

        cases = [
            {
                "caseId": "CASE-001",
                "paths": [{"label": f"Path {letter}"} for letter in "ABCDE"],
            }
        ]
        key = {
            "cases": [
                {
                    "caseId": "CASE-001",
                    "labelToMethod": dict(zip((f"Path {letter}" for letter in "ABCDE"), ("B0", "B1", "B2", "B3", "PROPOSED"))),
                    "sourceRecords": {f"Path {letter}": {"sha256": "a" * 64} for letter in "ABCDE"},
                }
            ]
        }
        validate_blind_key(cases, key)
        key["cases"][0]["labelToMethod"].pop("Path E")
        with self.assertRaisesRegex(ProtocolGateError, "BREAK-07R-OUTPUT"):
            validate_blind_key(cases, key)


if __name__ == "__main__":
    unittest.main()
