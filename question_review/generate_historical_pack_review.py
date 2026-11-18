"""Generate the two-reviewer worksheet for the actual pack-1.0.0 cohort instrument."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
from pathlib import Path


EXPECTED_SHA256 = "42f336443b35954097a9319c427c0074195675258c9b24ca88a17fe3dd0d1292"
FIELDNAMES = [
    "item_id",
    "position",
    "stem",
    "option_A",
    "option_B",
    "option_C",
    "option_D",
    "keyed_answer",
    "keyed_answer_text",
    "concept_ids",
    "difficulty",
    "reviewer_1_correctness",
    "reviewer_1_ambiguity",
    "reviewer_1_mapping",
    "reviewer_1_difficulty",
    "reviewer_1_comment",
    "reviewer_2_correctness",
    "reviewer_2_ambiguity",
    "reviewer_2_mapping",
    "reviewer_2_difficulty",
    "reviewer_2_comment",
    "adjudication",
]


def generate_review_csv(pack_path: Path, output_path: Path) -> None:
    digest = hashlib.sha256(pack_path.read_bytes()).hexdigest()
    if digest != EXPECTED_SHA256:
        raise ValueError(f"historical pack fingerprint mismatch: {digest}")
    pack = json.loads(pack_path.read_text(encoding="utf-8"))
    if pack.get("pack_version") != "1.0.0":
        raise ValueError("review source is not pack version 1.0.0")
    items = pack.get("items") or pack.get("questions")
    if not isinstance(items, list) or len(items) != 150:
        raise ValueError("historical pack must contain exactly 150 items")

    rows = []
    for item in sorted(items, key=lambda row: int(row["position"])):
        options = {str(option["key"]): str(option["text"]) for option in item["options"]}
        keyed_answer = str(item["correct"])
        rows.append(
            {
                "item_id": item["item_id"],
                "position": item["position"],
                "stem": item["stem"],
                "option_A": options.get("A", ""),
                "option_B": options.get("B", ""),
                "option_C": options.get("C", ""),
                "option_D": options.get("D", ""),
                "keyed_answer": keyed_answer,
                "keyed_answer_text": options[keyed_answer],
                "concept_ids": "|".join(str(value) for value in item["concept_ids"]),
                "difficulty": item["difficulty"],
                **{field: "" for field in FIELDNAMES if field.startswith("reviewer_")},
                "adjudication": "",
            }
        )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDNAMES)
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--pack",
        type=Path,
        default=root
        / "outputs/019eea7d-9454-7101-b920-652e488ccbd4"
        / "daynest-webdev-demo-pack-with-answers/webdev_pack_28concepts_150_questions.json",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=root / "question_review/historical_pack_1_expert_review.csv",
    )
    args = parser.parse_args()
    generate_review_csv(args.pack, args.output)
    print(args.output.resolve())


if __name__ == "__main__":
    main()
