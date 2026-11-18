from __future__ import annotations

import unittest
import sys
from pathlib import Path

from research_plan.final_experiments.rq2_methods import (
    MAX_CONCEPT_PATH_LENGTH,
    HardGraph,
    concept_path_metrics,
    graph_only_path,
    kt_graph_path,
    mastery_only_path,
    priority_score,
    proposed_path,
    traceability_coverage,
    validate_path_semantics,
)


class Rq2MethodTests(unittest.TestCase):
    def setUp(self) -> None:
        self.graph = HardGraph.from_relations(
            concepts={"A", "B", "C", "D"},
            relations=[
                ("A", "B", "prerequisite"),
                ("B", "C", "prerequisite"),
                ("D", "C", "supports"),
            ],
        )
        self.mastery = {"A": 0.7, "B": 0.3, "C": 0.2, "D": 0.1}

    def test_supports_are_not_hard_edges(self) -> None:
        self.assertEqual(self.graph.prerequisites["C"], frozenset({"B"}))
        self.assertNotIn("D", self.graph.prerequisites["C"])

    def test_graph_only_adds_transitive_prerequisite_closure(self) -> None:
        self.assertEqual(graph_only_path({"C"}, self.graph), ["A", "B", "C"])

    def test_kt_graph_does_not_insert_non_weak_concepts(self) -> None:
        self.assertEqual(kt_graph_path({"B", "C"}, self.graph), ["B", "C"])

    def test_transitive_order_holds_when_middle_concept_is_not_weak(self) -> None:
        self.assertEqual(kt_graph_path({"A", "C"}, self.graph), ["A", "C"])
        mastery = {**self.mastery, "A": 0.9, "C": 0.1}
        self.assertEqual(proposed_path({"A", "C"}, mastery, self.graph), ["A", "C"])

    def test_mastery_only_uses_ascending_mastery_then_id(self) -> None:
        self.assertEqual(mastery_only_path({"A", "B", "C"}, self.mastery), ["C", "B", "A"])

    def test_priority_matches_eis_formula_and_topology_wins(self) -> None:
        scores = {
            concept: priority_score(concept, self.mastery, self.graph, weight=0.35)
            for concept in self.mastery
        }
        self.assertAlmostEqual(scores["C"], 0.8 + 0.35 * 0.7)
        # C has the highest score but cannot precede its weak prerequisite B.
        self.assertEqual(proposed_path({"B", "C"}, self.mastery, self.graph), ["B", "C"])

    def test_concept_and_action_counts_are_separate(self) -> None:
        metrics = concept_path_metrics(
            path=["B", "C"],
            weak={"B", "C"},
            root_gaps={"B"},
            mastery=self.mastery,
            graph=self.graph,
            instructional_action_count=4,
        )
        self.assertEqual(metrics["concept_path_length"], 2)
        self.assertEqual(metrics["instructional_action_count"], 4)
        self.assertEqual(metrics["expansion_ratio"], 1.0)
        self.assertEqual(metrics["root_gap_coverage_at_5"], 1.0)
        self.assertEqual(metrics["prerequisite_violation_rate"], 0.0)

    def test_path_longer_than_protocol_maximum_is_rejected(self) -> None:
        concepts = {f"C{index:02d}" for index in range(1, MAX_CONCEPT_PATH_LENGTH + 2)}
        graph = HardGraph.from_relations(concepts=concepts, relations=[])
        mastery = {concept: 0.2 for concept in concepts}
        with self.assertRaisesRegex(ValueError, "maximum 28"):
            proposed_path(concepts, mastery, graph)

    def test_metrics_expose_pair_counts_and_traceability(self) -> None:
        records = [
            {
                "sourceInteractions": ["response-1"],
                "mappingVersion": "mapping-v1",
                "mastery": 0.3,
                "state": "gap",
                "graphRationale": "eligible root gap",
                "priorityRationale": "deficiency plus prerequisite deficiency",
                "action": "study",
            }
        ]
        metrics = concept_path_metrics(
            path=["B", "C"],
            weak={"B", "C"},
            root_gaps={"B"},
            mastery=self.mastery,
            graph=self.graph,
            instructional_action_count=2,
            method="proposed",
            traceability_records=records,
        )
        self.assertEqual(metrics["prerequisite_evaluable_pairs"], 1)
        self.assertEqual(metrics["prerequisite_required_pairs"], 3)
        self.assertEqual(metrics["traceability_coverage"], 1.0)

    def test_traceability_requires_method_specific_fields(self) -> None:
        incomplete = [{"sourceInteractions": ["r1"], "mappingVersion": "v1"}]
        self.assertEqual(traceability_coverage(incomplete, method="proposed"), 0.0)

    def test_no_insertion_method_rejects_non_weak_concept(self) -> None:
        with self.assertRaisesRegex(ValueError, "must equal the weak concept set"):
            validate_path_semantics(
                method="B3",
                path=["A", "B", "C"],
                weak={"B", "C"},
                graph=self.graph,
            )

    def test_graph_only_requires_full_prerequisite_closure(self) -> None:
        with self.assertRaisesRegex(ValueError, "prerequisite closure"):
            validate_path_semantics(
                method="B2",
                path=["B", "C"],
                weak={"C"},
                graph=self.graph,
            )

    def test_documented_priority_matches_eis_runtime_behavior(self) -> None:
        eis_root = Path(__file__).resolve().parents[3] / "edtech-intelligence"
        sys.path.insert(0, str(eis_root))
        from pipeline.eis_core import build_intelligence_output

        graph_payload = {
            "nodes": [
                {"conceptId": "A", "name": "A"},
                {"conceptId": "B", "name": "B"},
            ],
            "edges": [{"from": "A", "to": "B", "relation": "prerequisite"}],
        }
        evidence = {
            "tenantId": "test",
            "lmsAttemptId": "attempt",
            "lmsUserId": "learner",
            "lmsCourseId": "course",
            "mappingVersion": 1,
            "normalizedVersion": 1,
            "snapshotHash": "sha256:test",
            "responses": [
                {"questionId": "Q1", "conceptIds": ["A"], "normalizedScore": 0.0},
                {"questionId": "Q2", "conceptIds": ["B"], "normalizedScore": 1.0},
            ],
        }
        output = build_intelligence_output(evidence, {}, graph_payload)
        runtime_mastery = {
            row["conceptId"]: float(row["mastery"]) for row in output["mastery"]
        }
        for row in output["mastery"]:
            expected = priority_score(row["conceptId"], runtime_mastery, self.graph_for_ab())
            self.assertEqual(float(row["priority"]), round(expected, 4))

    @staticmethod
    def graph_for_ab() -> HardGraph:
        return HardGraph.from_relations(
            concepts={"A", "B"},
            relations=[("A", "B", "prerequisite")],
        )


if __name__ == "__main__":
    unittest.main()
