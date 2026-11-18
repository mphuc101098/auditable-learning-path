from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from research_plan.final_experiments.rq2_provenance import build_administered_instrument


class Rq2ProvenanceTests(unittest.TestCase):
    def test_builds_exact_option_order_with_simulator_answer_key(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            pack = root / "pack.json"
            engine = root / "engine.py"
            pack.write_text(
                json.dumps(
                    {
                        "pack_version": "1.0.0",
                        "questions": [
                            {
                                "position": 1,
                                "item_id": "Q001",
                                "concept_ids": [1],
                                "difficulty": "easy",
                                "question": "Stem",
                                "options": [
                                    {"key": "A", "text": "Wrong"},
                                    {"key": "B", "text": "Correct"},
                                ],
                            }
                        ],
                    }
                ),
                encoding="utf-8",
            )
            engine.write_text('ANSWER_KEY = {"Q001": "B"}\n', encoding="utf-8")
            result = build_administered_instrument(pack, engine)
            self.assertEqual(result["items"][0]["correct"], "B")
            self.assertEqual(result["items"][0]["options"][0]["key"], "A")
            self.assertEqual(result["source"]["classification"], "SYNTHETIC")

    def test_missing_answer_key_item_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            pack = root / "pack.json"
            engine = root / "engine.py"
            pack.write_text(json.dumps({"questions": [{"item_id": "Q001", "position": 1, "concept_ids": [1], "difficulty": "easy", "question": "S", "options": [{"key": "A", "text": "A"}]}]}), encoding="utf-8")
            engine.write_text("ANSWER_KEY = {}\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "answer key does not match"):
                build_administered_instrument(pack, engine)


if __name__ == "__main__":
    unittest.main()
