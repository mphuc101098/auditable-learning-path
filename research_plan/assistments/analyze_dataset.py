"""Reproducible audit of ASSISTments 2009-2010 Skill Builder for RQ1."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd


SEED = 20260818
EXPECTED_COLUMNS = {
    "user_id",
    "order_id",
    "problem_id",
    "skill_id",
    "skill_name",
    "correct",
    "attempt_count",
    "opportunity",
    "ms_first_response",
    "hint_count",
    "hint_total",
    "first_action",
    "bottom_hint",
    "assignment_id",
    "sequence_id",
    "position",
    "school_id",
    "teacher_id",
}

FIELD_INTERPRETATIONS = {
    "order_id": "Dataset-provided event ordering identifier; best available ordering key, not a timestamp.",
    "assignment_id": "Assignment or problem-set identifier.",
    "user_id": "Stable anonymized learner identifier within this dataset.",
    "assistment_id": "ASSISTment content identifier.",
    "problem_id": "Problem/item identifier.",
    "original": "Flag indicating an original rather than scaffolded problem.",
    "correct": "Binary correctness outcome for the logged interaction.",
    "attempt_count": "Attempts made within the logged problem interaction, not separate event rows.",
    "ms_first_response": "Milliseconds to the first response; contains outliers and should not order events.",
    "tutor_mode": "Tutor delivery mode.",
    "answer_type": "Problem answer format/domain label.",
    "sequence_id": "Local curriculum/problem sequence identifier.",
    "student_class_id": "Anonymized class identifier.",
    "position": "Position local to a sequence or assignment, not global learner chronology.",
    "type": "ASSISTment content/section type.",
    "base_sequence_id": "Base sequence identifier.",
    "skill_id": "Numeric knowledge-component/skill identifier; preferred stable KT key after validation.",
    "skill_name": "Human-readable skill label; may require canonicalization within skill_id.",
    "teacher_id": "Anonymized teacher identifier.",
    "school_id": "Anonymized school identifier.",
    "hint_count": "Number of hints requested in the interaction.",
    "hint_total": "Number of hints available.",
    "overlap_time": "Timing-related derived field; not used in primary KT models.",
    "template_id": "Problem template identifier.",
    "answer_id": "Selected answer identifier where available.",
    "answer_text": "Free-text answer where available; excluded from KT output.",
    "first_action": "Indicator for whether the first action was an answer rather than a hint.",
    "bottom_hint": "Indicator for reaching the bottom-out hint where recorded.",
    "opportunity": "Dataset-provided prior/current skill opportunity count; diagnostic only, not chronology.",
    "opportunity_original": "Opportunity count for original problem context where available.",
}


def scalar(value: Any) -> Any:
    if pd.isna(value):
        return None
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating,)):
        return float(value)
    if isinstance(value, (np.bool_,)):
        return bool(value)
    return value


def qstats(series: pd.Series) -> dict[str, float]:
    return {
        "min": float(series.min()),
        "max": float(series.max()),
        "mean": float(series.mean()),
        "median": float(series.median()),
        "q1": float(series.quantile(0.25)),
        "q3": float(series.quantile(0.75)),
        "p90": float(series.quantile(0.90)),
        "p95": float(series.quantile(0.95)),
    }


def pct(value: float) -> str:
    return f"{value:.2%}"


def md_table(frame: pd.DataFrame, max_rows: int | None = None) -> str:
    view = frame.head(max_rows) if max_rows else frame
    if view.empty:
        return "_No rows._"
    headers = [str(column) for column in view.columns]
    lines = ["| " + " | ".join(headers) + " |", "| " + " | ".join(["---"] * len(headers)) + " |"]
    for row in view.itertuples(index=False, name=None):
        values = []
        for value in row:
            text = "" if pd.isna(value) else str(value)
            values.append(text.replace("|", "\\|").replace("\n", " "))
        lines.append("| " + " | ".join(values) + " |")
    return "\n".join(lines)


def save_json(path: Path, payload: dict[str, Any]) -> None:
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def build_schema_profile(raw: pd.DataFrame) -> pd.DataFrame:
    rows = []
    total = len(raw)
    for column in raw.columns:
        non_null = int(raw[column].notna().sum())
        examples = [str(scalar(value)) for value in raw[column].dropna().drop_duplicates().head(5)]
        rows.append(
            {
                "column": column,
                "inferred_type": str(raw[column].dtype),
                "non_null": non_null,
                "null_count": total - non_null,
                "null_percentage": (total - non_null) / total,
                "unique_values": int(raw[column].nunique(dropna=True)),
                "examples": " | ".join(examples),
                "interpretation": FIELD_INTERPRETATIONS.get(column, "Dataset field; not used in the primary KT contract."),
            }
        )
    return pd.DataFrame(rows)


def assign_learner_splits(user_ids: pd.Series) -> dict[int, str]:
    users = np.array(sorted(int(value) for value in user_ids.dropna().unique()))
    rng = np.random.default_rng(SEED)
    rng.shuffle(users)
    train_end = int(len(users) * 0.70)
    validation_end = train_end + int(len(users) * 0.15)
    return {
        int(user): ("train" if index < train_end else "validation" if index < validation_end else "test")
        for index, user in enumerate(users)
    }


def generate_figures(
    figures_dir: Path,
    learner_counts: pd.Series,
    learner_skill_lengths: pd.Series,
    skill_stats: pd.DataFrame,
    opportunity_stats: pd.DataFrame,
) -> None:
    def escape(value: Any) -> str:
        return str(value).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

    def svg_frame(title: str, body: str, width: int = 900, height: int = 520) -> str:
        return (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">'
            '<rect width="100%" height="100%" fill="#fffdf9"/>'
            f'<text x="40" y="42" font-family="Arial" font-size="22" font-weight="700" fill="#2d241f">{escape(title)}</text>'
            '<line x1="70" y1="460" x2="860" y2="460" stroke="#7b6a5e"/>'
            '<line x1="70" y1="75" x2="70" y2="460" stroke="#7b6a5e"/>'
            f'{body}</svg>'
        )

    def histogram_svg(series: pd.Series, title: str, path: Path, bins: int, cap: float | None = None) -> None:
        values = series.astype(float)
        if cap is not None:
            values = values.clip(upper=cap)
        counts, edges = np.histogram(values, bins=bins)
        max_count = max(int(counts.max()), 1)
        plot_width, plot_height = 780, 360
        bar_width = plot_width / len(counts)
        parts = []
        for index, count in enumerate(counts):
            height = float(count) / max_count * plot_height
            x = 72 + index * bar_width
            y = 459 - height
            parts.append(f'<rect x="{x:.2f}" y="{y:.2f}" width="{max(bar_width - 1, 1):.2f}" height="{height:.2f}" fill="#8f5125"/>')
        parts.append(f'<text x="70" y="492" font-family="Arial" font-size="12">{edges[0]:.0f}</text>')
        parts.append(f'<text x="820" y="492" font-family="Arial" font-size="12">{edges[-1]:.0f}</text>')
        parts.append(f'<text x="12" y="82" font-family="Arial" font-size="12">{max_count:,}</text>')
        path.write_text(svg_frame(title, "".join(parts)), encoding="utf-8")

    histogram_svg(learner_counts, "Interactions per learner", figures_dir / "interactions_per_learner.svg", 50)
    histogram_svg(
        learner_skill_lengths,
        "Learner-skill sequence lengths (capped at P99)",
        figures_dir / "learner_skill_sequence_lengths.svg",
        40,
        float(learner_skill_lengths.quantile(0.99)),
    )

    top = skill_stats.nlargest(20, "interactions").sort_values("interactions")
    max_value = max(float(top["interactions"].max()), 1)
    parts = []
    for index, row in enumerate(top.itertuples(index=False)):
        y = 92 + index * 18
        width = float(row.interactions) / max_value * 500
        label = escape(str(row.skill_name)[:34])
        parts.append(f'<text x="75" y="{y + 10}" font-family="Arial" font-size="10">{label}</text>')
        parts.append(f'<rect x="310" y="{y}" width="{width:.2f}" height="12" fill="#3f6c8f"/>')
        parts.append(f'<text x="{315 + width:.2f}" y="{y + 10}" font-family="Arial" font-size="10">{int(row.interactions):,}</text>')
    (figures_dir / "top_skills_by_interactions.svg").write_text(
        svg_frame("Top 20 skills by interaction count", "".join(parts)), encoding="utf-8"
    )

    curve = opportunity_stats[opportunity_stats["opportunity"].between(1, 20)].copy()
    points = []
    markers = []
    for row in curve.itertuples(index=False):
        x = 70 + (float(row.opportunity) - 1) / 19 * 790
        y = 460 - float(row.accuracy) * 385
        points.append(f"{x:.2f},{y:.2f}")
        markers.append(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="4" fill="#9b3f35"/>')
        markers.append(f'<text x="{x - 4:.2f}" y="485" font-family="Arial" font-size="9">{int(row.opportunity)}</text>')
    body = f'<polyline points="{" ".join(points)}" fill="none" stroke="#9b3f35" stroke-width="2"/>' + "".join(markers)
    (figures_dir / "accuracy_by_opportunity.svg").write_text(
        svg_frame("Accuracy by reported opportunity (1-20)", body), encoding="utf-8"
    )

    min_log = float(np.log10(skill_stats["interactions"].clip(lower=1).min()))
    max_log = float(np.log10(skill_stats["interactions"].clip(lower=1).max()))
    span = max(max_log - min_log, 1e-9)
    dots = []
    for row in skill_stats.itertuples(index=False):
        x = 70 + (np.log10(max(float(row.interactions), 1)) - min_log) / span * 790
        y = 460 - float(row.accuracy) * 385
        dots.append(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="3" fill="#735aa3" fill-opacity="0.65"/>')
    (figures_dir / "skill_accuracy_vs_sample_size.svg").write_text(
        svg_frame("Skill accuracy vs sample size (log x)", "".join(dots)), encoding="utf-8"
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--reports-dir", type=Path, default=Path("docs/reports/assistments"))
    parser.add_argument("--derived-dir", type=Path, default=Path("research_plan/assistments/derived"))
    args = parser.parse_args()

    reports_dir = args.reports_dir.resolve()
    derived_dir = args.derived_dir.resolve()
    tables_dir = reports_dir / "tables"
    figures_dir = reports_dir / "figures"
    for directory in (reports_dir, derived_dir, tables_dir, figures_dir):
        directory.mkdir(parents=True, exist_ok=True)

    raw = pd.read_csv(args.input, encoding="latin1", low_memory=False)
    raw.insert(0, "source_row_id", np.arange(1, len(raw) + 1, dtype=np.int64))
    assert EXPECTED_COLUMNS.issubset(set(raw.columns)), "Required KT audit columns are missing"

    source_columns = [column for column in raw.columns if column != "source_row_id"]
    raw_rows = len(raw)
    schema_profile = build_schema_profile(raw[source_columns])
    schema_profile.to_csv(tables_dir / "schema_profile.csv", index=False, encoding="utf-8")
    missing_values = schema_profile[["column", "non_null", "null_count", "null_percentage"]]
    missing_values.to_csv(tables_dir / "missing_values.csv", index=False, encoding="utf-8")

    correct_values = set(raw["correct"].dropna().unique().tolist())
    assert correct_values.issubset({0, 1}), f"correct contains non-binary values: {correct_values}"

    learner_counts_raw = raw.groupby("user_id", dropna=True).size().rename("interactions")
    learner_stats = learner_counts_raw.reset_index()
    learner_stats["correctness_rate"] = raw.groupby("user_id")["correct"].mean().values
    learner_stats.to_csv(tables_dir / "learner_statistics.csv", index=False)

    learner_thresholds = {f"ge_{threshold}": int((learner_counts_raw >= threshold).sum()) for threshold in [5, 10, 20, 30, 50, 100]}
    learner_distribution = qstats(learner_counts_raw)

    mapping = raw.dropna(subset=["skill_id", "skill_name"])[["skill_id", "skill_name"]].drop_duplicates()
    id_name_counts = mapping.groupby("skill_id")["skill_name"].nunique()
    name_id_counts = mapping.groupby("skill_name")["skill_id"].nunique()
    inconsistent_ids = set(id_name_counts[id_name_counts > 1].index)
    inconsistent_names = set(name_id_counts[name_id_counts > 1].index)
    mapping_inconsistencies = mapping[
        mapping["skill_id"].isin(inconsistent_ids) | mapping["skill_name"].isin(inconsistent_names)
    ].sort_values(["skill_id", "skill_name"])
    mapping_inconsistencies.to_csv(tables_dir / "skill_mapping_inconsistencies.csv", index=False)

    exact_duplicate_mask = raw.duplicated(subset=source_columns, keep="first")
    key_event = ["user_id", "problem_id", "skill_id", "order_id"]
    key_problem = ["user_id", "problem_id", "skill_id"]
    key_opportunity = ["user_id", "skill_id", "opportunity"]
    duplicate_audit = pd.DataFrame(
        [
            {"definition": "exact_duplicate_rows_after_first", "rows": int(exact_duplicate_mask.sum())},
            {"definition": "+".join(key_event), "rows_in_duplicate_groups": int(raw.duplicated(key_event, keep=False).sum())},
            {"definition": "+".join(key_event) + "_duplicates_after_first", "rows": int(raw.duplicated(key_event, keep="first").sum())},
            {"definition": "+".join(key_problem), "rows_in_duplicate_groups": int(raw.duplicated(key_problem, keep=False).sum())},
            {"definition": "+".join(key_opportunity), "rows_in_duplicate_groups": int(raw.duplicated(key_opportunity, keep=False).sum())},
        ]
    )
    duplicate_audit.to_csv(tables_dir / "duplicate_audit.csv", index=False)

    ordered_raw = raw.sort_values(["user_id", "order_id", "sequence_id", "position", "source_row_id"], kind="stable")
    opportunity_diffs = ordered_raw.groupby(["user_id", "skill_id"], dropna=True)["opportunity"].diff()
    decreasing_opportunities = int((opportunity_diffs < 0).sum())
    same_user_order_duplicates = int(raw.duplicated(["user_id", "order_id"], keep=False).sum())
    globally_duplicate_order_rows = int(raw.duplicated(["order_id"], keep=False).sum())
    position_reuse = int(raw.duplicated(["user_id", "position"], keep=False).sum())

    filters = []
    working = raw.copy()

    def apply_filter(step: str, mask_to_remove: pd.Series, reason: str) -> None:
        nonlocal working
        before = len(working)
        removed = int(mask_to_remove.sum())
        working = working.loc[~mask_to_remove].copy()
        filters.append(
            {
                "step": step,
                "rows_before": before,
                "rows_removed": removed,
                "rows_after": len(working),
                "percentage_removed": removed / before if before else 0,
                "reason": reason,
            }
        )

    apply_filter("Remove missing learner identifiers", working["user_id"].isna(), "A stable learner key is required.")
    apply_filter(
        "Remove unusable skill labels",
        working["skill_id"].isna(),
        "Skill-specific BKT/PFA cannot use rows without skill_id; skill_name alone is not treated as canonical.",
    )
    apply_filter(
        "Remove invalid correctness values",
        ~working["correct"].isin([0, 1]),
        "The primary outcome must be binary.",
    )
    duplicate_mask_working = working.duplicated(subset=source_columns, keep="first")
    apply_filter(
        "Remove exact duplicate rows after first occurrence",
        duplicate_mask_working,
        "Exact repeated records add no new evidence; repeated attempts with distinct rows are retained.",
    )
    repeated_event_groups = working.groupby(key_event, dropna=False).agg(
        correctness_values=("correct", "nunique"),
        attempt_count_values=("attempt_count", "nunique"),
        response_time_values=("ms_first_response", "nunique"),
        hint_count_values=("hint_count", "nunique"),
        rows=("source_row_id", "size"),
    )
    repeated_event_groups = repeated_event_groups[repeated_event_groups["rows"] > 1]
    assert (repeated_event_groups["correctness_values"] == 1).all()
    assert (repeated_event_groups["attempt_count_values"] == 1).all()
    assert (repeated_event_groups["response_time_values"] == 1).all()
    assert (repeated_event_groups["hint_count_values"] == 1).all()
    duplicated_event_skill_mask = working.duplicated(key_event, keep="first")
    apply_filter(
        "Collapse repeated rows for the same learner-event-problem-skill",
        duplicated_event_skill_mask,
        "Rows share the same response, attempt count, response time and hint count; only the first skill-event observation is retained to prevent duplicated KT evidence.",
    )

    working["skill_id"] = working["skill_id"].astype(int)
    canonical_names = (
        working.dropna(subset=["skill_name"])
        .groupby("skill_id")["skill_name"]
        .agg(lambda values: values.value_counts().index[0])
    )
    working["skill_name"] = working["skill_id"].map(canonical_names)
    working = working.sort_values(["user_id", "order_id", "sequence_id", "position", "source_row_id"], kind="stable")
    working["interaction_order"] = working.groupby("user_id").cumcount() + 1
    working["event_sequence_index"] = working.groupby("user_id")["order_id"].rank(method="dense").astype(int)
    working["prior_opportunities"] = working.groupby(["user_id", "skill_id"]).cumcount()
    cumulative_correct = working.groupby(["user_id", "skill_id"])["correct"].cumsum()
    working["prior_successes"] = cumulative_correct - working["correct"]
    working["prior_failures"] = working["prior_opportunities"] - working["prior_successes"]

    assert (working["prior_successes"] >= 0).all()
    assert (working["prior_failures"] >= 0).all()
    assert (working["prior_successes"] + working["prior_failures"] == working["prior_opportunities"]).all()
    first_pair_rows = working.groupby(["user_id", "skill_id"], sort=False).head(1)
    assert (first_pair_rows[["prior_successes", "prior_failures", "prior_opportunities"]] == 0).all().all()
    assert working["source_row_id"].is_unique
    assert working.groupby("user_id")["interaction_order"].apply(lambda values: values.is_monotonic_increasing).all()

    splits = assign_learner_splits(working["user_id"])
    working["learner_split"] = working["user_id"].astype(int).map(splits)
    assert working["learner_split"].notna().all()

    learner_skill_lengths = working.groupby(["user_id", "skill_id"]).size().rename("sequence_length")
    learner_skill_stats = learner_skill_lengths.reset_index()
    learner_skill_stats.to_csv(tables_dir / "learner_skill_statistics.csv", index=False)
    pair_thresholds = {f"ge_{threshold}": int((learner_skill_lengths >= threshold).sum()) for threshold in [2, 3, 5, 10]}
    pair_distribution = qstats(learner_skill_lengths)

    skill_group = working.groupby("skill_id", dropna=False)
    skill_stats = skill_group.agg(
        skill_name=("skill_name", "first"),
        learners=("user_id", "nunique"),
        interactions=("correct", "size"),
        correct=("correct", "sum"),
        accuracy=("correct", "mean"),
        mean_opportunity=("opportunity", "mean"),
        max_opportunity=("opportunity", "max"),
    ).reset_index()
    skill_stats["incorrect"] = skill_stats["interactions"] - skill_stats["correct"]
    pair_by_skill = learner_skill_stats.groupby("skill_id")["sequence_length"]
    skill_stats = skill_stats.merge(
        pair_by_skill.agg(
            median_interactions_per_learner="median",
            mean_interactions_per_learner="mean",
        ).reset_index(),
        on="skill_id",
        how="left",
    )
    for threshold in [2, 3, 5, 10]:
        counts = pair_by_skill.apply(lambda values, threshold=threshold: int((values >= threshold).sum())).rename(
            f"learners_ge_{threshold}_opportunities"
        )
        skill_stats = skill_stats.merge(counts.reset_index(), on="skill_id", how="left")
    skill_stats["usable_for_kt"] = (
        (skill_stats["interactions"] >= 100)
        & (skill_stats["learners"] >= 50)
        & (skill_stats["correct"] >= 10)
        & (skill_stats["incorrect"] >= 10)
        & (skill_stats["learners_ge_2_opportunities"] >= 20)
    )
    skill_stats = skill_stats.sort_values("interactions", ascending=False)
    skill_stats.to_csv(tables_dir / "skill_statistics.csv", index=False)

    opportunity_stats = (
        working.groupby("opportunity")
        .agg(interactions=("correct", "size"), accuracy=("correct", "mean"), learners=("user_id", "nunique"), skills=("skill_id", "nunique"))
        .reset_index()
        .sort_values("opportunity")
    )
    opportunity_stats.to_csv(tables_dir / "opportunity_statistics.csv", index=False)

    top_skill_ids = skill_stats.head(8)["skill_id"].tolist()
    top_skill_curves = (
        working[working["skill_id"].isin(top_skill_ids) & working["opportunity"].between(1, 20)]
        .groupby(["skill_id", "skill_name", "opportunity"])
        .agg(interactions=("correct", "size"), accuracy=("correct", "mean"))
        .reset_index()
    )
    top_skill_curves.to_csv(tables_dir / "top_skill_learning_curves.csv", index=False)

    supplementary_rows = []
    for field in ["attempt_count", "hint_count", "hint_total", "first_action", "bottom_hint", "ms_first_response"]:
        series = working[field]
        numeric = pd.to_numeric(series, errors="coerce")
        supplementary_rows.append(
            {
                "field": field,
                "non_null": int(series.notna().sum()),
                "missing": int(series.isna().sum()),
                "missing_percentage": float(series.isna().mean()),
                "min": scalar(numeric.min()),
                "median": scalar(numeric.median()),
                "p95": scalar(numeric.quantile(0.95)),
                "p99": scalar(numeric.quantile(0.99)),
                "max": scalar(numeric.max()),
                "correct_mean": scalar(numeric[working["correct"] == 1].mean()),
                "incorrect_mean": scalar(numeric[working["correct"] == 0].mean()),
                "correct_median": scalar(numeric[working["correct"] == 1].median()),
                "incorrect_median": scalar(numeric[working["correct"] == 0].median()),
            }
        )
    supplementary_stats = pd.DataFrame(supplementary_rows)
    supplementary_stats.to_csv(tables_dir / "supplementary_field_statistics.csv", index=False)

    correctness_by_attempt = (
        working.assign(attempt_bucket=working["attempt_count"].clip(upper=10).astype(str).where(working["attempt_count"] < 10, "10+"))
        .groupby("attempt_bucket")
        .agg(interactions=("correct", "size"), accuracy=("correct", "mean"))
        .reset_index()
    )
    correctness_by_attempt.to_csv(tables_dir / "correctness_by_attempt_count.csv", index=False)
    correctness_by_hint = (
        working.assign(hint_bucket=pd.cut(working["hint_count"], bins=[-1, 0, 1, 3, np.inf], labels=["0", "1", "2-3", "4+"]))
        .groupby("hint_bucket", observed=True)
        .agg(interactions=("correct", "size"), accuracy=("correct", "mean"))
        .reset_index()
    )
    correctness_by_hint.to_csv(tables_dir / "correctness_by_hint_bucket.csv", index=False)

    candidate_columns = [
        "user_id",
        "interaction_order",
        "event_sequence_index",
        "order_id",
        "problem_id",
        "skill_id",
        "skill_name",
        "correct",
        "opportunity",
        "attempt_count",
        "hint_count",
        "ms_first_response",
        "prior_successes",
        "prior_failures",
        "prior_opportunities",
        "learner_split",
        "source_row_id",
    ]
    candidate = working[candidate_columns].rename(
        columns={
            "user_id": "student_id",
            "order_id": "event_order_id",
            "ms_first_response": "response_time_ms",
        }
    )
    candidate_path = derived_dir / "candidate_kt_dataset.csv"
    candidate.to_csv(candidate_path, index=False)

    preprocessing_table = pd.DataFrame(filters)
    preprocessing_table.to_csv(tables_dir / "preprocessing_steps.csv", index=False)

    skill_coverage_summary = {
        f"skills_ge_{threshold}_interactions": int((skill_stats["interactions"] >= threshold).sum())
        for threshold in [100, 500, 1000, 5000]
    }
    skill_coverage_summary.update(
        {
            f"skills_ge_{threshold}_learners": int((skill_stats["learners"] >= threshold).sum())
            for threshold in [50, 100, 500]
        }
    )

    order_groups = raw.groupby(["user_id", "order_id"], dropna=False)
    order_group_sizes = order_groups.size()
    duplicated_order_groups = order_group_sizes[order_group_sizes > 1]
    duplicated_order_details = order_groups.agg(
        skills=("skill_id", "nunique"),
        problems=("problem_id", "nunique"),
        correctness_values=("correct", "nunique"),
        attempt_count_values=("attempt_count", "nunique"),
    ).loc[duplicated_order_groups.index]
    multi_skill_order_groups = int((duplicated_order_details["skills"] > 1).sum())
    consistent_correct_order_groups = int((duplicated_order_details["correctness_values"] == 1).sum())

    profile = {
        "source": {
            "path": str(args.input.resolve()),
            "encoding": "latin1",
            "sha256": file_sha256(args.input),
            "rows": raw_rows,
            "columns": len(source_columns),
        },
        "raw": {
            "learners": int(raw["user_id"].nunique(dropna=True)),
            "items": int(raw["problem_id"].nunique(dropna=True)),
            "skill_ids": int(raw["skill_id"].nunique(dropna=True)),
            "skill_names": int(raw["skill_name"].nunique(dropna=True)),
            "correctness_rate": float(raw["correct"].mean()),
            "learner_interactions": learner_distribution,
            "learner_threshold_counts": learner_thresholds,
        },
        "skill_mapping": {
            "skill_ids_with_multiple_names": len(inconsistent_ids),
            "skill_names_with_multiple_ids": len(inconsistent_names),
            "usable_skill_rows": int(raw["skill_id"].notna().sum()),
            "recommendation": "Use integer skill_id as the canonical KT key and attach a modal canonical skill_name for reporting.",
        },
        "ordering": {
            "order_id_globally_unique": globally_duplicate_order_rows == 0,
            "rows_with_globally_duplicated_order_id": globally_duplicate_order_rows,
            "order_id_unique_within_learner": same_user_order_duplicates == 0,
            "rows_with_duplicated_user_order_id": same_user_order_duplicates,
            "duplicated_user_order_groups": int(len(duplicated_order_groups)),
            "duplicated_groups_with_multiple_skills": multi_skill_order_groups,
            "duplicated_groups_with_consistent_correctness": consistent_correct_order_groups,
            "opportunity_decrease_events_after_order_sort": decreasing_opportunities,
            "rows_reusing_position_within_learner": position_reuse,
            "timestamp_available": False,
            "recommended_order": "Sort by user_id, order_id, sequence_id, position, source_row_id; acknowledge order_id is the best available proxy rather than a verified timestamp.",
        },
        "duplicates": {
            row["definition"]: int(
                row["rows"] if pd.notna(row.get("rows")) else row["rows_in_duplicate_groups"]
            )
            for row in duplicate_audit.to_dict("records")
        },
        "normalized": {
            "rows": len(candidate),
            "candidate_sha256": file_sha256(candidate_path),
            "learners": int(candidate["student_id"].nunique()),
            "skills": int(candidate["skill_id"].nunique()),
            "correctness_rate": float(candidate["correct"].mean()),
            "learner_skill_pairs": int(len(learner_skill_lengths)),
            "learner_skill_length": pair_distribution,
            "learner_skill_threshold_counts": pair_thresholds,
            "usable_skills_for_kt": int(skill_stats["usable_for_kt"].sum()),
            "split_learners": {name: int(sum(value == name for value in splits.values())) for name in ["train", "validation", "test"]},
        },
        "skill_coverage": skill_coverage_summary,
        "methodological_labels": {
            "observed": "Directly read from the source dataset.",
            "calculated": "Computed by this script from source rows.",
            "recommendation": "A proposed experimental choice, not an observed fact.",
            "assumption": "A necessary interpretation stated explicitly.",
            "unknown": "Not supported by available fields.",
        },
    }
    save_json(reports_dir / "dataset_profile.json", profile)

    sequence_table = pd.DataFrame(
        [
            {"statistic": "Raw learner interactions median", "value": learner_distribution["median"]},
            {"statistic": "Raw learner interactions mean", "value": learner_distribution["mean"]},
            {"statistic": "Raw learner interactions P90", "value": learner_distribution["p90"]},
            {"statistic": "Learner-skill pairs", "value": len(learner_skill_lengths)},
            {"statistic": "Learner-skill sequence median", "value": pair_distribution["median"]},
            {"statistic": "Learner-skill sequence mean", "value": pair_distribution["mean"]},
            {"statistic": "Learner-skill sequence P90", "value": pair_distribution["p90"]},
            {"statistic": "Learner-skill sequence maximum", "value": pair_distribution["max"]},
            {"statistic": "Learner-skill pairs length >= 3", "value": pair_thresholds["ge_3"]},
            {"statistic": "Opportunity decrease events", "value": decreasing_opportunities},
        ]
    )
    sequence_table.to_csv(tables_dir / "sequence_statistics.csv", index=False)

    table_a = pd.DataFrame(
        [
            {
                "Dataset": "ASSISTments 2009-2010 Skill Builder",
                "Learners": profile["normalized"]["learners"],
                "Interactions": profile["normalized"]["rows"],
                "Items": int(working["problem_id"].nunique()),
                "Skills": profile["normalized"]["skills"],
                "Correctness rate": profile["normalized"]["correctness_rate"],
                "Sequential data": "Yes, using order_id as best available ordering proxy",
                "Real/Synthetic": "Real",
                "Role in thesis": "Primary public real-world dataset for RQ1 KT evaluation",
            }
        ]
    )
    table_a.to_csv(tables_dir / "thesis_table_a_dataset_overview.csv", index=False)
    preprocessing_table.rename(
        columns={"step": "Step", "rows_before": "Rows before", "rows_removed": "Rows removed", "rows_after": "Rows after", "reason": "Reason"}
    )[["Step", "Rows before", "Rows removed", "Rows after", "Reason"]].to_csv(
        tables_dir / "thesis_table_b_preprocessing.csv", index=False
    )
    sequence_table.rename(columns={"statistic": "Statistic", "value": "Value"}).to_csv(
        tables_dir / "thesis_table_c_sequence_statistics.csv", index=False
    )
    skill_stats.rename(
        columns={
            "skill_name": "Skill",
            "learners": "Learners",
            "interactions": "Interactions",
            "mean_opportunity": "Mean opportunities",
            "accuracy": "Accuracy",
            "usable_for_kt": "Usable for KT?",
        }
    )[["Skill", "Learners", "Interactions", "Mean opportunities", "Accuracy", "Usable for KT?"]].to_csv(
        tables_dir / "thesis_table_d_skill_coverage.csv", index=False
    )

    generate_figures(figures_dir, learner_counts_raw, learner_skill_lengths, skill_stats, opportunity_stats)

    usable_rows = profile["normalized"]["rows"]
    pair_ge3 = pair_thresholds["ge_3"]
    pair_ge3_pct = pair_ge3 / len(learner_skill_lengths)
    report = f"""# ASSISTments Dataset Audit

