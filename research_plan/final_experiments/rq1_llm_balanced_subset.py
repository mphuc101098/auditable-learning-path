"""Step 12M-B offline eligibility audit and balanced held-out subset freeze.

This module deliberately has no network imports or inference path. It reads
only structural TEST columns and never loads target outcomes or model outputs.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import math
import statistics
from collections import Counter
from pathlib import Path
from typing import Any

import pandas as pd


ROOT = Path(__file__).resolve().parents[2]
OUTPUT = ROOT / "final_research/rq1_llm_baseline/heldout_subset_5000"
DATASET = ROOT / "research_plan/assistments/derived/candidate_kt_dataset.csv"
REGISTRY = ROOT / "final_research/rq1/rq1_experiment_registry.json"
SPLIT_MANIFEST = ROOT / "final_research/rq1/split_manifest.json"
FINAL_RUN_MANIFEST = ROOT / "final_research/rq1/final_run/run_manifest.json"
PROMPT_FREEZE = ROOT / "final_research/rq1_llm_baseline/pilot_validation_v2/DIRECT_LLM_PROMPT_FREEZE.json"
PILOT_IMPLEMENTATION = ROOT / "research_plan/final_experiments/rq1_llm_pilot.py"
REQUEST = Path(
    "artifacts/local"
    "STEP_12M_B_ELIGIBILITY_AUDIT_AND_BALANCED_5000_SUBSET_FREEZE_CODEX_REQUEST.md"
)

SEED = 20260904
TARGET_SIZE = 5_000
EXPECTED_TEST_ROWS = 47_921
EXPECTED_ELIGIBLE = 47_161
EXPECTED_INELIGIBLE = 760
EXPECTED_LEARNERS = 625
ELIGIBILITY_VERSION = "rq1-direct-llm-eligibility-1.0.0"
ELIGIBILITY_TEXT = "at least one strictly prior observed event; no selection by correctness or model predictions"
HISTORY_SELECTION_TEXT = "all rows with event_sequence_index strictly less than target event; no truncation"

STRUCTURAL_COLUMNS = (
    "student_id",
    "interaction_order",
    "event_sequence_index",
    "skill_id",
    "learner_split",
    "source_row_id",
)
FORBIDDEN_COLUMNS = {
    "correct",
    "actual",
    "actual_outcome",
    "bkt_probability",
    "pfa_probability",
    "skill_prior",
    "llm_probability",
    "question_text",
    "question_difficulty",
}


class Step12MBError(RuntimeError):
    pass


def sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def file_sha(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def canonical_json(value: Any) -> bytes:
    return (json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")


def _to_csv_bytes(frame: pd.DataFrame) -> bytes:
    stream = io.StringIO(newline="")
    frame.to_csv(stream, index=False, lineterminator="\n")
    return stream.getvalue().encode("utf-8")


def write_once(path: Path, content: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        if path.read_bytes() != content:
            raise Step12MBError(f"IMMUTABLE_ARTIFACT_MISMATCH:{path.name}")
        return
    path.write_bytes(content)


def write_text_once(path: Path, content: str) -> None:
    write_once(path, content.replace("\r\n", "\n").encode("utf-8"))


def _integer_series(frame: pd.DataFrame, column: str) -> pd.Series:
    values = pd.to_numeric(frame[column], errors="coerce")
    if values.isna().any() or (values <= 0).any() or (values % 1 != 0).any():
        raise Step12MBError(f"NONCANONICAL_INTERACTION:{column}")
    return values.astype("int64")


def audit_eligibility(frame: pd.DataFrame) -> pd.DataFrame:
    """Classify structural rows under the already-frozen LLM eligibility rule."""
    required = {"student_id", "interaction_order", "event_sequence_index", "skill_id"}
    missing = required.difference(frame.columns)
    if missing:
        raise Step12MBError("MISSING_STRUCTURAL_COLUMNS:" + ",".join(sorted(missing)))

    result = frame[[column for column in STRUCTURAL_COLUMNS if column in frame.columns]].copy()
    result["student_id"] = _integer_series(result, "student_id")
    result["interaction_order"] = _integer_series(result, "interaction_order")
    result["event_sequence_index"] = _integer_series(result, "event_sequence_index")
    if result.duplicated(["student_id", "interaction_order"]).any():
        raise Step12MBError("DUPLICATE_CANONICAL_TARGET")

    result["canonical_target_index"] = result["interaction_order"]
    result["skill_id"] = pd.to_numeric(result["skill_id"], errors="coerce")
    result = result.sort_values(
        ["student_id", "interaction_order", "event_sequence_index"], kind="mergesort"
    ).reset_index(drop=True)

    history_length = pd.Series(0, index=result.index, dtype="int64")
    for _, learner in result.groupby("student_id", sort=True):
        prior_rows = 0
        for _, event in learner.groupby("event_sequence_index", sort=True):
            history_length.loc[event.index] = prior_rows
            prior_rows += len(event)
    result["history_length"] = history_length

    missing_skill = result["skill_id"].isna()
    invalid_skill = (~missing_skill) & ((result["skill_id"] <= 0) | (result["skill_id"] % 1 != 0))
    no_history = result["history_length"].eq(0)
    result["eligible"] = ~(missing_skill | invalid_skill | no_history)
    result["primary_reason"] = "ELIGIBLE"
    result.loc[no_history, "primary_reason"] = "NO_PRIOR_HISTORY"
    result.loc[invalid_skill, "primary_reason"] = "INVALID_SKILL_ID"
    result.loc[missing_skill, "primary_reason"] = "MISSING_TARGET_SKILL"
    result["skill_id"] = result["skill_id"].astype("Int64")

    totals = result.groupby("student_id")["interaction_order"].transform("size")
    result["learner_total_test_targets"] = totals.astype("int64")
    eligible_counts = result["eligible"].groupby(result["student_id"]).transform("sum")
    result["learner_eligible_targets"] = eligible_counts.astype("int64")
    if FORBIDDEN_COLUMNS.intersection(result.columns):
        raise Step12MBError("OUTCOME_OR_PREDICTION_LEAKAGE")
    return result


def _target_hash(seed: int, learner: int, target_index: int) -> str:
    value = f"RQ1LLM5000|{seed}|{learner}|{target_index}".encode("utf-8")
    return sha256_bytes(value)


def _round_hash(seed: int, round_number: int, learner: int) -> str:
    value = f"RQ1LLM5000-ROUND|{seed}|{round_number}|{learner}".encode("utf-8")
    return sha256_bytes(value)


def balanced_round_robin(audit: pd.DataFrame, target_size: int = TARGET_SIZE, seed: int = SEED) -> pd.DataFrame:
    """Select an exact deterministic water-filled sample from eligible rows."""
    if target_size < 1:
        raise Step12MBError("INVALID_TARGET_SIZE")
    eligible = audit.loc[audit["eligible"]].copy()
    if len(eligible) < target_size:
        raise Step12MBError("ELIGIBLE_POOL_TOO_SMALL")
    if FORBIDDEN_COLUMNS.intersection(eligible.columns):
        raise Step12MBError("OUTCOME_OR_PREDICTION_LEAKAGE")

    eligible["target_rank_sha256"] = [
        _target_hash(seed, int(row.student_id), int(row.canonical_target_index))
        for row in eligible.itertuples()
    ]
    eligible = eligible.sort_values(
        ["student_id", "target_rank_sha256", "canonical_target_index"], kind="mergesort"
    )
    eligible["learner_target_rank"] = eligible.groupby("student_id").cumcount() + 1

    selected: list[pd.DataFrame] = []
    remaining = target_size
    for round_number in range(1, int(eligible["learner_target_rank"].max()) + 1):
        round_rows = eligible.loc[eligible["learner_target_rank"].eq(round_number)].copy()
        if round_rows.empty:
            continue
        round_rows["selection_round"] = round_number
        round_rows["round_learner_sha256"] = [
            _round_hash(seed, round_number, int(value)) for value in round_rows["student_id"]
        ]
        round_rows = round_rows.sort_values(
            ["round_learner_sha256", "student_id", "canonical_target_index"], kind="mergesort"
        )
        take = min(remaining, len(round_rows))
        selected.append(round_rows.iloc[:take].copy())
        remaining -= take
        if remaining == 0:
            break
    if remaining:
        raise Step12MBError("BALANCED_SELECTION_DID_NOT_REACH_TARGET")

    subset = pd.concat(selected, ignore_index=True)
    subset.insert(0, "subset_order", range(1, len(subset) + 1))
    positive_learners = set(eligible["student_id"])
    represented = set(subset["student_id"])
    if target_size >= len(positive_learners) and represented != positive_learners:
        raise Step12MBError("POSITIVE_LEARNER_REPRESENTATION_FAILED")
    if len(subset) != target_size or subset.duplicated(["student_id", "canonical_target_index"]).any():
        raise Step12MBError("SUBSET_INTEGRITY_FAILED")
    return subset.reset_index(drop=True)


def canonical_subset_digest(subset: pd.DataFrame) -> str:
    fields = (
        "subset_order",
        "student_id",
        "canonical_target_index",
        "event_sequence_index",
        "skill_id",
        "history_length",
        "learner_target_rank",
        "selection_round",
        "target_rank_sha256",
        "round_learner_sha256",
    )
    ordered = subset.sort_values("subset_order", kind="mergesort")
    records = [
        {field: int(row[field]) if field not in {"target_rank_sha256", "round_learner_sha256"} else str(row[field])
         for field in fields}
        for _, row in ordered.iterrows()
    ]
    return sha256_bytes(canonical_json(records))


def quantile(values: list[int], q: float) -> float:
    ordered = sorted(values)
    if not ordered:
        raise Step12MBError("EMPTY_DISTRIBUTION")
    position = (len(ordered) - 1) * q
    lower, upper = math.floor(position), math.ceil(position)
    if lower == upper:
        return float(ordered[lower])
    return float(ordered[lower] + (ordered[upper] - ordered[lower]) * (position - lower))


def distribution(values: list[int]) -> dict[str, float | int]:
    return {
        "n": len(values),
        "min": min(values),
        "p10": quantile(values, 0.10),
        "p25": quantile(values, 0.25),
        "median": quantile(values, 0.50),
        "p75": quantile(values, 0.75),
        "p90": quantile(values, 0.90),
        "p95": quantile(values, 0.95),
        "max": max(values),
        "mean": statistics.mean(values),
    }


def _count_comparison(dimension: str, pool: pd.Series, subset: pd.Series) -> list[dict[str, Any]]:
    pool_counts = Counter(str(value) for value in pool)
    subset_counts = Counter(str(value) for value in subset)
    keys = sorted(set(pool_counts) | set(subset_counts), key=lambda value: (float(value), value))
    rows = []
    for key in keys:
        pool_count = pool_counts[key]
        subset_count = subset_counts[key]
        pool_share = pool_count / len(pool) if len(pool) else 0.0
        subset_share = subset_count / len(subset) if len(subset) else 0.0
        rows.append({
            "dimension": dimension,
            "value": key,
            "pool_count": pool_count,
            "pool_proportion": pool_share,
            "subset_count": subset_count,
            "subset_proportion": subset_share,
            "subset_minus_pool_proportion": subset_share - pool_share,
        })
    return rows


def structural_comparison(audit: pd.DataFrame, subset: pd.DataFrame) -> pd.DataFrame:
    eligible = audit.loc[audit["eligible"]]
    learner_pool = eligible.groupby("student_id").size()
    selected_counts = subset.groupby("student_id").size()
    rows = []
    rows.extend(_count_comparison("history_length", eligible["history_length"], subset["history_length"]))
    rows.extend(_count_comparison("target_skill_id", eligible["skill_id"], subset["skill_id"]))
    rows.extend(_count_comparison("learner_eligible_count", learner_pool, learner_pool.loc[selected_counts.index]))
    rows.extend(_count_comparison("selected_targets_per_learner", selected_counts, selected_counts))
    return pd.DataFrame(rows)


def _verify_frozen_sources() -> dict[str, str]:
    registry = json.loads(REGISTRY.read_text(encoding="utf-8"))
    dataset_binding = registry["freezeBinding"]["artifacts"]["dataset"]
    split_binding = registry["freezeBinding"]["artifacts"]["splitManifest"]
    hashes = {
        "dataset_sha256": file_sha(DATASET),
        "split_manifest_sha256": file_sha(SPLIT_MANIFEST),
        "final_run_manifest_sha256": file_sha(FINAL_RUN_MANIFEST),
        "prompt_freeze_sha256": file_sha(PROMPT_FREEZE),
        "pilot_implementation_sha256": file_sha(PILOT_IMPLEMENTATION),
        "official_request_sha256": file_sha(REQUEST),
    }
    if hashes["dataset_sha256"] != dataset_binding["sha256"]:
        raise Step12MBError("FROZEN_DATASET_SHA_MISMATCH")
    if hashes["split_manifest_sha256"] != split_binding["sha256"]:
        raise Step12MBError("FROZEN_SPLIT_MANIFEST_SHA_MISMATCH")
    if hashes["final_run_manifest_sha256"] != registry["provenance"]["finalRunManifestSha256"]:
        raise Step12MBError("FROZEN_FINAL_RUN_MANIFEST_SHA_MISMATCH")
    prompt = json.loads(PROMPT_FREEZE.read_text(encoding="utf-8"))
    if prompt.get("eligibility") != ELIGIBILITY_TEXT or prompt.get("history_selection") != HISTORY_SELECTION_TEXT:
        raise Step12MBError("ELIGIBILITY_SEMANTICS_AMBIGUOUS")
    return hashes


def _output_audit_frame(audit: pd.DataFrame) -> pd.DataFrame:
    columns = [
        "student_id", "canonical_target_index", "event_sequence_index", "skill_id",
        "source_row_id", "history_length", "learner_total_test_targets",
        "learner_eligible_targets", "eligible", "primary_reason",
    ]
    result = audit[[column for column in columns if column in audit.columns]].copy()
    return result.rename(columns={
        "student_id": "local_learner_id",
        "event_sequence_index": "target_event_sequence",
        "skill_id": "target_skill_id",
    })


def _output_subset_frame(subset: pd.DataFrame) -> pd.DataFrame:
    columns = [
        "subset_order", "student_id", "canonical_target_index", "event_sequence_index",
        "skill_id", "history_length", "learner_eligible_targets", "learner_target_rank",
        "selection_round", "target_rank_sha256", "round_learner_sha256",
    ]
    result = subset[columns].copy()
    result.insert(
        3,
        "local_target_id",
        [f"rq1:{int(row.student_id)}:{int(row.canonical_target_index)}:{int(row.skill_id)}"
         for row in subset.itertuples()],
    )
    return result.rename(columns={
        "student_id": "local_learner_id",
        "event_sequence_index": "target_event_sequence",
        "skill_id": "target_skill_id",
    })


def run(output: Path = OUTPUT) -> dict[str, Any]:
    hashes = _verify_frozen_sources()
    data = pd.read_csv(DATASET, usecols=list(STRUCTURAL_COLUMNS))
    test = data.loc[data["learner_split"].eq("test")].drop(columns=["learner_split"])
    audit = audit_eligibility(test)
    reason_counts = Counter(audit["primary_reason"])
    eligible_count = int(audit["eligible"].sum())
    ineligible_count = len(audit) - eligible_count
    if len(audit) != EXPECTED_TEST_ROWS or audit["student_id"].nunique() != EXPECTED_LEARNERS:
        raise Step12MBError("FROZEN_TEST_COUNT_RECONCILIATION_FAILED")
    if eligible_count != EXPECTED_ELIGIBLE or ineligible_count != EXPECTED_INELIGIBLE:
        raise Step12MBError("ELIGIBILITY_COUNT_RECONCILIATION_FAILED")
    if reason_counts != Counter({"ELIGIBLE": EXPECTED_ELIGIBLE, "NO_PRIOR_HISTORY": EXPECTED_INELIGIBLE}):
        raise Step12MBError("ELIGIBILITY_SEMANTIC_REVISION_NEEDED")

    learner = audit.groupby("student_id", sort=True).agg(
        total_test_targets=("interaction_order", "size"),
        eligible_targets=("eligible", "sum"),
    ).reset_index()
    learner["eligible_targets"] = learner["eligible_targets"].astype("int64")
    learner["ineligible_targets"] = learner["total_test_targets"] - learner["eligible_targets"]
    learner["eligibility_rate"] = learner["eligible_targets"] / learner["total_test_targets"]
    positive_learners = int(learner["eligible_targets"].gt(0).sum())
    zero_learners = int(learner["eligible_targets"].eq(0).sum())
    at_least_eight = int(learner["eligible_targets"].ge(8).sum())

    subset = balanced_round_robin(audit, TARGET_SIZE, SEED)
    represented = subset["student_id"].nunique()
    selected_per_learner = subset.groupby("student_id").size().astype("int64")
    eligible_distribution = distribution(learner["eligible_targets"].astype(int).tolist())
    selected_distribution = distribution(selected_per_learner.astype(int).tolist())
    selected_frequency = dict(sorted(Counter(int(v) for v in selected_per_learner).items()))
    capacity_frequency = Counter(int(v) for v in learner["eligible_targets"])
    capacity_bands = {
        **{str(value): capacity_frequency.get(value, 0) for value in range(8)},
        ">=8": sum(count for value, count in capacity_frequency.items() if value >= 8),
    }
    subset_sha = canonical_subset_digest(subset)

    output.mkdir(parents=True, exist_ok=True)
    audit_csv = output / "TEST_ELIGIBILITY_AUDIT.csv"
    learner_csv = output / "TEST_LEARNER_ELIGIBILITY_DISTRIBUTION.csv"
    reason_csv = output / "TEST_ELIGIBILITY_REASON_COUNTS.csv"
    subset_csv = output / "RQ1_LLM_TEST_SUBSET_5000_BALANCED.csv"
    comparison_csv = output / "BALANCED_SUBSET_STRUCTURAL_COMPARISON.csv"

    audit_output = _output_audit_frame(audit)
    learner_output = learner.rename(columns={"student_id": "local_learner_id"})
    reason_output = pd.DataFrame([
        {"primary_reason": reason, "count": count, "proportion": count / len(audit)}
        for reason, count in sorted(reason_counts.items())
    ])
    subset_output = _output_subset_frame(subset)
    comparison = structural_comparison(audit, subset)
    comparison_summary = {}
    for dimension in ("history_length", "target_skill_id", "learner_eligible_count"):
        rows = comparison.loc[comparison["dimension"].eq(dimension)]
        absolute = rows["subset_minus_pool_proportion"].abs()
        maximum_index = absolute.idxmax()
        comparison_summary[dimension] = {
            "total_variation_distance": float(0.5 * absolute.sum()),
            "maximum_absolute_proportion_difference": float(absolute.max()),
            "value_at_maximum_difference": str(comparison.loc[maximum_index, "value"]),
        }
    write_once(audit_csv, _to_csv_bytes(audit_output))
    write_once(learner_csv, _to_csv_bytes(learner_output))
    write_once(reason_csv, _to_csv_bytes(reason_output))
    write_once(subset_csv, _to_csv_bytes(subset_output))
    write_once(comparison_csv, _to_csv_bytes(comparison))

    artifact_hashes = {
        "eligibility_audit_csv_sha256": file_sha(audit_csv),
        "learner_distribution_csv_sha256": file_sha(learner_csv),
        "reason_counts_csv_sha256": file_sha(reason_csv),
        "subset_csv_sha256": file_sha(subset_csv),
        "structural_comparison_csv_sha256": file_sha(comparison_csv),
    }
    allocation = [
        {"selected_targets": count, "represented_learners": learners}
        for count, learners in selected_frequency.items()
    ]

    algorithm_text = f"""# Balanced Subset Algorithm

