from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from research_plan.final_experiments.protocol_gate import ProtocolGateError
from research_plan.final_experiments.rq2_methods import HardGraph
from research_plan.final_experiments.rq2_orchestrator import main, run_rq2_analysis, run_rq2_baselines


class Rq2OrchestratorTests(unittest.TestCase):
    def setUp(self) -> None:
        self.graph = HardGraph.from_relations(
            concepts={"C01", "C02", "C03"},
            relations=[
                ("C01", "C02", "prerequisite"),
                ("C02", "C03", "prerequisite"),
            ],
        )
        self.learners = [
            {
                "learnerId": f"L{index:02d}",
                "totalScore": index / 20,
                "mappingVersion": "m1",
                "mastery": {"C01": 0.3, "C02": 0.4, "C03": 0.9},
                "states": {"C01": "gap", "C02": "developing", "C03": "strong"},
                "evidenceByConcept": {
                    "C01": [f"R{index}-1"],
                    "C02": [f"R{index}-2"],
                    "C03": [f"R{index}-3"],
                },
            }
            for index in range(15)
        ]

    def test_dry_run_writes_all_baselines_and_manifest(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            result = run_rq2_baselines(
                learners=self.learners,
                graph=self.graph,
                output_dir=Path(directory),
                mode="dry-run",
            )
            self.assertEqual(result["status"], "DRY_RUN_COMPLETE")
            methods = {row["method"] for row in result["metricRecords"]}
            self.assertEqual(methods, {"B0", "B1", "B2", "B3", "PROPOSED"})
            self.assertEqual(len(result["randomMetricRecords"]), 15 * 5)
            self.assertTrue((Path(directory) / "rq2_run_manifest.json").is_file())
            manifest = json.loads((Path(directory) / "rq2_run_manifest.json").read_text())
            self.assertFalse(manifest["finalGateOpened"])

    def test_final_mode_fails_closed_without_rq2_freeze(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(ProtocolGateError):
                run_rq2_baselines(
                    learners=self.learners,
                    graph=self.graph,
                    output_dir=Path(directory),
                    mode="final",
                    research_root=Path(directory) / "missing-final-research",
                )

    def test_random_structural_metrics_are_not_applicable(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            result = run_rq2_baselines(
                learners=self.learners,
                graph=self.graph,
                output_dir=Path(directory),
                mode="dry-run",
            )
            random_row = next(row for row in result["metricRecords"] if row["method"] == "B0")
            self.assertIsNone(random_row["metrics"]["prerequisite_violation_rate"])
            self.assertIsNone(random_row["metrics"]["prerequisite_coverage"])

    def test_analysis_orchestrator_materializes_all_p1_outputs(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            result = run_rq2_analysis(
                learners=self.learners,
                graph=self.graph,
                output_dir=Path(directory),
                mode="dry-run",
                bootstrap_replicates=20,
            )
            self.assertEqual(result["status"], "DRY_RUN_COMPLETE")
            for name in (
                "rq2_paired_comparisons.json",
                "rq2_sensitivity.jsonl",
                "rq2_expert_review_blinded.json",
                "rq2_expert_review_key.restricted.json",
            ):
                self.assertTrue((Path(directory) / name).is_file(), name)

    def test_command_line_entrypoint_accepts_normalized_json(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            learners_path = root / "learners.json"
            graph_path = root / "graph.json"
            learners_path.write_text(json.dumps(self.learners), encoding="utf-8")
            graph_path.write_text(
                json.dumps(
                    {
                        "nodes": [{"conceptId": concept} for concept in sorted(self.graph.concepts)],
                        "edges": [
                            {"from": "C01", "to": "C02", "relation": "prerequisite"},
                            {"from": "C02", "to": "C03", "relation": "prerequisite"},
                        ],
                    }
                ),
                encoding="utf-8",
            )
            self.assertEqual(
                main(
                    [
                        "--learners", str(learners_path),
                        "--graph", str(graph_path),
                        "--output", str(root / "out"),
                        "--bootstrap-replicates", "20",
                    ]
                ),
                0,
            )


if __name__ == "__main__":
    unittest.main()
