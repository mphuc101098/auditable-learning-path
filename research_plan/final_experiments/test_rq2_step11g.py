"""Contract tests for the fail-closed Step 11G Gemini baseline lane."""

from __future__ import annotations

import tempfile
import unittest
import zipfile
import os
from pathlib import Path

from research_plan.final_experiments.rq2_step11g import (
    DEEP_DIVE_CASES,
    FORBIDDEN_MODEL_INPUT_KEYS,
    Step11GError,
    build_distribution_v3,
    build_gemini_endpoint,
    build_model_input,
    classify_concept_support,
    compute_gemini_metrics,
    extract_gemini_output,
    load_frozen_inputs,
    load_local_env,
    validate_gemini_output,
)


ROOT = Path(__file__).resolve().parents[2]


def _valid_output() -> dict[str, object]:
    return {
        "learner_id": "SYN2-005",
        "diagnosis": [
            {
                "concept_id": "C09",
                "status": "weak",
                "evidence_questions": ["Q040"],
                "reason": "Incorrect response on a flexbox item.",
            }
        ],
        "learning_path": [
            {
                "position": 1,
                "concept_id": "C09",
                "action": "study",
                "evidence_questions": ["Q040"],
                "graph_support": [],
                "reason": "Direct response evidence indicates review is needed.",
            }
        ],
        "summary": "Review flexbox fundamentals.",
    }


