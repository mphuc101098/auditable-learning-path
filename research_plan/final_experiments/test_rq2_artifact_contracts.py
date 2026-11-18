from __future__ import annotations

import json
import unittest
from pathlib import Path


class Rq2ArtifactContractTests(unittest.TestCase):
    def setUp(self) -> None:
        self.repo = Path(__file__).resolve().parents[2]
        self.schemas = self.repo / "research_plan" / "final_experiments" / "schemas"

    def test_required_output_schemas_are_valid_json_schema_documents(self) -> None:
        expected = {
            "rq2_learner_state.schema.json",
            "rq2_path_record.schema.json",
            "rq2_metric_record.schema.json",
            "rq2_paired_comparison.schema.json",
            "rq2_sensitivity.schema.json",
            "rq2_expert_review_case.schema.json",
        }
        self.assertEqual({path.name for path in self.schemas.glob("rq2_*.json")}, expected)
        for name in expected:
            payload = json.loads((self.schemas / name).read_text(encoding="utf-8"))
            self.assertEqual(payload["$schema"], "https://json-schema.org/draft/2020-12/schema")
            self.assertEqual(payload["additionalProperties"], False)

    def test_reproducibility_manifest_template_has_required_bindings(self) -> None:
        path = self.repo / "final_research" / "rq2" / "templates" / "reproducibility_manifest.template.json"
        payload = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(payload["status"], "TEMPLATE_NOT_EXECUTED")
        self.assertIn("datasetSha256", payload["bindings"])
        self.assertIn("graphSha256", payload["bindings"])
        self.assertIn("orchestratorSha256", payload["bindings"])

    def test_thesis_table_template_is_explicitly_empty(self) -> None:
        path = self.repo / "final_research" / "thesis" / "rq2_results_tables_template.md"
        text = path.read_text(encoding="utf-8")
        self.assertIn("TEMPLATE ONLY", text)
        self.assertIn("No RQ2 result", text)


if __name__ == "__main__":
    unittest.main()