## 1. Verdict

**Suitable with conditions.** ASSISTments 2009-2010 Skill Builder contains real,
skill-labelled sequential learner interactions and enough repeated learner-skill
observations to support a defensible BKT/PFA evaluation for RQ1. The main
conditions are to treat `order_id` as the best available ordering proxy rather
than a verified timestamp, exclude rows without `skill_id`, canonicalize labels
by `skill_id`, prevent history-feature leakage, and avoid claiming that results
validate the Web Development prerequisite graph.

## 2. Key Dataset Statistics

- **Observed:** {raw_rows:,} raw interactions, {profile['raw']['learners']:,} learners,
  {profile['raw']['items']:,} items, {profile['raw']['skill_ids']:,} non-null skill IDs.
- **Calculated:** {usable_rows:,} normalized KT interactions ({usable_rows/raw_rows:.2%}
  of raw), {profile['normalized']['learners']:,} learners and
  {profile['normalized']['skills']:,} skills.
- **Calculated:** overall normalized correctness rate is
  {profile['normalized']['correctness_rate']:.2%}.
- **Calculated:** median learner history is {learner_distribution['median']:.0f}
  interactions; P90 is {learner_distribution['p90']:.0f}.
- **Calculated:** {pair_ge3:,} of {len(learner_skill_lengths):,} learner-skill pairs
  ({pair_ge3_pct:.2%}) contain at least three observations.