Status: `FROZEN_OFFLINE_ALGORITHM`

Seed: `{SEED}`

Eligibility version: `{ELIGIBILITY_VERSION}`

An interaction is eligible only when at least one row from the same learner has
`event_sequence_index` strictly smaller than the target event. Co-tagged rows
from the same event are not prior history for one another.

For each eligible target, compute:

```text
SHA256("RQ1LLM5000|20260904|<local_learner_id>|<canonical_target_index>")
```

where `canonical_target_index` is the frozen learner-local `interaction_order`.
Rank targets ascending by this hash within each learner. For round `r`, take
rank `r` from every learner with capacity and order learners by:

```text
SHA256("RQ1LLM5000-ROUND|20260904|<r>|<local_learner_id>")
```

Append in that order and stop immediately at 5,000 rows. Local learner IDs are
freeze-only identifiers and are prohibited from any external payload.

Selection inputs are limited to local learner identity, canonical target index,
and the frozen eligibility flag/reason. Outcomes, BKT/PFA/prior predictions,
validation metrics, question content, difficulty and LLM outputs are excluded.
"""
    write_text_once(output / "BALANCED_SUBSET_ALGORITHM.md", algorithm_text)

    audit_text = f"""# TEST Eligibility Audit

Status: `PASS`

- Eligibility semantic revision needed: NO.
- Frozen eligibility: `{ELIGIBILITY_TEXT}`.
- Frozen history selection: `{HISTORY_SELECTION_TEXT}`.
- Total TEST interactions: {len(audit):,}.
- Eligible: {eligible_count:,}.
- Ineligible: {ineligible_count:,}.
- Primary ineligible reason: `NO_PRIOR_HISTORY` = {reason_counts['NO_PRIOR_HISTORY']:,}.
- Count reconciliation: PASS.
- Learners: {len(learner):,}.
- Learners with at least one eligible target: {positive_learners:,}.
- Learners with zero eligible targets: {zero_learners:,}.
- Learners with at least eight eligible targets: {at_least_eight:,}.

