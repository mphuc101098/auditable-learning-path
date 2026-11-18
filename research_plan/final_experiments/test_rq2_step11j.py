from __future__ import annotations

import copy
import unittest
from pathlib import Path

from research_plan.final_experiments.rq2_step11g import load_frozen_inputs, sha256_value
from research_plan.final_experiments.rq2_step11h import SPECIAL_CASES
from research_plan.final_experiments.rq2_step11i import build_option_d_input
from research_plan.final_experiments.rq2_step11j import (
    build_cstar_input,
    compare_cstar_and_d,
    recover_frozen_d_contract,
    snapshot_frozen_abcd,
)


ROOT = Path(__file__).resolve().parents[2]


class Step11JContractsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.inputs = load_frozen_inputs(ROOT)

    def test_recovers_exact_d_contract_from_materialized_artifacts(self) -> None:
        contract = recover_frozen_d_contract(ROOT)
        self.assertEqual(contract["prompt_sha256"], sha256_value(contract["prompt"]))
        self.assertEqual(contract["model"], "gemini-3.5-flash")
        self.assertEqual(contract["temperature"], 0.0)
        self.assertEqual(contract["top_p"], 1.0)
        self.assertEqual(contract["max_output_tokens"], 32768)

    def test_cstar_is_exact_d_payload_plus_only_frozen_hard_graph(self) -> None:
        d_payload = build_option_d_input(self.inputs, "SYN2-005")
        cstar = build_cstar_input(self.inputs, "SYN2-005")
        graph = cstar.pop("graph")
        self.assertEqual(cstar, d_payload)
        self.assertEqual(
            graph["hard_prerequisite_edges"],
            [
                {"from": source, "to": target}
                for source, target in sorted(self.inputs.hard_edges)
            ],
        )
        serialized = str(cstar).lower()
        for forbidden in ("mastery", "weak_concepts", "root_gaps", "p_path", "priority", "pds", "bkt"):
            self.assertNotIn(forbidden, serialized)

    def test_all_historical_a_b_c_d_outputs_are_snapshotted(self) -> None:
        snapshot = snapshot_frozen_abcd(ROOT)
        self.assertEqual(len(snapshot), 12)
        self.assertEqual(
            set(snapshot),
            {
                f"{case_id}_option_{option}"
                for case_id in SPECIAL_CASES
                for option in ("A", "B", "C", "D")
            },
        )

    def test_clean_comparison_reports_graph_ordering_effect(self) -> None:
        d_output = {
            "diagnosis": [{"concept_id": "C22", "status": "weak"}],
            "learning_path": [
                {"concept_id": "C23", "evidence_questions": ["Q2"]},
                {"concept_id": "C22", "evidence_questions": ["Q1"]},
            ],
        }
        cstar_output = copy.deepcopy(d_output)
        cstar_output["learning_path"].reverse()
        metrics = compare_cstar_and_d(
            cstar_output=cstar_output,
            d_output=d_output,
            hard_edges={("C22", "C23")},
        )
        self.assertEqual(metrics["path_membership_jaccard"], 1.0)
        self.assertEqual(metrics["path_order_difference_count"], 1)
        self.assertEqual(metrics["cstar_hard_prerequisite_violation_count"], 0)
        self.assertEqual(metrics["d_hard_prerequisite_violation_count"], 1)
        self.assertEqual(metrics["graph_effect_verdict"], "GRAPH_HELPED_DIRECT_GEMINI")


if __name__ == "__main__":
    unittest.main()
