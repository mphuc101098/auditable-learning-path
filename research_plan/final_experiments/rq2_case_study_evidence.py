"""Fail-closed provenance and attempt eligibility audit for RQ2 case studies.

This module never estimates learner state or generates learning paths.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Mapping, Sequence

from research_plan.final_experiments.rq2_real_cohort import (
    EXPECTED_RAW_SHA256,
    _load_instrument,
    read_csv_rows,
    sha256_file,
)


PROVENANCE_CLASSES = frozenset(
    {"VERIFIED_REAL_BOUND", "REAL_SOURCE_PARTIAL", "UNRESOLVED", "SYNTHETIC", "DERIVED_ONLY"}
)
SOURCE_ID = "SRC-D-LMS-DATA-613E2F38"
AUDIT_COLUMNS = (
    "case_candidate_id",
    "source_id",
    "learner_pseudonym",
    "attempt_id",
    "provenance_class",
    "raw_item_count",
    "recognized_item_count",
    "missing_item_count",
    "duplicate_item_count",
    "unmatched_item_count",
    "excluded_item_count",
    "potentially_scorable_item_count",
    "ordering_source",
    "technically_complete",
    "eligible",
    "eligibility_reasons",
    "source_attempt_binding_sha256",
    "normalized_evidence_sha256",
)


def _sha256_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _canonical_evidence_sha256(rows: Sequence[Mapping[str, str]]) -> str:
    records = [
        {
            "event_no": int(row["event_no"]),
            "event_time": row["event_time"],
            "item_id": row["item_id"],
            "question_position": int(row["question_position"]),
            "selected_answer": row["value"],
        }
        for row in rows
        if row["event_type"] == "answer"
    ]
    records.sort(key=lambda row: (row["event_no"], row["question_position"], row["item_id"]))
    encoded = json.dumps(records, ensure_ascii=True, separators=(",", ":"), sort_keys=True)
    return _sha256_text(encoded)


def audit_candidate_attempts(
    *,
    raw_path: Path,
    instrument_path: Path,
    provenance_class: str,
    expected_raw_sha256: str = EXPECTED_RAW_SHA256,
) -> dict[str, object]:
    if provenance_class not in PROVENANCE_CLASSES:
        raise ValueError(f"unsupported provenance class: {provenance_class}")
    actual_raw_sha256 = sha256_file(raw_path)
    if actual_raw_sha256 != expected_raw_sha256:
        raise ValueError(
            f"raw source SHA-256 mismatch: expected {expected_raw_sha256}, got {actual_raw_sha256}"
        )
    instrument = _load_instrument(instrument_path)
    instrument_ids = set(instrument["itemIds"])
    scoring_ids = set(instrument["scoringItemIds"])
    excluded_ids = instrument_ids - scoring_ids
    raw_rows = read_csv_rows(raw_path)

    by_attempt: dict[str, list[dict[str, str]]] = defaultdict(list)
    attempts_by_learner: dict[str, set[str]] = defaultdict(set)
    for row in raw_rows:
        by_attempt[row["attempt_id"]].append(row)
        attempts_by_learner[row["student_id"]].add(row["attempt_id"])
    multiple_learners = {
        learner for learner, attempts in attempts_by_learner.items() if len(attempts) > 1
    }

    pending: list[dict[str, object]] = []
    for raw_attempt_id, attempt_rows in by_attempt.items():
        learner_ids = {row["student_id"] for row in attempt_rows}
        statuses = {row["attempt_status"] for row in attempt_rows}
        if len(learner_ids) != 1 or len(statuses) != 1:
            raise ValueError(f"inconsistent attempt metadata: {raw_attempt_id}")
        learner_id = next(iter(learner_ids))
        status = next(iter(statuses))
        answer_rows = [row for row in attempt_rows if row["event_type"] == "answer"]
        answer_ids = [row["item_id"] for row in answer_rows]
        recognized = set(answer_ids) & instrument_ids
        duplicates = len(answer_ids) - len(set(answer_ids))
        unmatched = set(answer_ids) - instrument_ids
        missing = instrument_ids - recognized
        excluded_count = len(recognized & excluded_ids)
        scorable_count = len(recognized & scoring_ids)
        ordering_source = (
            "event_time,event_no,question_position,item_id"
            if answer_rows
            and all(
                row["event_time"].strip()
                and row["event_no"].strip()
                and row["question_position"].strip()
                for row in answer_rows
            )
            else "question_position,item_id"
        )
        technically_complete = (
            status == "completed"
            and len(answer_rows) == 150
            and len(recognized) == 150
            and not missing
            and duplicates == 0
            and not unmatched
            and excluded_count == 2
            and scorable_count == 148
        )
        reasons: list[str] = []
        if provenance_class != "VERIFIED_REAL_BOUND":
            reasons.append(f"PROVENANCE_{provenance_class}")
        if status != "completed":
            reasons.append(f"ATTEMPT_STATUS_{status.upper()}")
        if len(answer_rows) != 150:
            reasons.append(f"RAW_ITEM_COUNT_{len(answer_rows)}_NOT_150")
        if len(recognized) != 150:
            reasons.append(f"RECOGNIZED_ITEM_COUNT_{len(recognized)}_NOT_150")
        if missing:
            reasons.append(f"MISSING_ITEMS_{len(missing)}")
        if duplicates:
            reasons.append(f"DUPLICATE_ITEMS_{duplicates}")
        if unmatched:
            reasons.append(f"UNMATCHED_ITEMS_{len(unmatched)}")
        if excluded_count != 2:
            reasons.append(f"EXCLUDED_ITEM_COUNT_{excluded_count}_NOT_2")
        if scorable_count != 148:
            reasons.append(f"SCORABLE_ITEM_COUNT_{scorable_count}_NOT_148")
        if learner_id in multiple_learners:
            reasons.append("MULTIPLE_ATTEMPTS_NO_FROZEN_SELECTION_RULE")
        binding_sha = _sha256_text(
            f"{actual_raw_sha256}\0{learner_id}\0{raw_attempt_id}"
        )
        pending.append(
            {
                "raw_attempt_id": raw_attempt_id,
                "source_id": SOURCE_ID,
                "provenance_class": provenance_class,
                "raw_item_count": len(answer_rows),
                "recognized_item_count": len(recognized),
                "missing_item_count": len(missing),
                "duplicate_item_count": duplicates,
                "unmatched_item_count": len(unmatched),
                "excluded_item_count": excluded_count,
                "potentially_scorable_item_count": scorable_count,
                "ordering_source": ordering_source,
                "technically_complete": technically_complete,
                "eligible": not reasons,
                "eligibility_reasons": reasons,
                "source_attempt_binding_sha256": binding_sha,
                "normalized_evidence_sha256": _canonical_evidence_sha256(answer_rows),
            }
        )

    pending.sort(key=lambda row: str(row["source_attempt_binding_sha256"]))
    attempts: list[dict[str, object]] = []
    for index, row in enumerate(pending, start=1):
        case_id = f"CASE-{index:03d}"
        attempts.append(
            {
                "case_candidate_id": case_id,
                "source_id": row["source_id"],
                "learner_pseudonym": case_id,
                "attempt_id": f"ATTEMPT-BIND-{str(row['source_attempt_binding_sha256'])[:12].upper()}",
                "provenance_class": row["provenance_class"],
                "raw_item_count": row["raw_item_count"],
                "recognized_item_count": row["recognized_item_count"],
                "missing_item_count": row["missing_item_count"],
                "duplicate_item_count": row["duplicate_item_count"],
                "unmatched_item_count": row["unmatched_item_count"],
                "excluded_item_count": row["excluded_item_count"],
                "potentially_scorable_item_count": row["potentially_scorable_item_count"],
                "ordering_source": row["ordering_source"],
                "technically_complete": row["technically_complete"],
                "eligible": row["eligible"],
                "eligibility_reasons": list(row["eligibility_reasons"]),
                "source_attempt_binding_sha256": row["source_attempt_binding_sha256"],
                "normalized_evidence_sha256": row["normalized_evidence_sha256"],
            }
        )
    return {
        "sourceId": SOURCE_ID,
        "rawSourceSha256": actual_raw_sha256,
        "instrumentSha256": instrument["sha256"],
        "usableItemSetSha256": instrument["usableItemSetSha256"],
        "provenanceClass": provenance_class,
        "candidateAttemptCount": len(attempts),
        "technicallyCompleteAttemptCount": sum(bool(row["technically_complete"]) for row in attempts),
        "eligibleAttemptCount": sum(bool(row["eligible"]) for row in attempts),
        "attemptStatusDistribution": dict(
            sorted(Counter(row["attempt_status"] for row in raw_rows).items())
        ),
        "multipleAttemptLearnerCount": len(multiple_learners),
        "attemptSelectionApplied": False,
        "attempts": attempts,
    }


def write_eligibility_audit(path: Path, attempts: Sequence[Mapping[str, object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=AUDIT_COLUMNS)
        writer.writeheader()
        for row in attempts:
            output = dict(row)
            output["technically_complete"] = str(bool(row["technically_complete"])).lower()
            output["eligible"] = str(bool(row["eligible"])).lower()
            output["eligibility_reasons"] = "|".join(str(item) for item in row["eligibility_reasons"])
            writer.writerow({column: output[column] for column in AUDIT_COLUMNS})


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Audit RQ2 case-study evidence eligibility")
    parser.add_argument("--raw", type=Path, required=True)
    parser.add_argument("--instrument", type=Path, required=True)
    parser.add_argument("--provenance-class", choices=sorted(PROVENANCE_CLASSES), required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    result = audit_candidate_attempts(
        raw_path=args.raw,
        instrument_path=args.instrument,
        provenance_class=args.provenance_class,
    )
    write_eligibility_audit(args.output, result["attempts"])
    print(
        json.dumps(
            {
                "candidateAttemptCount": result["candidateAttemptCount"],
                "technicallyCompleteAttemptCount": result["technicallyCompleteAttemptCount"],
                "eligibleAttemptCount": result["eligibleAttemptCount"],
                "provenanceClass": result["provenanceClass"],
                "output": str(args.output),
            },
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