Every excluded row belongs to the learner's minimum event and therefore has no
strictly prior observed event. Representing those rows with an empty history
would revise the previously frozen eligibility semantics, so they remain
ineligible. No target outcome, model prediction, question content or validation
metric was read for classification or selection.

Learner eligible-count distribution:

```json
{json.dumps(eligible_distribution, indent=2)}
```

Learner capacity bands required by the protocol:

```json
{json.dumps(capacity_bands, indent=2)}
```

HUMAN VERIFY REQUIRED: YES
"""
    write_text_once(output / "TEST_ELIGIBILITY_AUDIT.md", audit_text)

    quality_text = f"""# Balanced Subset Quality Report

Status: `FROZEN`

- Eligible pool: {eligible_count:,} interactions.
- Selected subset: {len(subset):,} interactions.
- Represented positive-eligible learners: {represented:,}/{positive_learners:,}.
- Zero-eligible learners omitted: {zero_learners:,}.
- Sampling seed: {SEED}.
- Canonical ordered subset SHA-256: `{subset_sha}`.

Selected-target distribution among represented learners:

```json
{json.dumps(selected_distribution, indent=2)}
```

Selected-count frequency:

```json
{json.dumps(allocation, indent=2)}
```

All positive-eligible learners receive one selected target before any learner
receives a second. The same capacity rule is applied in every later round. The
structural comparison CSV reports exact history-length, target-skill,
learner-capacity and selected-count distributions without outcomes.