- **Calculated using declared threshold:** {profile['normalized']['usable_skills_for_kt']}
  skills are marked usable for independent KT fitting.

## 3. KT-Relevant Fields

The normalized contract uses `user_id`, `order_id`, `problem_id`, `skill_id`,
`skill_name`, and `correct`. `skill_id` is the canonical skill key. A modal
`skill_name` is attached for reporting because {len(inconsistent_ids)} skill IDs
map to multiple names and {len(inconsistent_names)} names map to multiple IDs.
`correct` is binary with values {sorted(correct_values)}. `attempt_count`, hint
fields and response time are retained as descriptive/secondary variables, not
primary BKT/PFA inputs.

## 4. Sequence Quality

- `order_id` globally duplicated rows: {globally_duplicate_order_rows:,}.
- duplicated `(user_id, order_id)` rows: {same_user_order_duplicates:,}.
- duplicated `(user_id, order_id)` groups: {len(duplicated_order_groups):,};
  {multi_skill_order_groups:,} contain multiple skill tags and all
  {consistent_correct_order_groups:,} groups have a consistent correctness value.
- opportunity decreases after ordering: {decreasing_opportunities:,}.
- no timestamp-like field is available.

**Methodological recommendation:** sort by `(user_id, order_id, sequence_id,
position, source_row_id)`. Do not use `opportunity` or `position` as global time.
Exact chronology cannot be independently verified, so this limitation must be
reported.

