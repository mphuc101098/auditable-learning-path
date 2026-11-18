"""Generate the deterministic WebDev synthetic v2 response cohort."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import random
from collections import defaultdict
from collections.abc import Mapping, Sequence
from pathlib import Path


COHORT_ID = "webdev-synthetic-rq2-v2"
COHORT_VERSION = "2.0.0"
CANONICAL_SEED = 20260901
EXPECTED_INSTRUMENT_SHA256 = (
    "708377c1b3fcd48b2c2296184b17f2fff772310ea621741007d7c6c8eb25b865"
)
LEARNER_COUNT = 100
ITEM_COUNT = 150
EXCLUDED_ITEM_IDS = frozenset({"Q017", "Q026"})
BASE_ALPHA = 4.0
BASE_BETA = 3.0
CONCEPT_OFFSET_MEAN = 0.0
CONCEPT_OFFSET_STDDEV = 0.12
PROBABILITY_MIN = 0.05
PROBABILITY_MAX = 0.95


class SyntheticV2ContractError(ValueError):
    """Raised when frozen generation inputs or outputs violate the contract."""


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def generate_cohort(
    instrument_path: Path,
    output_dir: Path,
    *,
    seed: int = CANONICAL_SEED,
) -> dict[str, object]:
    if seed != CANONICAL_SEED:
        raise SyntheticV2ContractError(f"seed must be {CANONICAL_SEED}")
    items = _load_items(instrument_path)
    concepts = sorted({str(item["concept_id"]) for item in items})
    if concepts != [f"C{index:02d}" for index in range(1, 29)]:
        raise SyntheticV2ContractError("instrument must bind exactly C01..C28")

    matrix_rows: list[dict[str, object]] = []
    interaction_rows: list[dict[str, object]] = []
    parameter_rows: list[dict[str, object]] = []
    learner_accuracy: dict[str, float] = {}
    concept_correct: dict[str, list[int]] = defaultdict(list)
    response_patterns: set[str] = set()

    for learner_number in range(1, LEARNER_COUNT + 1):
        learner_id = f"SYN2-{learner_number:03d}"
        attempt_id = f"SYN2-ATTEMPT-{learner_number:03d}"
        rng = random.Random(_derived_seed(seed, learner_id))
        base_probability = rng.betavariate(BASE_ALPHA, BASE_BETA)
        probabilities: dict[str, float] = {}
        for concept_id in concepts:
            offset = rng.gauss(CONCEPT_OFFSET_MEAN, CONCEPT_OFFSET_STDDEV)
            probability = _clamp(base_probability + offset)
            probabilities[concept_id] = probability
            parameter_rows.append(
                {
                    "cohort_id": COHORT_ID,
                    "synthetic": "true",
                    "learner_id": learner_id,
                    "concept_id": concept_id,
                    "base_probability": _decimal(base_probability),
                    "concept_offset": _decimal(offset),
                    "response_probability": _decimal(probability),
                    "parameter_semantics": "synthetic_generation_parameter",
                }
            )

        matrix_row: dict[str, object] = {
            "cohort_id": COHORT_ID,
            "synthetic": "true",
            "learner_id": learner_id,
            "attempt_id": attempt_id,
        }
        correctness_pattern: list[str] = []
        correct_count = 0
        for raw_event_no, item in enumerate(items, start=1):
            probability = probabilities[str(item["concept_id"])]
            is_correct = rng.random() < probability
            selected = _selected_option(rng, item, is_correct)
            correct_value = int(selected == item["correct_option"])
            correct_count += correct_value
            correctness_pattern.append(str(correct_value))
            concept_correct[str(item["concept_id"])].append(correct_value)
            matrix_row[str(item["item_id"])] = selected
            interaction_rows.append(
                {
                    "cohort_id": COHORT_ID,
                    "cohort_version": COHORT_VERSION,
                    "synthetic": "true",
                    "learner_id": learner_id,
                    "attempt_id": attempt_id,
                    "question_position": item["position"],
                    "item_id": item["item_id"],
                    "selected_option": selected,
                    "correct_option": item["correct_option"],
                    "correct": correct_value,
                    "concept_id": item["concept_id"],
                    "included_in_final_scoring": str(item["included_in_final_scoring"]).lower(),
                    "sequence_marker": f"SYNTHETIC_SEQUENCE_{raw_event_no:03d}",
                    "raw_event_no": raw_event_no,
                    "synthetic_record_id": f"{attempt_id}-{raw_event_no:03d}",
                }
            )
        matrix_rows.append(matrix_row)
        learner_accuracy[learner_id] = correct_count / ITEM_COUNT
        response_patterns.add("".join(correctness_pattern))

    scoring_rows = [
        row for row in interaction_rows if row["included_in_final_scoring"] == "true"
    ]
    _validate_generated(interaction_rows, scoring_rows, matrix_rows)

    output_dir.mkdir(parents=True, exist_ok=True)
    matrix_fields = ["cohort_id", "synthetic", "learner_id", "attempt_id"] + [
        str(item["item_id"]) for item in items
    ]
    interaction_fields = [
        "cohort_id",
        "cohort_version",
        "synthetic",
        "learner_id",
        "attempt_id",
        "question_position",
        "item_id",
        "selected_option",
        "correct_option",
        "correct",
        "concept_id",
        "included_in_final_scoring",
        "sequence_marker",
        "raw_event_no",
        "synthetic_record_id",
    ]
    parameter_fields = [
        "cohort_id",
        "synthetic",
        "learner_id",
        "concept_id",
        "base_probability",
        "concept_offset",
        "response_probability",
        "parameter_semantics",
    ]
    _write_csv(output_dir / "student_response_matrix_v2.csv", matrix_fields, matrix_rows)
    _write_csv(
        output_dir / "all_student_interactions_v2.csv",
        interaction_fields,
        interaction_rows,
    )
    _write_csv(
        output_dir / "scoring_interactions_v2.csv",
        interaction_fields,
        scoring_rows,
    )
    _write_csv(
        output_dir / "synthetic_generation_parameters_v2.csv",
        parameter_fields,
        parameter_rows,
    )

    concept_rates = {
        concept_id: sum(values) / len(values)
        for concept_id, values in sorted(concept_correct.items())
    }
    probabilities = [float(row["response_probability"]) for row in parameter_rows]
    return {
        "cohortId": COHORT_ID,
        "cohortVersion": COHORT_VERSION,
        "synthetic": True,
        "seed": seed,
        "learnerCount": len(matrix_rows),
        "itemCount": len(items),
        "rawRowCount": len(interaction_rows),
        "scoringRowCount": len(scoring_rows),
        "learnerAccuracy": learner_accuracy,
        "conceptResponseRates": concept_rates,
        "generationProbability": {
            "minimum": min(probabilities),
            "maximum": max(probabilities),
            "mean": sum(probabilities) / len(probabilities),
        },
        "allCorrectLearnerCount": sum(value == 1.0 for value in learner_accuracy.values()),
        "allWrongLearnerCount": sum(value == 0.0 for value in learner_accuracy.values()),
        "zeroVarianceConcepts": [
            concept_id
            for concept_id, values in sorted(concept_correct.items())
            if len(set(values)) == 1
        ],
        "uniqueResponsePatternCount": len(response_patterns),
    }


def _load_items(instrument_path: Path) -> list[dict[str, object]]:
    if sha256_file(instrument_path) != EXPECTED_INSTRUMENT_SHA256:
        raise SyntheticV2ContractError("instrument fingerprint mismatch")
    payload = json.loads(instrument_path.read_text(encoding="utf-8"))
    raw_items = payload.get("items") if isinstance(payload, Mapping) else None
    if not isinstance(raw_items, list) or len(raw_items) != ITEM_COUNT:
        raise SyntheticV2ContractError("instrument must contain 150 items")
    items: list[dict[str, object]] = []
    for raw in raw_items:
        if not isinstance(raw, Mapping):
            raise SyntheticV2ContractError("instrument item must be an object")
        mappings = raw.get("final_concept_mapping")
        options = raw.get("options")
        if not isinstance(mappings, list) or len(mappings) != 1:
            raise SyntheticV2ContractError("each item must map to one adjudicated concept")
        if not isinstance(options, list) or len(options) < 2:
            raise SyntheticV2ContractError("each item must contain at least two options")
        option_keys = [str(option["key"]) for option in options if isinstance(option, Mapping)]
        correct = str(raw.get("correct", ""))
        if correct not in option_keys:
            raise SyntheticV2ContractError(f"invalid answer key for {raw.get('item_id')}")
        items.append(
            {
                "item_id": str(raw["item_id"]),
                "position": int(raw["position"]),
                "concept_id": str(mappings[0]),
                "correct_option": correct,
                "option_keys": option_keys,
                "included_in_final_scoring": bool(raw["included_in_final_scoring"]),
            }
        )
    items.sort(key=lambda item: int(item["position"]))
    if [item["item_id"] for item in items] != [f"Q{index:03d}" for index in range(1, 151)]:
        raise SyntheticV2ContractError("instrument item IDs or order are invalid")
    if {item["item_id"] for item in items if not item["included_in_final_scoring"]} != EXCLUDED_ITEM_IDS:
        raise SyntheticV2ContractError("scoring exclusions must be Q017 and Q026")
    mapping = {str(item["item_id"]): str(item["concept_id"]) for item in items}
    if mapping["Q005"] != "C21" or mapping["Q125"] != "C25":
        raise SyntheticV2ContractError("required adjudicated mappings are invalid")
    return items


def _derived_seed(seed: int, learner_id: str) -> int:
    material = f"{seed}:{COHORT_ID}:{learner_id}".encode("ascii")
    return int.from_bytes(hashlib.sha256(material).digest()[:16], "big")


def _clamp(value: float) -> float:
    return min(PROBABILITY_MAX, max(PROBABILITY_MIN, value))


def _selected_option(
    rng: random.Random,
    item: Mapping[str, object],
    is_correct: bool,
) -> str:
    correct = str(item["correct_option"])
    if is_correct:
        return correct
    incorrect = [str(key) for key in item["option_keys"] if str(key) != correct]
    return rng.choice(incorrect)


def _decimal(value: float) -> str:
    if not math.isfinite(value):
        raise SyntheticV2ContractError("non-finite synthetic parameter")
    return f"{value:.12f}"


def _validate_generated(
    raw_rows: Sequence[Mapping[str, object]],
    scoring_rows: Sequence[Mapping[str, object]],
    matrix_rows: Sequence[Mapping[str, object]],
) -> None:
    if len(matrix_rows) != LEARNER_COUNT or len(raw_rows) != 15000 or len(scoring_rows) != 14800:
        raise SyntheticV2ContractError("generated cohort shape is invalid")
    by_learner: dict[str, list[Mapping[str, object]]] = defaultdict(list)
    for row in raw_rows:
        by_learner[str(row["learner_id"])].append(row)
        if str(row["selected_option"]) not in {"A", "B", "C", "D"}:
            raise SyntheticV2ContractError("generated response option is invalid")
    if sorted(by_learner) != [f"SYN2-{index:03d}" for index in range(1, 101)]:
        raise SyntheticV2ContractError("generated learner IDs are invalid")
    for learner_id, rows in by_learner.items():
        item_ids = [str(row["item_id"]) for row in rows]
        if len(rows) != ITEM_COUNT or len(set(item_ids)) != ITEM_COUNT:
            raise SyntheticV2ContractError(f"invalid item coverage for {learner_id}")


def _write_csv(
    path: Path,
    fieldnames: Sequence[str],
    rows: Sequence[Mapping[str, object]],
) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generate frozen synthetic WebDev cohort v2")
    parser.add_argument("--instrument", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--seed", type=int, default=CANONICAL_SEED)
    args = parser.parse_args(argv)
    summary = generate_cohort(args.instrument, args.output, seed=args.seed)
    print(json.dumps(summary, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
