from __future__ import annotations

import copy
import json
import tempfile
import unittest
from pathlib import Path

from research_plan.final_experiments.rq2_input_freeze import (
    decide_input_gate,
    revalidate_step02,
    resolve_primary_cohort,
    usable_item_set_hash,
    validate_verified_real_manifest,
)


REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
RQ2_ROOT = REPOSITORY_ROOT / "final_research" / "rq2"


class Rq2InputFreezeTests(unittest.TestCase):
    def test_revalidates_exact_step02_artifacts(self) -> None:
        result = revalidate_step02(REPOSITORY_ROOT)

        self.assertEqual(result["status"], "PASS")
        self.assertEqual(result["instrument"]["itemCount"], 150)
        self.assertEqual(result["instrument"]["scoringItemCount"], 148)
        self.assertEqual(result["instrument"]["excludedItemIds"], ["Q017", "Q026"])
        self.assertEqual(result["graph"]["conceptCount"], 28)
        self.assertEqual(result["graph"]["prerequisiteCount"], 29)
        self.assertEqual(result["graph"]["supportsCount"], 5)
        self.assertTrue(result["graph"]["dag"])
        self.assertTrue(result["graph"]["supportsIsolation"])
        self.assertTrue(result["graph"]["runtimeHashMatchesFrozenHash"])
        self.assertEqual(result["rawReviews"]["matched"], 4)

    def test_usable_item_set_hash_is_order_independent_and_explicit(self) -> None:
        first = usable_item_set_hash(["Q003", "Q001", "Q002"])
        second = usable_item_set_hash(["Q002", "Q003", "Q001"])

        self.assertEqual(first, second)
        self.assertEqual(len(first), 64)
        with self.assertRaisesRegex(ValueError, "duplicate"):
            usable_item_set_hash(["Q001", "Q001"])

    def test_current_primary_cohort_resolves_as_synthetic(self) -> None:
        result = resolve_primary_cohort(RQ2_ROOT / "primary_cohort_manifest.json")

        self.assertEqual(result["classification"], "SYNTHETIC")
        self.assertEqual(result["realDataBinding"], "NOT_FOUND")
        self.assertEqual(result["learnerCount"], 100)
        self.assertEqual(result["interactionCount"], 15000)
        self.assertFalse(result["realSourceExportEvidence"])

    def test_fingerprint_mismatch_closes_provenance_and_gate(self) -> None:
        source = json.loads(
            (RQ2_ROOT / "primary_cohort_manifest.json").read_text(encoding="utf-8")
        )
        source["artifacts"]["responseMatrix"]["sha256"] = "0" * 64
        with tempfile.TemporaryDirectory() as directory:
            manifest = Path(directory) / "primary_cohort_manifest.json"
            manifest.write_text(json.dumps(source), encoding="utf-8")
            provenance = resolve_primary_cohort(
                manifest,
                repository_root=REPOSITORY_ROOT,
            )

        self.assertEqual(provenance["classification"], "UNRESOLVED")
        gate = decide_input_gate(
            historical_instrument_frozen=True,
            graph_frozen=True,
            provenance=provenance,
        )
        self.assertEqual(gate["status"], "CLOSED")

    def test_verified_real_requires_complete_collection_evidence(self) -> None:
        incomplete = {
            "classification": "VERIFIED_REAL",
            "cohort": {"learnerCount": 3, "responseCount": 20},
            "artifacts": {"responseMatrix": {"path": "responses.csv", "sha256": "a" * 64}},
        }

        with self.assertRaisesRegex(ValueError, "VERIFIED_REAL manifest missing"):
            validate_verified_real_manifest(incomplete)

    def test_gate_opens_only_for_complete_synthetic_freeze(self) -> None:
        provenance = resolve_primary_cohort(RQ2_ROOT / "primary_cohort_manifest.json")
        open_gate = decide_input_gate(
            historical_instrument_frozen=True,
            graph_frozen=True,
            provenance=provenance,
        )
        closed_gate = decide_input_gate(
            historical_instrument_frozen=False,
            graph_frozen=True,
            provenance=provenance,
        )

        self.assertEqual(open_gate["status"], "OPEN_SYNTHETIC")
        self.assertFalse(open_gate["finalProtocolAuthorized"])
        self.assertFalse(open_gate["finalExecutionAuthorized"])
        self.assertEqual(closed_gate["status"], "CLOSED")


if __name__ == "__main__":
    unittest.main()