Structural distribution comparison:

```json
{json.dumps(comparison_summary, indent=2)}
```

The target-skill total variation distance is reported as a property of the
predeclared balanced design. No distortion threshold was frozen, so no post-hoc
high/low label or sampling adjustment is applied.

`ESTIMAND_SCOPE_WARNING = YES`: the supplementary estimand applies to held-out
TEST learners/interactions satisfying the frozen Direct-LLM eligibility rule;
21 zero-eligible learners cannot contribute without changing that rule.

HUMAN VERIFY REQUIRED: YES
"""
    write_text_once(output / "BALANCED_SUBSET_QUALITY_REPORT.md", quality_text)

    freeze = {
        "version": "rq1-llm-test-balanced-subset-1.0.0",
        "status": "FROZEN_OFFLINE_NO_INFERENCE",
        "source_test": {
            **hashes,
            "test_interactions": EXPECTED_TEST_ROWS,
            "test_learners": EXPECTED_LEARNERS,
        },
        "eligibility": {
            "version": ELIGIBILITY_VERSION,
            "definition": ELIGIBILITY_TEXT,
            "history_selection": HISTORY_SELECTION_TEXT,
            "audit_sha256": artifact_hashes["eligibility_audit_csv_sha256"],
            "eligible_interactions": eligible_count,
            "ineligible_interactions": ineligible_count,
            "primary_reason_counts": dict(sorted(reason_counts.items())),
            "semantic_revision_needed": False,
            "audit_pass": True,
        },
        "sampling": {
            "seed": SEED,
            "algorithm": "deterministic balanced round-robin hash water-filling",
            "target_rank_expression": 'SHA256("RQ1LLM5000|20260904|<local_learner_id>|<canonical_target_index>")',
            "round_rank_expression": 'SHA256("RQ1LLM5000-ROUND|20260904|<round_number>|<local_learner_id>")',
            "canonical_target_index": "frozen learner-local interaction_order",
            "selected_interactions": len(subset),
            "positive_eligible_learners_represented": represented,
            "zero_eligible_learners": zero_learners,
            "selected_count_distribution": selected_distribution,
            "selected_count_frequency": allocation,
            "canonical_ordered_subset_sha256": subset_sha,
            "subset_csv_sha256": artifact_hashes["subset_csv_sha256"],
        },
        "blindness": {
            "target_outcome_used": False,
            "bkt_pfa_prediction_used": False,
            "llm_result_used": False,
            "validation_predictive_metric_used": False,
        },
        "execution": {
            "new_learner_inference_calls": 0,
            "external_test_exposure": {"learners": 0, "interactions": 0},
            "original_rq1_unchanged": True,
            "human_verify_required": True,
        },
        "artifact_sha256": artifact_hashes,
    }
    freeze_json_path = output / "RQ1_LLM_TEST_SUBSET_5000_BALANCED_FREEZE.json"
    write_once(freeze_json_path, canonical_json(freeze))
    freeze_text = f"""# RQ1 LLM TEST Balanced 5,000 Subset Freeze

