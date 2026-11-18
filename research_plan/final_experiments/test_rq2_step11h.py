from __future__ import annotations

import unittest
from pathlib import Path

from research_plan.final_experiments.rq2_step11g import load_frozen_inputs
from research_plan.final_experiments.rq2_step11h import (
    SPECIAL_CASES,
    OPTION_B_MAX_OUTPUT_TOKENS,
    OPTION_C_MAX_OUTPUT_TOKENS,
    Step11HError,
    audit_explanation,
    build_option_b_input,
    build_option_c_input,
    build_structured_case,
    classify_added_concept,
    compare_paths,
    make_option_a,
    option_b_response_schema,
    option_c_response_schema,
    validate_option_b_output,
)


ROOT = Path(__file__).resolve().parents[2]


class Step11HContractsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.inputs = load_frozen_inputs(ROOT)

    def test_special_cases_are_preselected_and_keep_expected_shapes(self) -> None:
        self.assertEqual(SPECIAL_CASES, ("SYN2-041", "SYN2-005", "SYN2-095"))
        self.assertTrue(set(SPECIAL_CASES).issubset(self.inputs.selected_case_ids))
        cases = {case_id: build_structured_case(self.inputs, case_id) for case_id in SPECIAL_CASES}
        self.assertEqual(cases["SYN2-041"]["weak_concepts"], [])
        self.assertEqual(cases["SYN2-041"]["p_path"], [])
        self.assertEqual(cases["SYN2-005"]["p_path"], ["C19", "C28", "C09"])
        self.assertEqual(len(cases["SYN2-095"]["weak_concepts"]), 27)
        self.assertLessEqual(len(cases["SYN2-095"]["p_path"]), 28)

    def test_option_a_is_deterministic_and_contains_actual_explanation(self) -> None:
        case = build_structured_case(self.inputs, "SYN2-005")
        first = make_option_a(case, self.inputs.concepts)
        second = make_option_a(case, self.inputs.concepts)
        self.assertEqual(first, second)
        self.assertEqual(first["learning_path"], case["p_path"])
        self.assertEqual(first["weak_concepts"], case["weak_concepts"])
        self.assertTrue(first["explanation"].strip())
        self.assertEqual(first["decision_source"], "frozen_P")

    def test_option_b_input_contains_structured_artifact_but_no_raw_evidence(self) -> None:
        case = build_structured_case(self.inputs, "SYN2-005")
        payload = build_option_b_input(case, self.inputs.concepts)
        self.assertEqual(payload["learning_path"], case["p_path"])
        self.assertEqual(payload["weak_concepts"], case["weak_concepts"])
        serialized = str(payload).lower()
        self.assertNotIn("question_id", serialized)
        self.assertNotIn("selected_option", serialized)

    def test_option_b_validator_rejects_decision_changes(self) -> None:
        case = build_structured_case(self.inputs, "SYN2-005")
        valid = {
            "learner_id": "SYN2-005",
            "weak_concepts": list(case["weak_concepts"]),
            "learning_path": list(case["p_path"]),
            "explanation": "Start with C19, continue to C28, and finish with C09.",
        }
        self.assertEqual(validate_option_b_output(valid, case), valid)
        changed = {**valid, "learning_path": ["C09", "C19", "C28"]}
        with self.assertRaises(Step11HError):
            validate_option_b_output(changed, case)

    def test_api_response_schemas_bind_required_json_fields(self) -> None:
        b_schema = option_b_response_schema()
        c_schema = option_c_response_schema()
        self.assertEqual(b_schema["type"], "OBJECT")
        self.assertEqual(
            set(b_schema["required"]),
            {"learner_id", "weak_concepts", "learning_path", "explanation"},
        )
        self.assertEqual(c_schema["type"], "OBJECT")
        self.assertIn("diagnosis", c_schema["required"])
        self.assertIn("learning_path", c_schema["required"])
        self.assertIn("summary", c_schema["required"])
        self.assertEqual(OPTION_B_MAX_OUTPUT_TOKENS, 8192)
        self.assertEqual(OPTION_C_MAX_OUTPUT_TOKENS, 32768)
        self.assertGreater(OPTION_C_MAX_OUTPUT_TOKENS, OPTION_B_MAX_OUTPUT_TOKENS)

    def test_option_c_input_is_raw_evidence_plus_graph_without_structured_leakage(self) -> None:
        payload = build_option_c_input(self.inputs, "SYN2-005")
        self.assertEqual(len(payload["evidence"]), 148)
        self.assertEqual(len(payload["graph"]["hard_prerequisite_edges"]), 29)
        self.assertEqual(
            set(payload["evidence"][0]),
            {"question_id", "concept_id", "concept_name", "correct", "normalized_score"},
        )
        serialized = str(payload).lower()
        self.assertNotIn("question_text", serialized)
        self.assertNotIn("selected_option", serialized)
        self.assertNotIn("correct_option", serialized)
        for forbidden in ("mastery", "weak_concepts", "root_gaps", "p_path", "priority", "pds"):
            self.assertNotIn(forbidden, serialized)

    def test_path_comparison_reports_overlap_additions_omissions_and_violations(self) -> None:
        metrics = compare_paths(
            structured_path=["C19", "C28", "C09"],
            direct_path=["C19", "C28", "C22"],
            hard_edges=self.inputs.hard_edges,
        )
        self.assertEqual(metrics["membership_overlap_count"], 2)
        self.assertEqual(metrics["direct_additions"], ["C22"])
        self.assertEqual(metrics["direct_omissions"], ["C09"])
        self.assertIn("hard_prerequisite_violation_count", metrics)

    def test_added_concept_classification_distinguishes_insufficient_and_unsupported(self) -> None:
        evidence = {
            "Q001": {"concept_id": "C01", "correct": False},
            "Q002": {"concept_id": "C02", "correct": True},
        }
        self.assertEqual(
            classify_added_concept(
                concept_id="C01",
                evidence_question_ids=["Q001"],
                selected_concepts={"C01"},
                evidence_by_question=evidence,
                hard_edges=set(),
            ),
            "DIRECT_EVIDENCE_SUPPORTED",
        )
        self.assertEqual(
            classify_added_concept(
                concept_id="C02",
                evidence_question_ids=[],
                selected_concepts={"C02"},
                evidence_by_question=evidence,
                hard_edges=set(),
            ),
            "INSUFFICIENT_EVIDENCE",
        )
        self.assertEqual(
            classify_added_concept(
                concept_id="C02",
                evidence_question_ids=["Q001"],
                selected_concepts={"C02"},
                evidence_by_question=evidence,
                hard_edges=set(),
            ),
            "UNSUPPORTED",
        )

    def test_explanation_audit_detects_path_order_and_unsupported_concept_mentions(self) -> None:
        audit = audit_explanation(
            explanation="Review C28, then C19, and also consider C22.",
            path=["C19", "C28"],
            allowed_concepts={"C19", "C28"},
            evidence_question_ids=set(),
        )
        self.assertFalse(audit["path_order_preserved"])
        self.assertEqual(audit["unsupported_concept_mentions"], ["C22"])

        repeated_parent = audit_explanation(
            explanation="Study C19, then C28 because C19 is its prerequisite, then C09.",
            path=["C19", "C28", "C09"],
            allowed_concepts={"C19", "C28", "C09"},
            evidence_question_ids=set(),
        )
        self.assertTrue(repeated_parent["path_order_preserved"])


if __name__ == "__main__":
    unittest.main()
