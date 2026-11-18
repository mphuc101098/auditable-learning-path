"""Deterministic verified-response to RQ2 learner-state transformer."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
from collections import defaultdict
from collections.abc import Mapping, Sequence
from pathlib import Path


class LearnerStateContractError(ValueError):
    """Raised when evidence cannot satisfy the frozen learner-state contract."""


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def load_response_rows(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return [dict(row) for row in csv.DictReader(handle)]


def materialize_file(
    *,
    responses_path: Path,
    instrument_path: Path,
    graph_path: Path,
    config_path: Path,
    output_path: Path,
) -> dict[str, object]:
    config = json.loads(config_path.read_text(encoding="utf-8"))
    _verify_file_hash(responses_path, _text(config, "sourceResponseSha256"))
    _verify_file_hash(instrument_path, _text(config, "instrumentSha256"))
    _verify_file_hash(graph_path, _text(config, "graphSha256"))
    payload = materialize_learner_states(load_response_rows(responses_path), config)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(payload, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return payload


def materialize_learner_states(
    rows: Sequence[Mapping[str, object]],
    config: Mapping[str, object],
) -> dict[str, object]:
    normalized_config = _validate_config(config)
    expected_concepts = tuple(normalized_config["expectedConceptIds"])
    expected_set = set(expected_concepts)
    excluded = set(normalized_config["excludedItemIds"])
    remaps = dict(normalized_config["requiredRemaps"])
    expected_learners = int(normalized_config["expectedLearnerCount"])
    expected_responses = normalized_config.get("expectedResponseCountPerLearner")
    ordering = tuple(normalized_config["ordering"])

    by_learner: dict[str, list[dict[str, object]]] = defaultdict(list)
    seen_pairs: set[tuple[str, str]] = set()
    for raw in rows:
        row = _normalize_row(raw)
        learner_id = str(row["student_id"])
        item_id = str(row["item_id"])
        concept_id = str(row["concept_id"])
        if item_id in excluded:
            raise LearnerStateContractError(f"excluded item present in scoring evidence: {item_id}")
        if item_id in remaps and concept_id != remaps[item_id]:
            raise LearnerStateContractError(
                f"required remap mismatch for {item_id}: expected {remaps[item_id]}, got {concept_id}"
            )
        if concept_id not in expected_set:
            raise LearnerStateContractError(f"unknown concept in scoring evidence: {concept_id}")
        pair = (learner_id, item_id)
        if pair in seen_pairs:
            raise LearnerStateContractError(f"duplicate learner/item response: {pair}")
        seen_pairs.add(pair)
        by_learner[learner_id].append(row)

    if len(by_learner) != expected_learners:
        raise LearnerStateContractError(
            f"learner count mismatch: expected {expected_learners}, got {len(by_learner)}"
        )

    config_sha = _canonical_json_sha256(config)
    learners: list[dict[str, object]] = []
    for learner_id in sorted(by_learner):
        learner_rows = sorted(by_learner[learner_id], key=lambda row: _ordering_key(row, ordering))
        if expected_responses is not None and len(learner_rows) != int(expected_responses):
            raise LearnerStateContractError(
                f"response count mismatch for {learner_id}: "
                f"expected {expected_responses}, got {len(learner_rows)}"
            )
        concept_rows: dict[str, list[dict[str, object]]] = defaultdict(list)
        for row in learner_rows:
            concept_rows[str(row["concept_id"])].append(row)
        missing = expected_set - set(concept_rows)
        if missing:
            raise LearnerStateContractError(
                f"missing concept evidence for {learner_id}: {sorted(missing)}"
            )

        mastery: dict[str, float] = {}
        states: dict[str, str] = {}
        evidence_by_concept: dict[str, list[str]] = {}
        concept_states: list[dict[str, object]] = []
        for concept_id in expected_concepts:
            evidence = concept_rows[concept_id]
            value = _bkt_mastery(
                [bool(row["correct"]) for row in evidence],
                normalized_config["parameters"],
            )
            value = round(value, int(normalized_config["roundingDecimals"]))
            status = _status(value, normalized_config["statusThresholds"])
            mastery[concept_id] = value
            states[concept_id] = status
            evidence_by_concept[concept_id] = [
                str(row["raw_lms_record_id"]) for row in evidence
            ]
            concept_states.append(
                {
                    "learnerId": learner_id,
                    "conceptId": concept_id,
                    "mastery": value,
                    "status": status,
                    "evidenceCount": len(evidence),
                    "orderedEvidence": [_evidence_record(row) for row in evidence],
                    "estimator": normalized_config["estimator"],
                    "estimatorVersion": normalized_config["estimatorVersion"],
                    "estimatorConfigSha256": config_sha,
                    "sourceResponseSha256": normalized_config["sourceResponseSha256"],
                    "instrumentSha256": normalized_config["instrumentSha256"],
                }
            )

        learners.append(
            {
                "learnerId": learner_id,
                "totalScore": round(
                    sum(bool(row["correct"]) for row in learner_rows) / len(learner_rows),
                    int(normalized_config["roundingDecimals"]),
                ),
                "mappingVersion": normalized_config["mappingVersion"],
                "mastery": mastery,
                "states": states,
                "evidenceByConcept": evidence_by_concept,
                "conceptStates": concept_states,
            }
        )

    return {
        "schemaVersion": normalized_config["schemaVersion"],
        "estimator": normalized_config["estimator"],
        "estimatorVersion": normalized_config["estimatorVersion"],
        "estimatorConfigSha256": config_sha,
        "sourceResponseSha256": normalized_config["sourceResponseSha256"],
        "instrumentSha256": normalized_config["instrumentSha256"],
        "graphSha256": normalized_config["graphSha256"],
        "mappingVersion": normalized_config["mappingVersion"],
        "learnerCount": len(learners),
        "conceptCount": len(expected_concepts),
        "interactionSemantics": "ordered_post_assessment_diagnostic_evidence",
        "learners": learners,
    }


def _validate_config(config: Mapping[str, object]) -> dict[str, object]:
    required = {
        "schemaVersion",
        "estimator",
        "estimatorVersion",
        "parameters",
        "statusThresholds",
        "ordering",
        "mappingVersion",
        "expectedConceptIds",
        "expectedLearnerCount",
        "excludedItemIds",
        "requiredRemaps",
        "missingConceptPolicy",
        "roundingDecimals",
        "sourceResponseSha256",
        "instrumentSha256",
        "graphSha256",
    }
    missing = required - set(config)
    if missing:
        raise LearnerStateContractError(f"learner-state config is missing: {sorted(missing)}")
    if config["estimator"] != "fixed_bkt" or config["estimatorVersion"] != "bkt-graph-v1":
        raise LearnerStateContractError("unsupported learner-state estimator")
    if config["missingConceptPolicy"] != "error":
        raise LearnerStateContractError("missingConceptPolicy must be error")
    parameters = config["parameters"]
    thresholds = config["statusThresholds"]
    if not isinstance(parameters, Mapping) or not isinstance(thresholds, Mapping):
        raise LearnerStateContractError("invalid learner-state parameters")
    for key in ("initialMastery", "learn", "guess", "slip"):
        _probability(parameters.get(key), key)
    developing = _probability(thresholds.get("developing"), "developing threshold")
    strong = _probability(thresholds.get("strong"), "strong threshold")
    if developing >= strong:
        raise LearnerStateContractError("status thresholds must be increasing")
    concepts = config["expectedConceptIds"]
    if not isinstance(concepts, list) or not concepts or len(concepts) != len(set(concepts)):
        raise LearnerStateContractError("expectedConceptIds must be a non-empty unique list")
    if not isinstance(config["expectedLearnerCount"], int) or int(config["expectedLearnerCount"]) <= 0:
        raise LearnerStateContractError("expectedLearnerCount must be positive")
    if not isinstance(config["ordering"], list) or not config["ordering"]:
        raise LearnerStateContractError("ordering must be a non-empty list")
    for key in ("sourceResponseSha256", "instrumentSha256", "graphSha256"):
        value = _text(config, key)
        if len(value) != 64 or any(character not in "0123456789abcdef" for character in value.lower()):
            raise LearnerStateContractError(f"{key} must be a SHA-256 fingerprint")
    return dict(config)


def _normalize_row(raw: Mapping[str, object]) -> dict[str, object]:
    required = (
        "student_id",
        "attempt_id",
        "question_position",
        "item_id",
        "correct",
        "concept_id",
        "event_time",
        "included_in_final_scoring",
        "raw_event_no",
        "raw_lms_record_id",
    )
    missing = [key for key in required if key not in raw or str(raw[key]).strip() == ""]
    if missing:
        raise LearnerStateContractError(f"response row is missing fields: {missing}")
    if str(raw["included_in_final_scoring"]).strip().lower() != "true":
        raise LearnerStateContractError("non-scoring response present in scoring evidence")
    correct_text = str(raw["correct"]).strip()
    if correct_text not in {"0", "1"}:
        raise LearnerStateContractError("correct must be 0 or 1")
    try:
        position = int(str(raw["question_position"]))
        event_no = int(str(raw["raw_event_no"]))
    except ValueError as error:
        raise LearnerStateContractError("response ordering fields must be integers") from error
    return {
        **{key: str(raw[key]).strip() for key in required},
        "question_position": position,
        "raw_event_no": event_no,
        "correct": correct_text == "1",
    }


def _ordering_key(row: Mapping[str, object], ordering: Sequence[str]) -> tuple[object, ...]:
    return tuple(row[field] for field in ordering)


def _bkt_mastery(observations: Sequence[bool], parameters: Mapping[str, object]) -> float:
    mastery = float(parameters["initialMastery"])
    learn = float(parameters["learn"])
    guess = float(parameters["guess"])
    slip = float(parameters["slip"])
    for correct in observations:
        if correct:
            numerator = (1.0 - slip) * mastery
            denominator = numerator + guess * (1.0 - mastery)
        else:
            numerator = slip * mastery
            denominator = numerator + (1.0 - guess) * (1.0 - mastery)
        posterior = numerator / denominator if denominator else mastery
        mastery = posterior + (1.0 - posterior) * learn
    return max(0.0, min(1.0, mastery))


def _status(mastery: float, thresholds: Mapping[str, object]) -> str:
    if mastery >= float(thresholds["strong"]):
        return "strong"
    if mastery >= float(thresholds["developing"]):
        return "developing"
    return "gap"


def _evidence_record(row: Mapping[str, object]) -> dict[str, object]:
    return {
        "itemId": row["item_id"],
        "questionPosition": row["question_position"],
        "correct": row["correct"],
        "eventTime": row["event_time"],
        "rawEventNo": row["raw_event_no"],
        "rawLmsRecordId": row["raw_lms_record_id"],
    }


def _canonical_json_sha256(value: Mapping[str, object]) -> str:
    encoded = json.dumps(value, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _verify_file_hash(path: Path, expected: str) -> None:
    actual = sha256_file(path)
    if actual != expected.lower():
        raise LearnerStateContractError(
            f"fingerprint mismatch for {path}: expected {expected.lower()}, got {actual}"
        )


def _probability(value: object, name: str) -> float:
    if not isinstance(value, int | float):
        raise LearnerStateContractError(f"{name} must be numeric")
    number = float(value)
    if not math.isfinite(number) or not 0.0 <= number <= 1.0:
        raise LearnerStateContractError(f"{name} must be in [0,1]")
    return number


def _text(value: Mapping[str, object], key: str) -> str:
    item = value.get(key)
    if not isinstance(item, str) or not item.strip():
        raise LearnerStateContractError(f"{key} must be non-empty text")
    return item.strip()


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Materialize frozen RQ2 learner states")
    parser.add_argument("--responses", type=Path, required=True)
    parser.add_argument("--instrument", type=Path, required=True)
    parser.add_argument("--graph", type=Path, required=True)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    payload = materialize_file(
        responses_path=args.responses,
        instrument_path=args.instrument,
        graph_path=args.graph,
        config_path=args.config,
        output_path=args.output,
    )
    print(
        json.dumps(
            {
                "status": "PASS",
                "learnerCount": payload["learnerCount"],
                "conceptCount": payload["conceptCount"],
                "output": str(args.output),
            },
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
