"""Deterministic blinded expert-path review package generator."""

from __future__ import annotations

import hashlib
import random
from typing import Mapping, Sequence

METHODS = ("B0", "B1", "B2", "B3", "PROPOSED")
EXPERT_CASE_COUNT = 15
REQUIRED_EXPERT_COUNT = 2
RATING_DIMENSIONS = (
    "appropriateness",
    "prerequisite_ordering",
    "personalization_weakness_match",
    "efficiency_path_length_reasonableness",
    "usefulness",
    "overall_rating",
)
EVALUATION_FIELDS = (
    *RATING_DIMENSIONS,
    "preferred_path",
    "comment",
)


def generate_blinded_review_package(
    learners: Sequence[Mapping[str, object]],
    method_paths: Mapping[str, Mapping[str, Sequence[str]]],
    *,
    seed: int = 20260824,
) -> tuple[dict[str, object], dict[str, object]]:
    normalized = _normalize_learners(learners)
    if len(normalized) < 12:
        raise ValueError("expert review requires at least 12 eligible learners")
    strata = _score_strata(normalized)
    selected: list[dict[str, object]] = []
    for stratum, rows in strata.items():
        rng = random.Random(f"{seed}:{stratum}")
        shuffled = sorted(rows, key=lambda row: rng.random())
        selected.extend(shuffled[: min(EXPERT_CASE_COUNT // 3, len(shuffled))])
    selected = _ensure_root_gap_cases(selected, strata, target=min(5, len(selected)))
    if not 12 <= len(selected) <= 20:
        raise ValueError(f"expert review case count is outside 12-20: {len(selected)}")
    selected.sort(key=lambda row: (row["scoreStratum"], _hashed_id(str(row["learnerId"]))))

    cases: list[dict[str, object]] = []
    key_cases: list[dict[str, object]] = []
    for index, learner in enumerate(selected, start=1):
        learner_id = str(learner["learnerId"])
        if learner_id not in method_paths:
            raise ValueError(f"missing method paths for learner {learner_id}")
        paths = method_paths[learner_id]
        missing = set(METHODS) - set(paths)
        if missing:
            raise ValueError(f"missing methods for learner {learner_id}: {sorted(missing)}")
        case_id = f"CASE-{index:03d}"
        methods = list(METHODS)
        random.Random(f"{seed}:{case_id}").shuffle(methods)
        labels = [f"Path {chr(65 + item)}" for item in range(len(methods))]
        cases.append(
            {
                "caseId": case_id,
                "scoreStratum": learner["scoreStratum"],
                "rootGaps": list(learner["rootGaps"]),
                "evidence": learner["evidence"],
                "paths": [
                    {"label": label, "conceptPath": list(paths[method])}
                    for label, method in zip(labels, methods, strict=True)
                ],
                "ratings": {
                    label: {dimension: None for dimension in RATING_DIMENSIONS}
                    for label in labels
                },
                "preferredPath": None,
                "comment": "",
            }
        )
        key_cases.append(
            {
                "caseId": case_id,
                "learnerId": learner_id,
                "labelToMethod": dict(zip(labels, methods, strict=True)),
            }
        )
    package = {
        "schemaVersion": "1.0.0",
        "seed": seed,
        "blinded": True,
        "requiredExpertCount": REQUIRED_EXPERT_COUNT,
        "caseSelection": {
            "caseCount": EXPERT_CASE_COUNT,
            "strategy": "five seeded learners from each score third",
            "minimumRootGapCases": 5,
            "replacement": "same score stratum, ascending hashed learner ID",
            "methodOutcomesUsedForSelection": False,
        },
        "ratingScale": {"minimum": 1, "maximum": 5},
        "ratingDimensions": list(RATING_DIMENSIONS),
        "evaluationFields": list(EVALUATION_FIELDS),
        "cases": cases,
    }
    key = {
        "schemaVersion": "1.0.0",
        "restricted": True,
        "warning": "Do not provide this key to reviewers before ratings are locked.",
        "cases": key_cases,
    }
    return package, key


def _normalize_learners(learners: Sequence[Mapping[str, object]]) -> list[dict[str, object]]:
    seen: set[str] = set()
    result: list[dict[str, object]] = []
    for learner in learners:
        learner_id = str(learner.get("learnerId", "")).strip()
        score = learner.get("totalScore")
        roots = learner.get("rootGaps", [])
        if not learner_id or learner_id in seen:
            raise ValueError("learner IDs must be non-empty and unique")
        if not isinstance(score, int | float):
            raise ValueError(f"totalScore is required for {learner_id}")
        if not isinstance(roots, Sequence) or isinstance(roots, str):
            raise ValueError(f"rootGaps must be a sequence for {learner_id}")
        seen.add(learner_id)
        result.append(
            {
                "learnerId": learner_id,
                "totalScore": float(score),
                "rootGaps": [str(value) for value in roots],
                "evidence": learner.get("evidence", {}),
            }
        )
    return result


def _score_strata(learners: Sequence[dict[str, object]]) -> dict[str, list[dict[str, object]]]:
    ordered = sorted(learners, key=lambda row: (float(row["totalScore"]), str(row["learnerId"])))
    names = ("low", "middle", "high")
    strata = {name: [] for name in names}
    for index, learner in enumerate(ordered):
        bucket = min(2, index * 3 // max(1, len(ordered)))
        row = dict(learner)
        row["scoreStratum"] = names[bucket]
        strata[names[bucket]].append(row)
    return strata


def _ensure_root_gap_cases(
    selected: Sequence[dict[str, object]],
    strata: Mapping[str, Sequence[dict[str, object]]],
    *,
    target: int,
) -> list[dict[str, object]]:
    result = list(selected)
    while sum(bool(row["rootGaps"]) for row in result) < target:
        replacement_made = False
        for stratum in ("low", "middle", "high"):
            selected_ids = {str(row["learnerId"]) for row in result}
            candidates = sorted(
                (
                    row for row in strata[stratum]
                    if row["rootGaps"] and str(row["learnerId"]) not in selected_ids
                ),
                key=lambda row: _hashed_id(str(row["learnerId"])),
            )
            removable = sorted(
                (
                    row for row in result
                    if row["scoreStratum"] == stratum and not row["rootGaps"]
                ),
                key=lambda row: _hashed_id(str(row["learnerId"])),
                reverse=True,
            )
            if candidates and removable:
                result[result.index(removable[0])] = dict(candidates[0])
                replacement_made = True
                break
        if not replacement_made:
            break
    return result


def _hashed_id(learner_id: str) -> str:
    return hashlib.sha256(learner_id.encode("utf-8")).hexdigest()
