"""Materialize RQ1 A2/A3/A4 records from already verified audit evidence."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import pandas as pd

from research_plan.final_experiments.protocol_gate import verify_fingerprint


NORMALIZED_SHA256 = "0f5314ef183a7fe480f9d6f577c6a1261c48f7215827ba6388b2b0fcdb944502"
PREPROCESSOR_SHA256 = "f74783e995b505a3ff419df3722d07e5a9a8db50d3864dfca5bbdea056f45b2a"
SPLIT_SEED = 20260818
EXPECTED_INTERACTIONS = {"train": 237291, "validation": 52789, "test": 47921}
EXPECTED_LEARNERS = {"train": 2914, "validation": 624, "test": 625}


def _stable_id_hash(values: list[int]) -> str:
    payload = json.dumps(values, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(payload.encode("ascii")).hexdigest()


def _write_json(path: Path, payload: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def materialize_validation_artifacts(repo_root: Path) -> tuple[Path, Path, Path]:
    profile_path = repo_root / "docs" / "reports" / "assistments" / "dataset_profile.json"
    dataset_path = (
        repo_root
        / "research_plan"
        / "assistments"
        / "derived"
        / "candidate_kt_dataset.csv"
    )
    preprocessor_path = repo_root / "research_plan" / "assistments" / "analyze_dataset.py"
    output_root = repo_root / "final_research" / "rq1"

    profile = json.loads(profile_path.read_text(encoding="utf-8"))
    verify_fingerprint(dataset_path, NORMALIZED_SHA256)
    verify_fingerprint(preprocessor_path, PREPROCESSOR_SHA256)
    if profile["normalized"]["candidate_sha256"] != NORMALIZED_SHA256:
        raise ValueError("dataset profile and normative normalized fingerprint differ")

    split_ids: dict[str, set[int]] = {name: set() for name in EXPECTED_LEARNERS}
    interactions = {name: 0 for name in EXPECTED_INTERACTIONS}
    for chunk in pd.read_csv(
        dataset_path,
        usecols=["student_id", "learner_split"],
        chunksize=100_000,
    ):
        unknown = set(chunk["learner_split"].unique()) - set(split_ids)
        if unknown:
            raise ValueError(f"unknown learner split values: {sorted(unknown)}")
        for split, group in chunk.groupby("learner_split", sort=False):
            interactions[str(split)] += int(len(group))
            split_ids[str(split)].update(int(value) for value in group["student_id"].unique())

    learner_counts = {name: len(values) for name, values in split_ids.items()}
    if interactions != EXPECTED_INTERACTIONS:
        raise ValueError(
            f"materialized interaction counts differ: {interactions} != {EXPECTED_INTERACTIONS}"
        )
    if learner_counts != EXPECTED_LEARNERS:
        raise ValueError(
            f"materialized learner counts differ: {learner_counts} != {EXPECTED_LEARNERS}"
        )
    if any(split_ids[a] & split_ids[b] for a in split_ids for b in split_ids if a < b):
        raise ValueError("learner split overlap detected while materializing manifest")

    data_validation = {
        "stage": "A2",
        "status": "VERIFIED_EXISTING_EVIDENCE",
        "source": profile["source"],
        "normalized": {
            **profile["normalized"],
            "path": "research_plan/assistments/derived/candidate_kt_dataset.csv",
            "sha256": NORMALIZED_SHA256,
            "interactions_by_split": interactions,
        },
        "preprocessing": {
            "path": "research_plan/assistments/analyze_dataset.py",
            "sha256": PREPROCESSOR_SHA256,
            "stepsEvidence": "docs/reports/assistments/tables/preprocessing_steps.csv",
            "duplicateEvidence": "docs/reports/assistments/tables/duplicate_audit.csv",
        },
        "provenance": {
            "profile": "docs/reports/assistments/dataset_profile.json",
            "audit_reexecuted": False,
            "materialization": "Copied verified counts and fingerprints; only current artifact fingerprints and split membership were checked.",
        },
    }

    ordered_ids = {name: sorted(values) for name, values in split_ids.items()}
    split_manifest = {
        "stage": "A3",
        "status": "VERIFIED_EXISTING_EVIDENCE",
        "strategy": "learner-disjoint 70/15/15 after sorting unique learner IDs",
        "rng": "numpy.default_rng",
        "seed": SPLIT_SEED,
        "dataset_sha256": NORMALIZED_SHA256,
        "learners": EXPECTED_LEARNERS,
        "interactions": EXPECTED_INTERACTIONS,
        "learner_id_sha256": {
            name: _stable_id_hash(values) for name, values in ordered_ids.items()
        },
        "learner_ids": ordered_ids,
        "overlap": {
            "train_validation": 0,
            "train_test": 0,
            "validation_test": 0,
        },
        "source": "verified learner_split assignments in candidate_kt_dataset.csv",
        "audit_reexecuted": False,
    }

    leakage_audit = {
        "stage": "A4",
        "status": "VERIFIED_EXISTING_EVIDENCE",
        "dataset_sha256": NORMALIZED_SHA256,
        "preprocessor_sha256": PREPROCESSOR_SHA256,
        "history_fields": [
            "prior_successes",
            "prior_failures",
            "prior_opportunities",
        ],
        "current_response_in_features": False,
        "verified_invariants": [
            "first learner-skill interaction has zero prior history",
            "prior_successes + prior_failures equals prior_opportunities",
            "history is calculated after stable ordering and before current-label use",
            "learner partitions are disjoint",
            "prediction-before-update is covered by RQ1 method tests",
        ],
        "evidence": [
            "research_plan/assistments/analyze_dataset.py",
            "docs/reports/assistments/preprocessing_report.md",
            "research_plan/final_experiments/test_rq1_methods.py",
            "research_plan/final_experiments/test_rq1_training.py",
        ],
        "audit_reexecuted": False,
        "scope": "Materialized from completed preprocessing assertions and focused regression tests; no raw-data audit was rerun.",
    }

    data_path = output_root / "data_validation.json"
    split_path = output_root / "split_manifest.json"
    leakage_path = output_root / "pfa_leakage_audit.json"
    _write_json(data_path, data_validation)
    _write_json(split_path, split_manifest)
    _write_json(leakage_path, leakage_audit)
    return data_path, split_path, leakage_path


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=Path(__file__).resolve().parents[2],
    )
    args = parser.parse_args()
    for path in materialize_validation_artifacts(args.repo_root.resolve()):
        print(path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