Status: `FROZEN_OFFLINE_NO_INFERENCE`

- Source dataset SHA-256: `{hashes['dataset_sha256']}`.
- Split manifest SHA-256: `{hashes['split_manifest_sha256']}`.
- Eligibility version: `{ELIGIBILITY_VERSION}`.
- Eligibility audit CSV SHA-256: `{artifact_hashes['eligibility_audit_csv_sha256']}`.
- Sampling seed: {SEED}.
- Algorithm: deterministic balanced round-robin hash water-filling.
- Selected interactions: {len(subset):,}.
- Positive-eligible learners represented: {represented:,}.
- Zero-eligible learners: {zero_learners:,}.
- Canonical ordered subset SHA-256: `{subset_sha}`.
- Subset CSV SHA-256: `{artifact_hashes['subset_csv_sha256']}`.
- Target outcome used: NO.
- BKT/PFA prediction used: NO.
- LLM result used: NO.
- Validation predictive metric used: NO.
- New learner inference calls: 0.
- External TEST exposure: 0 learners / 0 interactions.

This subset is immutable. It may not be resampled, repaired, replaced or
expanded after freeze. Local learner IDs remain local and must never be placed
in an external LLM payload.

HUMAN VERIFY REQUIRED: YES
"""
    write_text_once(output / "RQ1_LLM_TEST_SUBSET_5000_BALANCED_FREEZE.md", freeze_text)

    report_text = f"""# Step 12M-B Eligibility Audit and Balanced Subset Report

