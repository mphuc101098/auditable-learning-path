from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODULE_DIR = Path(__file__).resolve().parent
EIS_ROOT = ROOT.parent / "edtech-intelligence"
sys.path.insert(0, str(MODULE_DIR))
sys.path.insert(0, str(EIS_ROOT))

from pipeline.eis_core import _normalize_graph  # noqa: E402
from validate_graph import audit_graph, build_candidate_graph  # noqa: E402


SOURCE_GRAPH = Path(r"artifacts/local")
QUESTION_BANK = Path(r"artifacts/local")


class CandidateGraphTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.source = json.loads(SOURCE_GRAPH.read_text(encoding="utf-8-sig"))
        cls.question_bank = json.loads(QUESTION_BANK.read_text(encoding="utf-8-sig"))
        cls.candidate = build_candidate_graph(cls.source)
        cls.audit = audit_graph(cls.candidate, cls.question_bank)

    def test_expected_relation_counts_are_exact(self) -> None:
        self.assertEqual(self.audit["nodes"], 28)
        self.assertEqual(self.audit["prerequisite_edges"], 32)
        self.assertEqual(self.audit["supports_edges"], 3)
        self.assertEqual(self.audit["total_relations"], 35)

    def test_graph_is_structurally_valid_and_aligned(self) -> None:
        self.assertEqual(self.audit["missing_endpoints"], [])
        self.assertEqual(self.audit["self_loops"], [])
        self.assertEqual(self.audit["duplicate_edges"], [])
        self.assertEqual(self.audit["contradictory_relations"], [])
        self.assertTrue(self.audit["prerequisite_is_dag"])
        self.assertEqual(self.audit["name_mismatches"], [])

    def test_every_prerequisite_has_reviewable_rationale_and_evidence(self) -> None:
        prerequisites = [
            edge
            for edge in self.candidate["edges"]
            if edge["relation"] == "prerequisite"
        ]
        self.assertTrue(
            all(len(edge["rationale"].split()) >= 8 for edge in prerequisites)
        )
        self.assertTrue(all(edge["evidence"] for edge in prerequisites))
        self.assertTrue(
            all(
                edge["validation"]["status"] == "pending_review"
                for edge in prerequisites
            )
        )

    def test_supports_are_explicitly_soft(self) -> None:
        supports = [
            edge for edge in self.candidate["edges"] if edge["relation"] == "supports"
        ]
        self.assertTrue(all(edge["hard_constraint"] is False for edge in supports))

    def test_actual_eis_loader_excludes_supports_from_prerequisites(self) -> None:
        normalized = _normalize_graph(
            {
                "nodes": [
                    {"conceptId": "A", "name": "A"},
                    {"conceptId": "B", "name": "B"},
                ],
                "edges": [{"from": "A", "to": "B", "relation": "supports"}],
            }
        )
        self.assertEqual(normalized["prerequisites"], {})
        self.assertEqual(normalized["downstream"], {})


if __name__ == "__main__":
    unittest.main()
