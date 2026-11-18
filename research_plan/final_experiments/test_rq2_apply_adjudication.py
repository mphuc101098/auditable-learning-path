from __future__ import annotations

import copy
import csv
import json
import tempfile
import unittest
from pathlib import Path

from research_plan.final_experiments.rq2_apply_adjudication import (
    apply_graph_adjudication,
    apply_instrument_adjudication,
    assess_provenance,
    compute_evidence_impact,
    main,
    materialize_approved_decisions,
    validate_graph_candidate,
    validate_instrument_candidate,
)


ROOT = Path(__file__).resolve().parents[2]
RQ2_ROOT = ROOT / "final_research" / "rq2"


class Rq2ApplyAdjudicationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.instrument = json.loads(
            (RQ2_ROOT / "historical_pack_1_administered_snapshot.json").read_text(
                encoding="utf-8"
            )
        )
        cls.graph = json.loads(
            (ROOT / "graph_validation" / "knowledge_graph_vFinal_candidate.json").read_text(
                encoding="utf-8"
            )
        )
        with (RQ2_ROOT / "review" / "adjudication_decisions.csv").open(
            encoding="utf-8-sig", newline=""
        ) as handle:
            cls.template_rows = list(csv.DictReader(handle))

    def _decisions(self) -> list[dict[str, str]]:
        return materialize_approved_decisions(
            self.template_rows,
            approval_sha256="5a8068bf44c8a16cbd5928f92e0248f33dbedda66f8a02b222f129da2d889702",
            approval_date="2026-08-29",
        )

    def test_materializes_exact_human_approved_decisions(self) -> None:
        rows = self._decisions()
        by_id = {row["item_or_edge_id"]: row for row in rows}
        self.assertEqual(len(rows), 10)
        self.assertEqual(by_id["Q005"]["human_decision"], "ACCEPT_REVIEWER_2")
        self.assertEqual(
            by_id["Q005"]["research_action"], "CORRECT_MAPPING_BEFORE_FREEZE"
        )
        self.assertEqual(by_id["P016"]["research_action"], "REMOVE")
        self.assertTrue(all(row["human_comment"] for row in rows))
        self.assertTrue(all(row["adjudicator_id"] == "STEP_02_OFFICIAL_REQUEST" for row in rows))
        self.assertTrue(all(row["adjudication_date"] == "2026-08-29" for row in rows))

    def test_applies_only_approved_instrument_changes(self) -> None:
        candidate = apply_instrument_adjudication(self.instrument, self._decisions())
        validation = validate_instrument_candidate(self.instrument, candidate)
        items = {item["item_id"]: item for item in candidate["items"]}

        self.assertEqual(validation["status"], "PASS")
        self.assertEqual(validation["itemCount"], 150)
        self.assertEqual(validation["usableScoringItemCount"], 148)
        self.assertEqual(items["Q005"]["final_concept_mapping"], ["C21"])
        self.assertEqual(items["Q125"]["final_concept_mapping"], ["C25"])
        self.assertFalse(items["Q017"]["included_in_final_scoring"])
        self.assertFalse(items["Q026"]["included_in_final_scoring"])
        for item_id in ("Q059", "Q061", "Q062"):
            self.assertTrue(items[item_id]["included_in_final_scoring"])
            self.assertEqual(items[item_id]["adjudication_action"], "KEEP_HISTORICAL")

        source = {item["item_id"]: item for item in self.instrument["items"]}
        for item_id, item in items.items():
            self.assertEqual(item["stem"], source[item_id]["stem"])
            self.assertEqual(item["options"], source[item_id]["options"])
            self.assertEqual(item["correct"], source[item_id]["correct"])
            self.assertEqual(item["concept_ids"], source[item_id]["concept_ids"])

    def test_applies_only_approved_graph_changes_and_preserves_dag(self) -> None:
        candidate = apply_graph_adjudication(self.graph, self._decisions())
        validation = validate_graph_candidate(self.graph, candidate)
        edges = {edge["edgeId"]: edge for edge in candidate["edges"]}

        self.assertEqual(validation["status"], "PASS")
        self.assertEqual(validation["conceptCount"], 28)
        self.assertEqual(validation["prerequisiteCount"], 29)
        self.assertEqual(validation["supportsCount"], 5)
        self.assertTrue(validation["dag"])
        self.assertTrue(validation["supportsHardLogicIsolation"])
        self.assertEqual(edges["P015"]["relation"], "supports")
        self.assertFalse(edges["P015"]["hard_constraint"])
        self.assertNotIn("P016", edges)
        self.assertEqual(edges["P027"]["relation"], "supports")
        self.assertFalse(edges["P027"]["hard_constraint"])

        source_edges = {edge["edgeId"]: edge for edge in self.graph["edges"]}
        for edge_id, edge in edges.items():
            if edge_id not in {"P015", "P027"}:
                self.assertEqual(edge, source_edges[edge_id])

    def test_rejects_unapproved_or_incomplete_decisions(self) -> None:
        tampered = self._decisions()
        tampered[0] = {**tampered[0], "research_action": "KEEP_HISTORICAL"}
        with self.assertRaisesRegex(ValueError, "does not match official approval"):
            apply_instrument_adjudication(self.instrument, tampered)

        missing = self.template_rows[:-1]
        with self.assertRaisesRegex(ValueError, "exactly the approved case IDs"):
            materialize_approved_decisions(
                missing,
                approval_sha256="5a8068bf44c8a16cbd5928f92e0248f33dbedda66f8a02b222f129da2d889702",
                approval_date="2026-08-29",
            )

    def test_rejects_source_drift_before_applying_changes(self) -> None:
        instrument = copy.deepcopy(self.instrument)
        next(item for item in instrument["items"] if item["item_id"] == "Q005")[
            "concept_ids"
        ] = [99]
        with self.assertRaisesRegex(ValueError, "Q005 source mapping"):
            apply_instrument_adjudication(instrument, self._decisions())

        graph = copy.deepcopy(self.graph)
        next(edge for edge in graph["edges"] if edge["edgeId"] == "P015")["to"] = "C09"
        with self.assertRaisesRegex(ValueError, "P015 source edge"):
            apply_graph_adjudication(graph, self._decisions())

    def test_computes_actual_response_to_concept_impact(self) -> None:
        candidate = apply_instrument_adjudication(self.instrument, self._decisions())
        with Path("artifacts/local").open(
            encoding="utf-8-sig", newline=""
        ) as handle:
            interactions = list(csv.DictReader(handle))
        impact = compute_evidence_impact(interactions, self.instrument, candidate)
        deltas = {
            row["conceptId"]: row["delta"] for row in impact["changedConceptEvidenceCounts"]
        }

        self.assertEqual(impact["sourceInteractionCount"], 15000)
        self.assertEqual(impact["finalScoringInteractionCount"], 14800)
        self.assertEqual(impact["excludedInteractionCount"], 200)
        self.assertEqual(impact["affectedItemResponseCounts"]["Q005"], 100)
        self.assertEqual(impact["affectedItemResponseCounts"]["Q125"], 100)
        self.assertEqual(deltas["C01"], -100)
        self.assertEqual(deltas["C21"], 100)
        self.assertEqual(deltas["C04"], -100)
        self.assertEqual(deltas["C06"], -100)
        self.assertEqual(deltas["C24"], -100)
        self.assertEqual(deltas["C25"], 100)

    def test_current_provenance_remains_synthetic(self) -> None:
        result = assess_provenance(RQ2_ROOT / "primary_cohort_manifest.json")
        self.assertEqual(result["status"], "SYNTHETIC")
        self.assertTrue(result["fingerprintsMatch"])
        self.assertEqual(
            result["datasetFingerprint"],
            "492362f51a7bf8cb67678b8f94c8c61bce2e2d7813d619bf6bf2a2338c0030c7",
        )

    def test_cli_writes_complete_step02_artifacts(self) -> None:
        approval = Path("artifacts/local")
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.assertEqual(
                main(
                    [
                        "--instrument", str(RQ2_ROOT / "historical_pack_1_administered_snapshot.json"),
                        "--graph", str(ROOT / "graph_validation" / "knowledge_graph_vFinal_candidate.json"),
                        "--decision-template", str(RQ2_ROOT / "review" / "adjudication_decisions.csv"),
                        "--approval-request", str(approval),
                        "--interactions", "artifacts/local",
                        "--provenance-manifest", str(RQ2_ROOT / "primary_cohort_manifest.json"),
                        "--review-manifest", str(RQ2_ROOT / "review" / "form_manifest.json"),
                        "--adjudicated-dir", str(root / "adjudicated"),
                        "--review-dir", str(root / "review"),
                        "--evidence-dir", str(root / "evidence"),
                    ]
                ),
                0,
            )
            manifest = json.loads(
                (root / "adjudicated" / "adjudication_change_manifest.json").read_text(
                    encoding="utf-8"
                )
            )
            self.assertEqual(manifest["validationStatus"], "PASS")
            self.assertEqual(manifest["provenanceConsistencyStatus"], "SYNTHETIC")
            self.assertFalse(manifest["finalRq2Authorized"])
            self.assertTrue((root / "review" / "ADJUDICATION_REPORT.md").exists())
            self.assertTrue((root / "adjudicated" / "downstream_impact_audit.md").exists())
            self.assertTrue((root / "evidence" / "adjudication_decisions_completed.csv").exists())


if __name__ == "__main__":
    unittest.main()