## 5. Missing Data and Data Quality Issues

The main RQ1 loss is missing `skill_id`; these rows cannot support skill-specific
KT. Exact duplicates are removed, and repeated rows for the same
learner-event-problem-skill are collapsed because their response, attempt, time
and hint values are identical. Repeated attempts with a distinct `order_id` are
retained. One skill name maps to two
different IDs, multi-skill interactions create tied event-order rows, and
response-time fields contain negative and extreme values. Reported opportunity
is monotonic within learner-skill sequences after ordering, but remains a local
counter rather than a timestamp. See `tables/missing_values.csv`,
`tables/duplicate_audit.csv`, and `tables/supplementary_field_statistics.csv`.

## 6. Recommended Preprocessing

{md_table(preprocessing_table[['step', 'rows_before', 'rows_removed', 'rows_after', 'reason']])}

Do not filter short learner histories or low-volume skills from the normalized
archive. Apply the declared skill-usability rule only at model-fitting time and
report sensitivity to that threshold.

## 7. Recommended Experimental Split

Use a **learner-level hybrid protocol** with fixed seed {SEED}: 70% learners for
training, 15% validation, and 15% test. Fit global/skill/PFA/BKT parameters only
on training learners. For each held-out learner, process interactions in order;
use only earlier held-out interactions to update learner state and predict the
next response. Validation selects constraints/regularization. Test remains
untouched until final evaluation.

