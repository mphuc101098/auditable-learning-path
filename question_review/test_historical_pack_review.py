from __future__ import annotations

import csv
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from question_review.generate_historical_pack_review import generate_review_csv


ROOT = Path(__file__).resolve().parents[1]
PACK = (
    ROOT
    / "outputs/019eea7d-9454-7101-b920-652e488ccbd4"
    / "daynest-webdev-demo-pack-with-answers/webdev_pack_28concepts_150_questions.json"
)


class HistoricalPackReviewTests(unittest.TestCase):
    def test_source_pack_is_the_primary_cohort_instrument(self) -> None:
        digest = hashlib.sha256(PACK.read_bytes()).hexdigest()
        self.assertEqual(
            digest,
            "42f336443b35954097a9319c427c0074195675258c9b24ca88a17fe3dd0d1292",
        )

    def test_review_csv_contains_every_item_and_reviewer_fields(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "review.csv"
            generate_review_csv(PACK, output)
            with output.open(encoding="utf-8-sig", newline="") as handle:
                rows = list(csv.DictReader(handle))
            self.assertEqual(len(rows), 150)
            self.assertEqual(rows[0]["item_id"], "Q001")
            self.assertEqual(rows[-1]["item_id"], "Q150")
            self.assertIn("reviewer_1_correctness", rows[0])
            self.assertIn("reviewer_2_mapping", rows[0])
            self.assertIn("adjudication", rows[0])

    def test_q136_keyed_content_has_correct_promise_semantics(self) -> None:
        pack = json.loads(PACK.read_text(encoding="utf-8"))
        items = pack.get("items") or pack.get("questions")
        item = next(row for row in items if row["item_id"] == "Q136")
        keyed = next(option for option in item["options"] if option["key"] == item["correct"])
        self.assertEqual(keyed["text"], "Promise.all")


if __name__ == "__main__":
    unittest.main()