Status = `COMPLETE_OFFLINE_BALANCED_SUBSET_FROZEN`

New learner inference calls = 0

External TEST exposure = 0 learners / 0 interactions

Total TEST interactions = {len(audit):,}

Eligible interactions = {eligible_count:,}

Ineligible interactions = {ineligible_count:,}

Eligibility reasons = `ELIGIBLE: {reason_counts['ELIGIBLE']:,}; NO_PRIOR_HISTORY: {reason_counts['NO_PRIOR_HISTORY']:,}`

Learners total = {len(learner):,}

Learners with >=1 eligible = {positive_learners:,}

Learners with 0 eligible = {zero_learners:,}

Learners with >=8 eligible = {at_least_eight:,}

Eligibility semantic revision needed = NO

Eligibility audit = PASS

Balanced subset created = YES

Subset size = {len(subset):,}

Sampling seed = {SEED}

Subset SHA = `{subset_sha}`

Positive-eligible learners represented = {represented:,}

Zero-eligible learners omitted because no eligible target = {zero_learners:,}

Selected targets per learner:

```text
min = {selected_distribution['min']}
median = {selected_distribution['median']}
mean = {selected_distribution['mean']:.6f}
max = {selected_distribution['max']}
```

Target outcome used for selection = NO

BKT/PFA prediction used for selection = NO