Random row-level splitting is rejected because it leaks the same learners'
future/past interaction structure across partitions. Pure within-learner temporal
splitting is useful as a secondary warm-start analysis but is less direct for
generalization to unseen learners.

## 8. RQ1 Baselines and Models

1. B0: training-set global correctness prior.
2. B1: training-set skill-specific correctness prior with fallback to B0.
3. B2: online cumulative learner-history accuracy using only prior responses.
4. M1: regularized PFA with skill intercepts and prior successes/failures.
5. M2: constrained BKT; per-skill fitting where supported and pooled/shared
   parameters for sparse skills.

DKT/GKT and neural models are out of scope.

## 9. Recommended Metrics

Primary metrics are **log loss** and **AUC** for probabilistic next-response
prediction. Report **Brier score/RMSE** as calibration-sensitive secondary
metrics and accuracy only as an interpretable threshold metric. F1 should not be
emphasized because it discards probability quality and depends on a threshold.
Report micro/global interaction metrics plus macro averages across skills and
learners so high-volume skills do not dominate.

## 10. BKT Feasibility

Standard BKT is feasible, but unconstrained per-skill four-parameter fitting is
not defensible for every skill. Use EM or constrained maximum likelihood with
validation-selected bounds (for example, slip/guess below 0.5 and transition
non-negative), multiple initializations, and diagnostics for boundary/degenerate
solutions. Pool or partially share parameters for sparse skills; never present
arbitrary parameters as fitted estimates.

