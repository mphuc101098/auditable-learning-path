"""Fail-closed audit and normalization for the candidate real WebDev cohort.

This module derives response correctness and cohort metadata only. It must not
estimate mastery or execute any RQ2 path method.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
from statistics import median
from typing import Mapping, Sequence


EXPECTED_RAW_SHA256 = "613e2f38b3f230429599fbce95818ac2eb73e0d5b81e0858991073625e0fe97f"
EXPECTED_INSTRUMENT_SHA256 = "708377c1b3fcd48b2c2296184b17f2fff772310ea621741007d7c6c8eb25b865"
EXPECTED_GRAPH_SHA256 = "baa46bb6dd54ac09a28dd5ea82d4745da86167a8433969bcc6d53b3a371b7769"
EXPECTED_USABLE_ITEM_SET_SHA256 = "db7fb3558f2128e74c6414e91d195994af0efdf779d5e5bb43d8e4f0ac744338"
EXPECTED_QUIZ_ID = "HISTORICAL-PACK-1"
EXPECTED_QUIZ_VERSION = "1.0.0"
EXCLUDED_ITEMS = frozenset({"Q017", "Q026"})
REQUIRED_REMAPS = {"Q005": "C21", "Q125": "C25"}
NORMALIZATION_VERSION = "rq2-real-response-normalizer-v1.0.0"

REQUIRED_COLUMNS = (
    "source_system",
    "exported_at",
    "course_id",
    "quiz_id",
    "quiz_version",
    "attempt_id",
    "attempt_no",
    "student_id",
    "attempt_started_at",
    "attempt_submitted_at",
    "attempt_status",
    "lms_record_id",
    "event_no",
    "event_type",
    "question_position",
    "item_id",
    "value",
    "detail",
    "event_time",
)

OUTPUT_COLUMNS = (
    "student_id",
    "attempt_id",
    "attempt_no",
    "question_position",
    "item_id",
    "selected_answer",
    "correct",
    "concept_id",
    "event_time",
    "source_system",
    "quiz_id",
    "quiz_version",
    "included_in_final_scoring",
    "raw_event_no",
    "raw_lms_record_id",
)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_csv_rows(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames is None:
            raise ValueError("raw source has no CSV header")
        missing = sorted(set(REQUIRED_COLUMNS) - set(reader.fieldnames))
        if missing:
            raise ValueError(f"raw source is missing columns: {missing}")
        return [dict(row) for row in reader]


def validate_event_semantics(rows: Sequence[Mapping[str, str]]) -> dict[str, object]:
    answers: dict[tuple[str, str], str] = {}
    duplicate_pairs: list[tuple[str, str]] = []
    invalid_values: list[str] = []
    for row in rows:
        if row.get("event_type") != "answer":
            continue
        key = (str(row.get("attempt_id", "")), str(row.get("item_id", "")))
        if key in answers:
            duplicate_pairs.append(key)
        value = str(row.get("value", ""))
        if value not in {"A", "B", "C", "D"}:
            invalid_values.append(value)
        answers[key] = value
    if duplicate_pairs:
        raise ValueError(f"duplicate answer events for attempt/item: {duplicate_pairs[:5]}")
    if invalid_values:
        raise ValueError(f"invalid answer values: {sorted(set(invalid_values))}")

    changes = [row for row in rows if row.get("event_type") == "answer_change"]
    mismatch_count = 0
    for row in changes:
        value = str(row.get("value", ""))
        parts = value.split("->")
        if len(parts) != 2 or any(part not in {"A", "B", "C", "D"} for part in parts):
            raise ValueError(f"invalid answer_change value: {value}")
        key = (str(row.get("attempt_id", "")), str(row.get("item_id", "")))
        if answers.get(key) != parts[1]:
            mismatch_count += 1
    if mismatch_count:
        raise ValueError(
            f"answer_change final value differs from canonical answer for {mismatch_count} events"
        )
    return {
        "oneAnswerPerAttemptItem": True,
        "answerChangeFinalMatchesAnswer": True,
        "answerChangeIsSeparateKtObservation": False,
        "answerChangeCount": len(changes),
        "answerChangeMismatchCount": 0,
        "duplicateAnswerPairCount": 0,
        "invalidAnswerValueCount": 0,
    }


def _parse_timestamp(value: str, *, field: str) -> datetime:
    try:
        return datetime.fromisoformat(value)
    except ValueError as error:
        raise ValueError(f"unparseable {field}: {value}") from error


def _usable_item_set_hash(item_ids: Sequence[str]) -> str:
    payload = "\n".join(sorted(item_ids)) + "\n"
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _load_instrument(path: Path) -> dict[str, object]:
    actual_hash = sha256_file(path)
    if actual_hash != EXPECTED_INSTRUMENT_SHA256:
        raise ValueError(
            f"instrument SHA-256 mismatch: expected {EXPECTED_INSTRUMENT_SHA256}, got {actual_hash}"
        )
    payload = json.loads(path.read_text(encoding="utf-8"))
    items = payload.get("items")
    if not isinstance(items, list) or len(items) != 150:
        raise ValueError("instrument must contain exactly 150 items")
    by_id: dict[str, dict[str, object]] = {}
    for item in items:
        if not isinstance(item, dict):
            raise ValueError("invalid instrument item")
        item_id = str(item.get("item_id", ""))
        if not item_id or item_id in by_id:
            raise ValueError("instrument item IDs must be non-empty and unique")
        if item.get("correct") != item.get("historical_answer_key"):
            raise ValueError(f"historical answer key changed for {item_id}")
        final_mapping = item.get("final_concept_mapping")
        historical_mapping = item.get("historical_concept_mapping")
        if not isinstance(final_mapping, list) or len(final_mapping) != 1:
            raise ValueError(f"exactly one final concept is required for {item_id}")
        if item_id in REQUIRED_REMAPS:
            if final_mapping != [REQUIRED_REMAPS[item_id]]:
                raise ValueError(f"required remap mismatch for {item_id}")
        elif final_mapping != historical_mapping:
            raise ValueError(f"unauthorized concept remap for {item_id}")
        expected_included = item_id not in EXCLUDED_ITEMS
        if item.get("included_in_final_scoring") is not expected_included:
            raise ValueError(f"unauthorized scoring inclusion change for {item_id}")
        by_id[item_id] = item
    scoring_ids = [
        item_id for item_id, item in by_id.items()
        if item["included_in_final_scoring"] is True
    ]
    usable_hash = _usable_item_set_hash(scoring_ids)
    if usable_hash != EXPECTED_USABLE_ITEM_SET_SHA256:
        raise ValueError("usable item-set SHA-256 mismatch")
    return {
        "sha256": actual_hash,
        "usableItemSetSha256": usable_hash,
        "items": by_id,
        "itemIds": set(by_id),
        "scoringItemIds": set(scoring_ids),
    }


def _load_graph_catalog(path: Path) -> dict[str, object]:
    actual_hash = sha256_file(path)
    if actual_hash != EXPECTED_GRAPH_SHA256:
        raise ValueError(
            f"graph SHA-256 mismatch: expected {EXPECTED_GRAPH_SHA256}, got {actual_hash}"
        )
    payload = json.loads(path.read_text(encoding="utf-8"))
    nodes = payload.get("nodes")
    if not isinstance(nodes, list):
        raise ValueError("graph nodes are required")
    concepts = {str(node.get("conceptId", "")) for node in nodes if isinstance(node, dict)}
    if len(concepts) != 28 or "" in concepts:
        raise ValueError("graph must contain exactly 28 concept IDs")
    return {"sha256": actual_hash, "concepts": concepts}


def _audit_raw_rows(rows: Sequence[Mapping[str, str]], raw_sha256: str) -> dict[str, object]:
    if not rows:
        raise ValueError("raw source is empty")
    source_values = Counter(row["source_system"] for row in rows)
    quiz_values = Counter(row["quiz_id"] for row in rows)
    version_values = Counter(row["quiz_version"] for row in rows)
    attempt_no_values = Counter(row["attempt_no"] for row in rows)
    if source_values != {"moodle": len(rows)}:
        raise ValueError(f"unexpected source_system values: {dict(source_values)}")
    if quiz_values != {EXPECTED_QUIZ_ID: len(rows)}:
        raise ValueError(f"unexpected quiz_id values: {dict(quiz_values)}")
    if version_values != {EXPECTED_QUIZ_VERSION: len(rows)}:
        raise ValueError(f"unexpected quiz_version values: {dict(version_values)}")
    if attempt_no_values != {"1": len(rows)}:
        raise ValueError(f"unexpected attempt_no values: {dict(attempt_no_values)}")

    lms_ids = [row["lms_record_id"] for row in rows]
    attempt_events = [(row["attempt_id"], row["event_no"]) for row in rows]
    duplicate_lms = len(lms_ids) - len(set(lms_ids))
    duplicate_attempt_event = len(attempt_events) - len(set(attempt_events))
    if duplicate_lms or duplicate_attempt_event:
        raise ValueError("duplicate raw event identifiers")

    by_attempt: dict[str, list[Mapping[str, str]]] = defaultdict(list)
    for row in rows:
        by_attempt[row["attempt_id"]].append(row)
    event_order_errors: list[str] = []
    event_time_order_errors: list[str] = []
    for attempt_id, attempt_rows in by_attempt.items():
        event_numbers = [int(row["event_no"]) for row in attempt_rows]
        event_times = [_parse_timestamp(row["event_time"], field="event_time") for row in attempt_rows]
        if event_numbers != sorted(event_numbers):
            event_order_errors.append(attempt_id)
        if event_times != sorted(event_times):
            event_time_order_errors.append(attempt_id)
    if event_order_errors or event_time_order_errors:
        raise ValueError("raw events are not ordered within attempt")

    status_by_attempt: dict[str, str] = {}
    student_by_attempt: dict[str, str] = {}
    for attempt_id, attempt_rows in by_attempt.items():
        statuses = {row["attempt_status"] for row in attempt_rows}
        students = {row["student_id"] for row in attempt_rows}
        if len(statuses) != 1 or len(students) != 1:
            raise ValueError(f"inconsistent attempt metadata for {attempt_id}")
        status_by_attempt[attempt_id] = next(iter(statuses))
        student_by_attempt[attempt_id] = next(iter(students))

    answer_rows = [row for row in rows if row["event_type"] == "answer"]
    missing_item_on_answer = sum(not row["item_id"].strip() for row in answer_rows)
    invalid_answers = sum(row["value"] not in {"A", "B", "C", "D"} for row in answer_rows)
    positions = sorted({int(row["question_position"]) for row in answer_rows})
    position_items: dict[int, set[str]] = defaultdict(set)
    for row in answer_rows:
        position_items[int(row["question_position"])].add(row["item_id"])
    position_mapping_unique = all(len(item_ids) == 1 for item_ids in position_items.values())
    if positions != list(range(1, 151)) or not position_mapping_unique:
        raise ValueError("question position coverage or position/item mapping is invalid")
    return {
        "rawSha256": raw_sha256,
        "rawEventCount": len(rows),
        "columns": list(REQUIRED_COLUMNS),
        "columnTypes": {
            "attempt_no": "integer",
            "event_no": "integer",
            "question_position": "integer or empty",
            "exported_at": "ISO-8601 datetime",
            "attempt_started_at": "ISO-8601 datetime",
            "attempt_submitted_at": "ISO-8601 datetime or empty",
            "event_time": "ISO-8601 datetime",
            "remaining_columns": "string",
        },
        "sourceSystemDistribution": dict(sorted(source_values.items())),
        "quizIdDistribution": dict(sorted(quiz_values.items())),
        "quizVersionDistribution": dict(sorted(version_values.items())),
        "attemptNoDistribution": dict(sorted(attempt_no_values.items())),
        "eventTypeDistribution": dict(sorted(Counter(row["event_type"] for row in rows).items())),
        "attemptStatusDistribution": dict(sorted(Counter(status_by_attempt.values()).items())),
        "learnerCount": len(set(student_by_attempt.values())),
        "attemptCount": len(by_attempt),
        "uniqueAnswerItemCount": len({row["item_id"] for row in answer_rows}),
        "questionPositionCoverage": {
            "count": len(positions),
            "minimum": min(positions),
            "maximum": max(positions),
            "positionToItemIsUnique": position_mapping_unique,
        },
        "duplicateLmsRecordIdCount": duplicate_lms,
        "duplicateAttemptEventNoCount": duplicate_attempt_event,
        "missingLearnerIdCount": sum(not row["student_id"].strip() for row in rows),
        "missingAttemptIdCount": sum(not row["attempt_id"].strip() for row in rows),
        "missingItemIdOnAnswerCount": missing_item_on_answer,
        "invalidAnswerValueCount": invalid_answers,
        "eventTimeParseability": "PASS",
        "eventNoOrder": "PASS",
        "eventTimeOrder": "PASS",
    }


def _primary_attempts(
    rows: Sequence[Mapping[str, str]],
    instrument_item_ids: set[str],
) -> tuple[set[str], dict[str, object]]:
    by_attempt: dict[str, list[Mapping[str, str]]] = defaultdict(list)
    for row in rows:
        by_attempt[row["attempt_id"]].append(row)
    primary: set[str] = set()
    status_counts: Counter[str] = Counter()
    completed_integrity_errors: list[str] = []
    for attempt_id, attempt_rows in by_attempt.items():
        status = attempt_rows[0]["attempt_status"]
        status_counts[status] += 1
        if status != "completed":
            continue
        answers = [row for row in attempt_rows if row["event_type"] == "answer"]
        answer_items = {row["item_id"] for row in answers}
        if len(answers) != 150 or answer_items != instrument_item_ids:
            completed_integrity_errors.append(attempt_id)
            continue
        primary.add(attempt_id)
    if completed_integrity_errors:
        raise ValueError(
            "completed attempts lack exactly 150 canonical answers: "
            + ", ".join(completed_integrity_errors)
        )
    return primary, {
        "attemptCount": len(primary),
        "learnerCount": len({
            row["student_id"] for row in rows if row["attempt_id"] in primary
        }),
        "completedAttemptCount": status_counts["completed"],
        "inProgressAttemptCount": status_counts["in_progress"],
        "abandonedAttemptCount": status_counts["abandoned"],
        "selectionRule": (
            "attempt_status=completed AND exactly one canonical answer for all 150 "
            "instrument items AND quiz_id=HISTORICAL-PACK-1 AND quiz_version=1.0.0"
        ),
    }


def _normalize_responses(
    rows: Sequence[Mapping[str, str]],
    primary_attempts: set[str],
    instrument: Mapping[str, object],
) -> tuple[list[dict[str, str]], list[dict[str, str]]]:
    items = instrument["items"]
    historical: list[dict[str, str]] = []
    scoring: list[dict[str, str]] = []
    for row in rows:
        if row["attempt_id"] not in primary_attempts or row["event_type"] != "answer":
            continue
        item = items.get(row["item_id"])
        if not isinstance(item, Mapping):
            raise ValueError(f"raw answer references unknown item {row['item_id']}")
        if int(row["question_position"]) != int(item["position"]):
            raise ValueError(f"question position mismatch for {row['item_id']}")
        mapping = item["final_concept_mapping"]
        included = item["included_in_final_scoring"] is True
        normalized = {
            "student_id": row["student_id"],
            "attempt_id": row["attempt_id"],
            "attempt_no": row["attempt_no"],
            "question_position": row["question_position"],
            "item_id": row["item_id"],
            "selected_answer": row["value"],
            "correct": "1" if row["value"] == item["historical_answer_key"] else "0",
            "concept_id": str(mapping[0]),
            "event_time": row["event_time"],
            "source_system": row["source_system"],
            "quiz_id": row["quiz_id"],
            "quiz_version": row["quiz_version"],
            "included_in_final_scoring": "true" if included else "false",
            "raw_event_no": row["event_no"],
            "raw_lms_record_id": row["lms_record_id"],
        }
        historical.append(normalized)
        if included:
            scoring.append(dict(normalized))
    return historical, scoring


def _concept_coverage(
    scoring: Sequence[Mapping[str, str]],
    graph_concepts: set[str],
) -> dict[str, object]:
    per_learner: dict[str, Counter[str]] = defaultdict(Counter)
    global_counts: Counter[str] = Counter()
    for row in scoring:
        learner = row["student_id"]
        concept = row["concept_id"]
        per_learner[learner][concept] += 1
        global_counts[concept] += 1
    missing = {
        learner: sorted(graph_concepts - set(counts))
        for learner, counts in per_learner.items()
        if graph_concepts - set(counts)
    }
    return {
        "globalConceptCount": len(global_counts),
        "allGraphConceptsRepresented": set(global_counts) == graph_concepts,
        "globalResponsesPerConcept": dict(sorted(global_counts.items())),
        "responsesPerLearnerConcept": {
            learner: dict(sorted(counts.items()))
            for learner, counts in sorted(per_learner.items())
        },
        "learnersWithMissingConcepts": missing,
    }


def _quality_audit(
    rows: Sequence[Mapping[str, str]],
    historical: Sequence[Mapping[str, str]],
    scoring: Sequence[Mapping[str, str]],
    primary_attempts: set[str],
) -> dict[str, object]:
    per_question: dict[str, list[int]] = defaultdict(list)
    per_concept: dict[str, list[int]] = defaultdict(list)
    for row in scoring:
        correct = int(row["correct"])
        per_question[row["item_id"]].append(correct)
        per_concept[row["concept_id"]].append(correct)
    correctness = {
        item: sum(values) / len(values) for item, values in sorted(per_question.items())
    }
    durations: dict[str, float] = {}
    by_attempt: dict[str, list[Mapping[str, str]]] = defaultdict(list)
    for row in rows:
        by_attempt[row["attempt_id"]].append(row)
    for attempt_id in primary_attempts:
        attempt_rows = by_attempt[attempt_id]
        start = _parse_timestamp(attempt_rows[0]["attempt_started_at"], field="attempt_started_at")
        submitted_text = attempt_rows[0]["attempt_submitted_at"]
        if not submitted_text:
            raise ValueError(f"completed attempt has no submitted time: {attempt_id}")
        submitted = _parse_timestamp(submitted_text, field="attempt_submitted_at")
        durations[attempt_id] = (submitted - start).total_seconds()
    duration_values = sorted(durations.values())
    behavior = {
        event_type: Counter(
            row["attempt_id"] for row in rows if row["event_type"] == event_type
        )
        for event_type in ("answer_change", "mark_for_review", "tab_switch")
    }
    answered_by_learner = Counter(
        row["student_id"] for row in rows if row["event_type"] == "answer"
    )
    return {
        "answerDistributionHistorical": dict(sorted(Counter(row["selected_answer"] for row in historical).items())),
        "answerDistributionScoring": dict(sorted(Counter(row["selected_answer"] for row in scoring).items())),
        "perQuestionCorrectnessRate": correctness,
        "perConceptEvidenceCount": {
            concept: len(values) for concept, values in sorted(per_concept.items())
        },
        "perConceptCorrectnessRate": {
            concept: sum(values) / len(values) for concept, values in sorted(per_concept.items())
        },
        "questionsAtZeroPercentCorrect": sorted(item for item, value in correctness.items() if value == 0.0),
        "questionsAtOneHundredPercentCorrect": sorted(item for item, value in correctness.items() if value == 1.0),
        "completedAttemptDurationSeconds": {
            "minimum": min(duration_values),
            "median": median(duration_values),
            "maximum": max(duration_values),
        },
        "veryFastThresholdSeconds": 300,
        "verySlowThresholdSeconds": 7200,
        "veryFastAttemptIds": sorted(key for key, value in durations.items() if value < 300),
        "verySlowAttemptIds": sorted(key for key, value in durations.items() if value > 7200),
        "answerChangeCountByAttempt": dict(sorted(behavior["answer_change"].items())),
        "markForReviewCountByAttempt": dict(sorted(behavior["mark_for_review"].items())),
        "tabSwitchCountByAttempt": dict(sorted(behavior["tab_switch"].items())),
        "answeredItemCountByLearner": dict(sorted(answered_by_learner.items())),
        "missingnessInPrimaryHistoricalResponses": 0,
        "duplicatePrimaryResponseCount": 0,
        "qualityFlagsAreExclusionRules": False,
    }


def build_real_cohort(
    *,
    raw_path: Path,
    instrument_path: Path,
    graph_path: Path,
    expected_raw_sha256: str = EXPECTED_RAW_SHA256,
) -> dict[str, object]:
    raw_sha = sha256_file(raw_path)
    if raw_sha != expected_raw_sha256:
        raise ValueError(
            f"raw source SHA-256 mismatch: expected {expected_raw_sha256}, got {raw_sha}"
        )
    rows = read_csv_rows(raw_path)
    semantics = validate_event_semantics(rows)
    instrument = _load_instrument(instrument_path)
    graph = _load_graph_catalog(graph_path)
    raw_audit = _audit_raw_rows(rows, raw_sha)
    primary_attempts, primary = _primary_attempts(rows, instrument["itemIds"])
    historical, scoring = _normalize_responses(rows, primary_attempts, instrument)
    primary["historicalResponseCount"] = len(historical)
    primary["finalScoringResponseCount"] = len(scoring)
    if len(historical) != len(primary_attempts) * 150:
        raise ValueError("historical response count is inconsistent with primary attempts")
    if len(scoring) != len(primary_attempts) * 148:
        raise ValueError("final scoring response count is inconsistent with primary attempts")
    coverage = _concept_coverage(scoring, graph["concepts"])
    if not coverage["allGraphConceptsRepresented"]:
        raise ValueError("primary scoring view does not represent all 28 graph concepts")
    return {
        "rawPath": str(raw_path.resolve()),
        "rawRows": rows,
        "rawAudit": raw_audit,
        "eventSemantics": semantics,
        "instrument": {
            "sha256": instrument["sha256"],
            "usableItemSetSha256": instrument["usableItemSetSha256"],
            "historicalItemCount": 150,
            "scoringItemCount": 148,
        },
        "graph": {"sha256": graph["sha256"], "conceptCount": 28},
        "primaryCohort": primary,
        "historicalResponses": historical,
        "scoringResponses": scoring,
        "conceptCoverage": coverage,
        "qualityAudit": _quality_audit(rows, historical, scoring, primary_attempts),
    }


def _write_csv(path: Path, rows: Sequence[Mapping[str, str]]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=OUTPUT_COLUMNS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def _write_json(path: Path, payload: Mapping[str, object]) -> None:
    path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def materialize_real_cohort(
    *,
    result: Mapping[str, object],
    output_dir: Path,
    normalizer_path: Path,
) -> dict[str, object]:
    output_dir.mkdir(parents=True, exist_ok=True)
    historical_path = output_dir / "responses_historical_150.csv"
    scoring_path = output_dir / "responses_rq2_scoring_148.csv"
    _write_csv(historical_path, result["historicalResponses"])
    _write_csv(scoring_path, result["scoringResponses"])
    normalizer_sha = sha256_file(normalizer_path)
    raw_manifest = {
        "schemaVersion": "1.0.0",
        "status": "TECHNICALLY_VALIDATED",
        "provenanceStatus": "PENDING_HUMAN_ATTESTATION",
        "sourcePath": result["rawPath"],
        "sourceFilename": Path(result["rawPath"]).name,
        "expectedCandidateFilename": "interaction_log_2026-08-06.csv",
        "sha256": result["rawAudit"]["rawSha256"],
        "rawDataModified": False,
        "normalizationVersion": NORMALIZATION_VERSION,
        "normalizationCodePath": str(normalizer_path),
        "normalizationCodeSha256": normalizer_sha,
        "audit": result["rawAudit"],
        "eventSemantics": result["eventSemantics"],
    }
    raw_manifest_path = output_dir / "raw_source_manifest.json"
    _write_json(raw_manifest_path, raw_manifest)
    primary_manifest = {
        "schemaVersion": "1.0.0",
        "status": "NORMALIZED_PENDING_HUMAN_ATTESTATION",
        "provenance_status": "PENDING_HUMAN_ATTESTATION",
        "raw_source_filename": Path(result["rawPath"]).name,
        "raw_source_sha256": result["rawAudit"]["rawSha256"],
        "source_system": "moodle",
        "source_description": "Partner Educational Center A (human attestation pending)",
        "center_public_identity_required": False,
        "quiz_id": EXPECTED_QUIZ_ID,
        "quiz_version": EXPECTED_QUIZ_VERSION,
        "collection_export_date": "2026-08-06 (from raw metadata; human confirmation pending)",
        "learner_count_raw": result["rawAudit"]["learnerCount"],
        "attempt_count_raw": result["rawAudit"]["attemptCount"],
        "completed_attempt_count": result["primaryCohort"]["completedAttemptCount"],
        "primary_learner_count": result["primaryCohort"]["learnerCount"],
        "raw_event_count": result["rawAudit"]["rawEventCount"],
        "historical_response_count": result["primaryCohort"]["historicalResponseCount"],
        "final_scoring_response_count": result["primaryCohort"]["finalScoringResponseCount"],
        "historical_instrument_sha256": result["instrument"]["sha256"],
        "usable_item_set_sha256": result["instrument"]["usableItemSetSha256"],
        "graph_sha256": result["graph"]["sha256"],
        "excluded_items": sorted(EXCLUDED_ITEMS),
        "remapped_items": REQUIRED_REMAPS,
        "identity_policy": "Use existing pseudonymous learner and attempt IDs; no deanonymization",
        "privacy_access_note": "Raw source is restricted research data pending source attestation",
        "normalization_code_sha256": normalizer_sha,
        "normalized_files": {
            "historical": {
                "path": str(historical_path),
                "sha256": sha256_file(historical_path),
                "rows": len(result["historicalResponses"]),
            },
            "scoring": {
                "path": str(scoring_path),
                "sha256": sha256_file(scoring_path),
                "rows": len(result["scoringResponses"]),
            },
        },
        "primary_cohort_rule": result["primaryCohort"]["selectionRule"],
        "attrition": {
            "in_progress_attempts": result["primaryCohort"]["inProgressAttemptCount"],
            "abandoned_attempts": result["primaryCohort"]["abandonedAttemptCount"],
        },
        "concept_coverage": result["conceptCoverage"],
        "quality_audit": result["qualityAudit"],
        "known_limitations": [
            "Source authenticity is pending human/source attestation",
            "One diagnostic attempt per learner does not support longitudinal claims",
            "Quality flags are descriptive and do not exclude learners",
        ],
        "final_rq2_execution_authorized": False,
    }
    primary_manifest_path = output_dir / "primary_real_cohort_manifest.json"
    _write_json(primary_manifest_path, primary_manifest)
    return {
        "rawSourceManifest": raw_manifest_path,
        "primaryManifest": primary_manifest_path,
        "historicalResponses": historical_path,
        "scoringResponses": scoring_path,
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Normalize the exact candidate real RQ2 cohort")
    parser.add_argument("--raw", type=Path, required=True)
    parser.add_argument("--instrument", type=Path, required=True)
    parser.add_argument("--graph", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    result = build_real_cohort(
        raw_path=args.raw,
        instrument_path=args.instrument,
        graph_path=args.graph,
    )
    outputs = materialize_real_cohort(
        result=result,
        output_dir=args.output,
        normalizer_path=Path(__file__).resolve(),
    )
    print(json.dumps({key: str(value) for key, value in outputs.items()}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