Validation LLM metrics used for selection = NO

Estimand scope warning = YES

Original RQ1 unchanged = YES

The supplementary estimand is restricted to held-out TEST learners and
interactions satisfying the frozen Direct-LLM eligibility rule. All 604
positive-eligible learners are represented; 21 zero-eligible learners are
retained in cohort accounting but cannot supply a target without changing the
frozen semantics.

No Claude, Gemini, GPT, DeepSeek or other external inference was performed.

HUMAN VERIFY REQUIRED = YES
"""
    write_text_once(output / "STEP_12M_B_ELIGIBILITY_AUDIT_AND_BALANCED_SUBSET_REPORT.md", report_text)

    return {
        "status": "COMPLETE_OFFLINE_BALANCED_SUBSET_FROZEN",
        "eligible": eligible_count,
        "ineligible": ineligible_count,
        "positive_learners": positive_learners,
        "zero_learners": zero_learners,
        "represented_learners": represented,
        "subset_size": len(subset),
        "subset_sha256": subset_sha,
        "selected_distribution": selected_distribution,
        "artifact_hashes": artifact_hashes,
        "new_learner_inference_calls": 0,
        "external_test_exposure": {"learners": 0, "interactions": 0},
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=OUTPUT)
    arguments = parser.parse_args()
    print(json.dumps(run(arguments.output), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