## 11. PFA Feasibility

PFA is supported by the repeated learner-skill histories. Use a regularized
logistic model with skill intercepts and prior-success/prior-failure features.
Generate those counts online before the current response. Omit learner fixed
effects in the primary model to preserve unseen-learner evaluation and avoid a
large incidental-parameter model.

## 12. Leakage Risks and Safeguards

- Never include the current label in `prior_successes` or `prior_failures`.
- Never use future responses to construct earlier features.
- Score every skill row sharing a `(student_id, event_order_id)` before updating
  a learner-global baseline, so a co-tagged copy of the current outcome cannot
  leak into another prediction from the same event.
- Split by learner before fitting model parameters or preprocessing statistics.
- Fit priors, canonical fallbacks, regularization and BKT parameters on training
  data only.
- In validation/test, update state sequentially only after scoring each response.
- Do not treat reported `opportunity` as a leakage-free feature; recomputed prior
  counts are canonical.
- Preserve `source_row_id` for auditability.

The script asserts binary outcomes, zero histories on first learner-skill rows,
prior-count identities, source-row uniqueness, and monotonic generated order.

## 13. Role of ASSISTments vs Synthetic WebDev Data

ASSISTments validates the KT component on real sequential mathematics-domain
interaction data. It does not contain a prerequisite graph and should primarily
support RQ1. Synthetic Web Development data remains appropriate for latent
mastery recovery, graph-noise sensitivity, ablations and controlled path
experiments. Real ASSISTments results do not establish Web Development path
quality or educational effectiveness.

