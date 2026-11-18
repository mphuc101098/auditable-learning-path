from __future__ import annotations

import unittest
from pathlib import Path

from research_plan.final_experiments.rq2_step11g import load_frozen_inputs, prompt_text, sha256_value
from research_plan.final_experiments.rq2_step11h import SPECIAL_CASES
from research_plan.final_experiments.rq2_step11i import (
    OPTION_D_MAX_OUTPUT_TOKENS,
    build_option_d_input,
    comparison_design_note,
    compare_c_and_d,
    graph_effect_verdict,
    option_d_prompt,
    snapshot_existing_abc,
)


ROOT = Path(__file__).resolve().parents[2]


class Step11IContractsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.inputs = load_frozen_inputs(ROOT)

    def test_option_d_uses_exact_frozen_g0_prompt(self) -> None:
        self.assertEqual(option_d_prompt(), prompt_text("G0"))
        self.assertEqual(sha256_value(option_d_prompt()), sha256_value(prompt_text("G0")))
        self.assertEqual(OPTION_D_MAX_OUTPUT_TOKENS, 32768)

    def test_option_d_receives_full_raw_evidence_without_graph_or_structured_state(self) -> None:
        payload = build_option_d_input(self.inputs, "SYN2-005")
        self.assertEqual(len(payload["evidence"]), 148)
        self.assertNotIn("graph", payload)
        serialized = str(payload).lower()
        for forbidden in (
            "prerequisite",
            "support_edges",
            "mastery",
            "weak_concepts",
            "root_gaps",
            "b1_path",
            "b3_path",
            "p_path",
            "priority",
            "pds",
            "bkt",
        ):
            self.assertNotIn(forbidden, serialized)

    def test_existing_abc_snapshot_contains_all_nine_frozen_outputs(self) -> None:
        snapshot = snapshot_existing_abc(ROOT)
        self.assertEqual(len(snapshot), 9)
        self.assertEqual(
            set(snapshot),
            {
                f"{case_id}_option_{option}"
                for case_id in SPECIAL_CASES
                for option in ("A", "B", "C")
            },
        )

    def test_c_vs_d_comparison_reports_membership_order_and_graph_compliance(self) -> None:
        c_output = {
            "diagnosis": [{"concept_id": "C22", "status": "weak"}],
            "learning_path": [
                {"concept_id": "C22", "evidence_questions": ["Q1"]},
                {"concept_id": "C23", "evidence_questions": ["Q2"]},
            ],
        }
        d_output = {
            "diagnosis": [
                {"concept_id": "C22", "status": "review"},
                {"concept_id": "C24", "status": "weak"},
            ],
            "learning_path": [
                {"concept_id": "C23", "evidence_questions": ["Q2"]},
                {"concept_id": "C22", "evidence_questions": ["Q1"]},
            ],
        }
        metrics = compare_c_and_d(
            c_output=c_output,
            d_output=d_output,
            structured_path=["C22"],
            hard_edges={("C22", "C23")},
        )
        self.assertEqual(metrics["diagnosed_concept_overlap_count"], 1)
        self.assertEqual(metrics["c_only_diagnosed_concepts"], [])
        self.assertEqual(metrics["d_only_diagnosed_concepts"], ["C24"])
        self.assertEqual(metrics["path_membership_jaccard"], 1.0)
        self.assertEqual(metrics["d_hard_prerequisite_violation_count"], 1)
        self.assertEqual(metrics["c_hard_prerequisite_violation_rate"], 0.0)
        self.assertEqual(metrics["d_hard_prerequisite_violation_rate"], 1.0)
        self.assertEqual(metrics["d_additions_relative_to_p"], ["C23"])

    def test_comparison_discloses_frozen_prompt_and_payload_confound(self) -> None:
        note = comparison_design_note()
        self.assertIn("step11h-option-c-input-v2-compact", note)
        self.assertIn("step11g-model-input-v1", note)
        self.assertIn("not a clean graph-only causal isolation", note)

    def test_graph_effect_verdict_uses_observed_metrics_only(self) -> None:
        helped = {
            "c_hard_prerequisite_violation_count": 0,
            "d_hard_prerequisite_violation_count": 2,
            "c_unsupported_concept_count": 0,
            "d_unsupported_concept_count": 0,
            "path_membership_jaccard": 1.0,
            "path_order_difference_count": 2,
            "c_path_length": 3,
            "d_path_length": 3,
        }
        self.assertEqual(graph_effect_verdict(helped), "GRAPH_HELPED_DIRECT_GEMINI")
        no_clear = {**helped, "d_hard_prerequisite_violation_count": 0, "path_order_difference_count": 0}
        self.assertEqual(graph_effect_verdict(no_clear), "NO_CLEAR_GRAPH_EFFECT")


if __name__ == "__main__":
    unittest.main()