class Step11GContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.inputs = load_frozen_inputs(ROOT)

    def test_frozen_inputs_are_exact_current_cohort(self) -> None:
        self.assertEqual(len(self.inputs.learners), 100)
        self.assertEqual(len(self.inputs.interactions), 14_800)
        self.assertEqual(len(self.inputs.items), 150)
        self.assertEqual(len(self.inputs.scoring_item_ids), 148)
        self.assertEqual(len(self.inputs.graph.concepts), 28)
        self.assertEqual(len(self.inputs.hard_edges), 29)
        self.assertEqual(len(self.inputs.support_edges), 5)
        self.assertTrue(set(DEEP_DIVE_CASES).issubset(self.inputs.selected_case_ids))

    def test_g0_and_g1_inputs_do_not_leak_structured_outputs(self) -> None:
        g0 = build_model_input(self.inputs, learner_id="SYN2-005", condition="G0")
        g1 = build_model_input(self.inputs, learner_id="SYN2-005", condition="G1")

        serialized = repr((g0, g1)).lower()
        for key in FORBIDDEN_MODEL_INPUT_KEYS:
            self.assertNotIn(key.lower(), serialized)
        self.assertNotIn("graph", g0)
        self.assertEqual(len(g1["graph"]["hard_prerequisite_edges"]), 29)
        self.assertNotIn("support_edges", repr(g1).lower())
        self.assertEqual(len(g0["evidence"]), 148)

    def test_output_validator_accepts_contract_and_rejects_drift(self) -> None:
        output = _valid_output()
        validated = validate_gemini_output(
            output,
            expected_learner_id="SYN2-005",
            valid_question_ids=self.inputs.scoring_item_ids,
            valid_concept_ids=self.inputs.graph.concepts,
            hard_edges=self.inputs.hard_edges,
            condition="G0",
        )
        self.assertEqual(validated["learning_path"][0]["concept_id"], "C09")

        duplicate = _valid_output()
        duplicate["learning_path"] = [
            duplicate["learning_path"][0],
            {**duplicate["learning_path"][0], "position": 2},
        ]
        with self.assertRaises(Step11GError):
            validate_gemini_output(
                duplicate,
                expected_learner_id="SYN2-005",
                valid_question_ids=self.inputs.scoring_item_ids,
                valid_concept_ids=self.inputs.graph.concepts,
                hard_edges=self.inputs.hard_edges,
                condition="G0",
            )

        invalid_reference = _valid_output()
        invalid_reference["diagnosis"][0]["evidence_questions"] = ["Q999"]
        with self.assertRaises(Step11GError):
            validate_gemini_output(
                invalid_reference,
                expected_learner_id="SYN2-005",
                valid_question_ids=self.inputs.scoring_item_ids,
                valid_concept_ids=self.inputs.graph.concepts,
                hard_edges=self.inputs.hard_edges,
                condition="G0",
            )

    def test_concept_support_classification_distinguishes_evidence_and_graph(self) -> None:
        evidence = {
            "Q1": {"concept_id": "C22", "correct": False},
            "Q2": {"concept_id": "C23", "correct": False},
        }
        hard_edges = frozenset({("C22", "C23")})
        self.assertEqual(
            classify_concept_support(
                concept_id="C22",
                evidence_question_ids=["Q1"],
                selected_concepts={"C22", "C23"},
                evidence_by_question=evidence,
                hard_edges=hard_edges,
            ),
            "BOTH",
        )
        self.assertEqual(
            classify_concept_support(
                concept_id="C22",
                evidence_question_ids=[],
                selected_concepts={"C22", "C23"},
                evidence_by_question=evidence,
                hard_edges=hard_edges,
            ),
            "GRAPH_SUPPORTED_PREREQUISITE",
        )
        self.assertEqual(
            classify_concept_support(
                concept_id="C23",
                evidence_question_ids=["Q2"],
                selected_concepts={"C23"},
                evidence_by_question=evidence,
                hard_edges=hard_edges,
            ),
            "DIRECT_EVIDENCE_SUPPORTED",
        )
        self.assertEqual(
            classify_concept_support(
                concept_id="C24",
                evidence_question_ids=[],
                selected_concepts={"C24"},
                evidence_by_question=evidence,
                hard_edges=hard_edges,
            ),
            "UNSUPPORTED",
        )

    def test_metrics_report_violations_and_reference_completeness(self) -> None:
        output = {
            "learner_id": "SYN2-X",
            "diagnosis": [],
            "learning_path": [
                {
                    "position": 1,
                    "concept_id": "C23",
                    "action": "study",
                    "evidence_questions": ["Q2"],
                    "graph_support": [],
                    "reason": "Target concept.",
                },
                {
                    "position": 2,
                    "concept_id": "C22",
                    "action": "review",
                    "evidence_questions": [],
                    "graph_support": ["C22->C23"],
                    "reason": "Prerequisite concept.",
                },
            ],
            "summary": "Example.",
        }
        metrics = compute_gemini_metrics(
            output,
            evidence_by_question={"Q2": {"concept_id": "C23", "correct": False}},
            hard_edges=frozenset({("C22", "C23")}),
            valid_concepts=frozenset({"C22", "C23"}),
        )
        self.assertEqual(metrics["path_length"], 2)
        self.assertEqual(metrics["hard_prerequisite_violation_count"], 1)
        self.assertEqual(metrics["graph_supported_prerequisite_additions"], 1)
        self.assertEqual(metrics["unsupported_concept_count"], 0)
        self.assertEqual(metrics["evidence_reference_completeness"], 0.5)
        self.assertEqual(metrics["graph_reference_correctness"], 1.0)

    def test_v3_distribution_is_allowlisted(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            sources = root / "sources"
            sources.mkdir()
            for name in ("SUMMARY.md", "PROTOCOL.md", "CLAIMS.md"):
                (sources / name).write_text(f"# {name}\n", encoding="utf-8")
            result = build_distribution_v3(
                source_dir=sources,
                distribution_dir=root / "distribution_v3",
                allowlist=("SUMMARY.md", "PROTOCOL.md", "CLAIMS.md"),
            )
            with zipfile.ZipFile(result["zip_path"]) as archive:
                self.assertEqual(set(archive.namelist()), {"SUMMARY.md", "PROTOCOL.md", "CLAIMS.md"})

    def test_local_env_loader_does_not_override_process_values(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / ".env.local"
            path.write_text(
                "GEMINI_API_KEY='file-secret'\nGEMINI_MODEL=example-model\n"
                "GEMINI_BASE_URL=https://api.shopaikey.com\nIGNORED=value\n",
                encoding="utf-8",
            )
            previous_key = os.environ.get("GEMINI_API_KEY")
            previous_model = os.environ.get("GEMINI_MODEL")
            previous_base_url = os.environ.get("GEMINI_BASE_URL")
            try:
                os.environ["GEMINI_API_KEY"] = "process-secret"
                os.environ.pop("GEMINI_MODEL", None)
                os.environ.pop("GEMINI_BASE_URL", None)
                loaded = load_local_env(path)
                self.assertEqual(os.environ["GEMINI_API_KEY"], "process-secret")
                self.assertEqual(os.environ["GEMINI_MODEL"], "example-model")
                self.assertEqual(os.environ["GEMINI_BASE_URL"], "https://api.shopaikey.com")
                self.assertEqual(loaded, ("GEMINI_MODEL", "GEMINI_BASE_URL"))
                self.assertNotIn("IGNORED", os.environ)
            finally:
                if previous_key is None:
                    os.environ.pop("GEMINI_API_KEY", None)
                else:
                    os.environ["GEMINI_API_KEY"] = previous_key
                if previous_model is None:
                    os.environ.pop("GEMINI_MODEL", None)
                else:
                    os.environ["GEMINI_MODEL"] = previous_model
                if previous_base_url is None:
                    os.environ.pop("GEMINI_BASE_URL", None)
                else:
                    os.environ["GEMINI_BASE_URL"] = previous_base_url

    def test_custom_gemini_base_url_is_https_only(self) -> None:
        self.assertEqual(
            build_gemini_endpoint("https://api.shopaikey.com", "gemini-3.5-flash"),
            "https://api.shopaikey.com/v1beta/models/gemini-3.5-flash:generateContent",
        )
        with self.assertRaises(Step11GError):
            build_gemini_endpoint("http://api.shopaikey.com", "gemini-3.5-flash")

    def test_extract_gemini_output_accepts_json_and_rejects_missing_candidate(self) -> None:
        payload = {
            "modelVersion": "example-model-001",
            "candidates": [
                {"content": {"parts": [{"text": '{"learner_id":"SYN2-005"}'}]}}
            ],
        }
        self.assertEqual(extract_gemini_output(payload), {"learner_id": "SYN2-005"})
        wrapped = {
            "candidates": [
                {
                    "content": {
                        "parts": [
                            {"text": 'Result:\n{"learner_id":"SYN2-005"}\nDone.'}
                        ]
                    }
                }
            ]
        }
        self.assertEqual(extract_gemini_output(wrapped), {"learner_id": "SYN2-005"})
        with self.assertRaises(Step11GError):
            extract_gemini_output({"candidates": []})


if __name__ == "__main__":
    unittest.main()