Direct answers to the research-plan questions:

1. **Suitable for RQ1?** Yes, with the ordering, skill-label and leakage
   conditions documented above.
2. **Strongest properties:** real responses, stable learner IDs, binary outcomes,
   skill labels, high interaction volume and repeated learner-skill sequences.
3. **Main limitations:** no verified timestamp, tied multi-skill events, missing
   skill IDs, noisy auxiliary timing/attempt fields and mathematics-domain scope.
4. **What real data adds:** naturally imbalanced histories, authentic error/hint
   behavior, sparsity and distribution shift absent from a controlled simulator.
5. **What remains synthetic:** latent-state recovery, parameter recovery,
   graph-noise sensitivity and controlled path/ablation experiments.
6. **Claims synthetic data cannot support alone:** real-learner effectiveness,
   external validity or classroom learning gains.
7. **RQ2 role:** ASSISTments should remain an RQ1 dataset unless an independently
   validated prerequisite graph is sourced; this file contains no graph.
8. **WebDev claim:** successful KT prediction here supports the portability of
   the KT evaluation procedure, not the validity or effectiveness of WebDev paths.

## 14. Limits on Claims

| Defensible claim | Unsupported / overclaim |
| --- | --- |
| BKT/PFA were evaluated on real sequential ASSISTments interactions. | The method is proven effective for all students. |
| Synthetic data support controlled experiments with known latent truth. | Synthetic data alone demonstrate effectiveness with real learners. |
| ASSISTments provides evidence about KT next-response prediction. | ASSISTments proves the WebDev prerequisite graph is correct. |
| Graph and path validity require separate RQ2 evidence. | Zero prerequisite violations prove algorithm superiority. |

## 15. Supervisor Reply Facts

- Raw interactions: **{raw_rows:,}**.
- Usable normalized interactions: **{usable_rows:,}**.
- Learners raw/normalized: **{profile['raw']['learners']:,} /
  {profile['normalized']['learners']:,}**.
- Skill IDs raw/normalized: **{profile['raw']['skill_ids']:,} /
  {profile['normalized']['skills']:,}**.
- Median interactions per learner: **{learner_distribution['median']:.0f}**.
- Learner-skill pairs with at least 3 observations: **{pair_ge3:,}
  ({pair_ge3_pct:.2%})**.
- Skills meeting the declared KT-usability rule: **{profile['normalized']['usable_skills_for_kt']}**.
- Correctness rate: **{profile['normalized']['correctness_rate']:.2%}**.
- Split: fixed-seed learner-level 70/15/15 with online held-out evaluation.
- Models: global prior, skill prior, optional learner-history baseline, PFA, BKT.
- Metrics: log loss and AUC primary; Brier/RMSE and macro learner/skill summaries secondary.

## 16. Open Questions / Decisions Still Required

1. Confirm and cite the exact public release/version and license in the thesis.
2. Pre-register the final skill-usability threshold or report sensitivity across
   reasonable thresholds.
3. Choose the BKT estimation library/implementation and document convergence
   checks before final experiments.
4. Decide whether cold-start predictions for held-out learners begin immediately
   or after a small warm-up prefix; report both if feasible.
5. Keep RQ2 graph/path evaluation in the separate Web Development research lane.
"""
    (reports_dir / "research_summary.md").write_text(report, encoding="utf-8")

    preprocessing_report = f"""# ASSISTments Preprocessing and Experimental Protocol

## Source Integrity

- Input: `{args.input.resolve()}`
- Encoding: Latin-1
- Source modified: no
- Original row lineage: `source_row_id` (1-based data-row index)

## Filtering Ledger

{md_table(preprocessing_table)}

## Ordering Decision

Use `(user_id, order_id, sequence_id, position, source_row_id)`. `order_id` is
the best available event-order proxy. `position` is local and `opportunity` has
{decreasing_opportunities:,} decreases after this ordering; neither is a global
timestamp.

## Duplicate Decision

Remove exact duplicate rows after their first occurrence. Collapse repeated
`(user_id, order_id, problem_id, skill_id)` rows after verifying that correctness,
attempt count, response time and hint count agree. Retain repeated attempts when
they have a distinct event order. `attempt_count` is interpreted as
within-interaction retries; it is not expanded into fabricated events.

## Skill Decision

Use integer `skill_id` as the canonical key. Attach the modal `skill_name` per
ID for human-readable reporting. Do not merge skills solely because names match.

## Primary Evaluation Protocol

Fixed-seed learner split (70/15/15). Fit all population parameters on training
learners. Evaluate held-out learners online in event order, predicting before
updating with each observed label. No row-level random split.

## Data Leakage Risks

1. Current-response leakage into PFA counts: prevented by subtracting the current
   outcome from cumulative successes and asserting first histories are zero.
2. Future-response leakage: features are generated in stable event order.
3. Co-tagged event leakage: all rows sharing an event must be scored before any
   learner-global history update.
4. Learner overlap: prevented by learner-level partition assignment.
5. Test-informed preprocessing: model statistics must be fitted on train only.
6. BKT state leakage: held-out state is updated only after prediction.
7. Opportunity leakage: dataset opportunity is descriptive; recomputed history
   is canonical.

## Secondary Fields

{md_table(supplementary_stats)}

Use these descriptively or in later robustness checks. They are not primary
RQ1 predictors.
"""
    (reports_dir / "preprocessing_report.md").write_text(preprocessing_report, encoding="utf-8")

    experiment_plan = f"""# RQ1 Experimental Plan — ASSISTments Skill Builder

> **SUPERSEDED / NON-NORMATIVE**
>
> This generated planning document is retained for provenance only. The
> normative RQ1 method is `research_protocol/rq1_protocol.md`. Where this file
> differs in baselines, metrics, fitting, thresholds, or statistics, the
> normative protocol wins. This file cannot authorize a final experiment.

## Objective

Compare simple priors, PFA and BKT on probabilistic next-response prediction
using real sequential learner interaction data. This experiment validates the
knowledge-tracing component only; it does not validate the Web Development
prerequisite graph or learning-path effectiveness.

## Frozen Data Contract

- Source rows: {raw_rows:,}; normalized rows: {len(candidate):,}.
- Learners: {profile['normalized']['learners']:,}; skills:
  {profile['normalized']['skills']:,}.
- Ordering: `(student_id, order_id, sequence_id, position, source_row_id)` in
  preprocessing. Normalized output preserves `event_order_id`, assigns tied
  rows the same `event_sequence_index`, and provides `interaction_order` as a
  stable row index.
- Canonical skill key: integer `skill_id`; `skill_name` is descriptive only.
- Outcome: binary `correct`.
- History features: `prior_successes`, `prior_failures`, and
  `prior_opportunities`, all measured before the current response.

## Primary Split

Use seed {SEED} and learner-disjoint 70/15/15 partitions:

- train: {profile['normalized']['split_learners']['train']:,} learners;
- validation: {profile['normalized']['split_learners']['validation']:,} learners;
- test: {profile['normalized']['split_learners']['test']:,} learners.

Fit model parameters on training learners only. For validation/test learners,
score each interaction before using its label to update online state. Report a
cold-start result and, if sample size permits, a secondary warm-up-prefix result.

## Compared Methods

1. B0 global training correctness prior.
2. B1 skill-specific training prior with global fallback.
3. B2 online learner historical accuracy with smoothed training prior.
4. M1 regularized PFA with skill intercepts plus prior successes/failures.
5. M2 constrained BKT with per-skill fits for supported skills and pooled
   parameters/fallbacks for sparse skills.

## Skill Inclusion Rule

The current declared primary rule marks {profile['normalized']['usable_skills_for_kt']}
skills usable when they have at least 100 interactions, 50 learners, 10 correct,
10 incorrect and 20 learners with at least two opportunities. Keep all rows in
the normalized archive; apply this rule only to independent per-skill fitting.
Pre-register a sensitivity analysis around the threshold.

## Metrics

- Primary: log loss and AUC.
- Secondary: Brier score/RMSE and threshold accuracy.
- Aggregation: global micro, macro by skill and macro by learner.
- Do not emphasize F1 because the target is calibrated probability prediction.

## Statistical Reporting

Use learner-level bootstrap confidence intervals so repeated interactions from
the same learner are not treated as independent. Compare models on the same
held-out responses and report effect sizes/differences with intervals, not only
rank order.

## Leakage Gate

The experiment cannot proceed unless all checks pass:

1. learner partitions are disjoint;
2. prior counts exclude the current response;
3. co-tagged rows sharing an event are scored before learner-global updates;
4. preprocessing/model statistics are trained on train only;
5. held-out BKT state updates happen after prediction;
6. hyperparameters use validation only;
7. the final test set is evaluated once after decisions are frozen.

## BKT Estimation Decision

Evaluate constrained EM or constrained maximum likelihood with multiple starts.
Inspect convergence, boundary estimates and identifiability. Do not claim a
per-skill model for sparse skills; pool/share parameters or use a declared
fallback.

## PFA Estimation Decision

Use regularized logistic regression with skill intercepts and prior success and
failure counts. Omit learner fixed effects in the primary unseen-learner test.
Choose regularization on validation learners.

## Deliverables for the Experiment Stage

1. frozen split manifest and data checksum;
2. baseline/PFA/BKT implementation tests;
3. prediction file with learner, skill, order, label and probability;
4. global and macro metric tables with learner-bootstrap intervals;
5. convergence and calibration diagnostics;
6. concise RQ1 result section with appropriately limited claims.
"""
    (Path(__file__).resolve().parent / "RQ1_EXPERIMENT_PLAN.md").write_text(experiment_plan, encoding="utf-8")

    print(json.dumps({
        "status": "ok",
        "raw_rows": raw_rows,
        "normalized_rows": len(candidate),
        "learners": profile["normalized"]["learners"],
        "skills": profile["normalized"]["skills"],
        "usable_skills_for_kt": profile["normalized"]["usable_skills_for_kt"],
        "reports_dir": str(reports_dir),
        "derived_dir": str(derived_dir),
    }, indent=2))


if __name__ == "__main__":
    main()
