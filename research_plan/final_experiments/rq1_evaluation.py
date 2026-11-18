"""Frozen RQ1 held-out metrics and learner-level statistical comparisons."""

from __future__ import annotations

from collections.abc import Mapping

import numpy as np
import pandas as pd

from research_plan.final_experiments.rq1_methods import binary_metrics, holm_adjust


MODEL_COLUMNS = (
    "global_prior",
    "skill_prior",
    "pfa_probability",
    "bkt_probability",
)
PRIMARY_METRICS = ("auc", "log_loss", "brier")
PAIRED_COMPARISONS: Mapping[str, tuple[str, str]] = {
    "bkt_fitted_vs_skill_prior": ("bkt_probability", "skill_prior"),
    "bkt_fitted_vs_pfa": ("bkt_probability", "pfa_probability"),
    "pfa_vs_skill_prior": ("pfa_probability", "skill_prior"),
}


def _validate_predictions(frame: pd.DataFrame) -> None:
    required = {"student_id", "skill_id", "actual", *MODEL_COLUMNS}
    missing = sorted(required - set(frame.columns))
    if missing:
        raise ValueError(f"prediction frame is missing columns: {missing}")
    if frame.empty:
        raise ValueError("prediction frame must not be empty")


def _macro_metrics(
    frame: pd.DataFrame,
    *,
    group_column: str,
    model_column: str,
) -> tuple[dict[str, float], int, int]:
    rows: list[dict[str, float]] = []
    for _, group in frame.groupby(group_column, sort=True):
        rows.append(
            binary_metrics(
                group["actual"].to_numpy(float),
                group[model_column].to_numpy(float),
            )
        )
    values = pd.DataFrame(rows)
    return (
        {
            metric: float(values[metric].mean(skipna=True))
            for metric in ("auc", "log_loss", "brier", "rmse", "accuracy")
        },
        len(values),
        int(values["auc"].notna().sum()),
    )


def aggregate_model_metrics(frame: pd.DataFrame) -> pd.DataFrame:
    """Return overall and unweighted macro learner/skill metrics."""

    _validate_predictions(frame)
    labels = frame["actual"].to_numpy(float)
    result: list[dict[str, object]] = []
    for model in MODEL_COLUMNS:
        overall = binary_metrics(labels, frame[model].to_numpy(float))
        result.append(
            {
                "scope": "overall_interaction",
                "model": model,
                "n_interactions": len(frame),
                "group_count": 1,
                "defined_auc_groups": int(np.isfinite(overall["auc"])),
                **overall,
            }
        )
        for scope, group_column in (
            ("macro_learner", "student_id"),
            ("macro_skill", "skill_id"),
        ):
            metrics, group_count, defined_auc_groups = _macro_metrics(
                frame,
                group_column=group_column,
                model_column=model,
            )
            result.append(
                {
                    "scope": scope,
                    "model": model,
                    "n_interactions": len(frame),
                    "group_count": group_count,
                    "defined_auc_groups": defined_auc_groups,
                    **metrics,
                }
            )
    return pd.DataFrame(result)


def _oriented_difference(metric: str, model_a: float, model_b: float) -> float:
    if metric == "auc":
        return model_a - model_b
    if metric in {"log_loss", "brier"}:
        return model_b - model_a
    raise ValueError(f"unsupported primary metric: {metric}")


def _centered_bootstrap_p(samples: np.ndarray, observed: float) -> float:
    finite = samples[np.isfinite(samples)]
    if not np.isfinite(observed) or not len(finite):
        return float("nan")
    centered = finite - observed
    threshold = abs(observed)
    lower = (np.count_nonzero(centered <= -threshold) + 1.0) / (len(finite) + 1.0)
    upper = (np.count_nonzero(centered >= threshold) + 1.0) / (len(finite) + 1.0)
    return float(min(1.0, 2.0 * min(lower, upper)))


def _paired_learner_effect(
    frame: pd.DataFrame,
    *,
    model_a: str,
    model_b: str,
    metric: str,
) -> tuple[float, float, int]:
    deltas: list[float] = []
    for _, learner in frame.groupby("student_id", sort=True):
        labels = learner["actual"].to_numpy(float)
        metrics_a = binary_metrics(labels, learner[model_a].to_numpy(float))
        metrics_b = binary_metrics(labels, learner[model_b].to_numpy(float))
        delta = _oriented_difference(metric, metrics_a[metric], metrics_b[metric])
        if np.isfinite(delta):
            deltas.append(float(delta))
    if not deltas:
        return float("nan"), float("nan"), 0
    values = np.asarray(deltas, dtype=float)
    mean = float(np.mean(values))
    standard_deviation = float(np.std(values, ddof=1)) if len(values) > 1 else 0.0
    effect = mean / standard_deviation if standard_deviation > 0 else float("nan")
    return mean, float(effect), len(values)


def joint_learner_bootstrap(
    frame: pd.DataFrame,
    *,
    replicates: int = 1000,
    seed: int = 20260818,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Use one learner-resample stream for every model and paired comparison."""

    _validate_predictions(frame)
    if replicates < 1:
        raise ValueError("replicates must be positive")
    learners = np.asarray(sorted(frame["student_id"].unique()))
    if len(learners) < 2:
        raise ValueError("learner bootstrap requires at least two learners")
    groups = {
        learner: np.flatnonzero(frame["student_id"].to_numpy() == learner)
        for learner in learners
    }
    labels = frame["actual"].to_numpy(float)
    model_values = {model: frame[model].to_numpy(float) for model in MODEL_COLUMNS}
    metric_samples = {
        (model, metric): np.full(replicates, np.nan, dtype=float)
        for model in MODEL_COLUMNS
        for metric in PRIMARY_METRICS
    }

    rng = np.random.default_rng(seed)
    for replicate in range(replicates):
        sampled = rng.choice(learners, size=len(learners), replace=True)
        indices = np.concatenate([groups[learner] for learner in sampled])
        sampled_labels = labels[indices]
        for model in MODEL_COLUMNS:
            metrics = binary_metrics(sampled_labels, model_values[model][indices])
            for metric in PRIMARY_METRICS:
                metric_samples[(model, metric)][replicate] = metrics[metric]

    ci_rows: list[dict[str, object]] = []
    observed_metrics = {
        model: binary_metrics(labels, values) for model, values in model_values.items()
    }
    for model in MODEL_COLUMNS:
        for metric in PRIMARY_METRICS:
            samples = metric_samples[(model, metric)]
            finite = samples[np.isfinite(samples)]
            if not len(finite):
                low = high = float("nan")
            else:
                low, high = np.quantile(finite, [0.025, 0.975])
            ci_rows.append(
                {
                    "model": model,
                    "metric": metric,
                    "estimate": observed_metrics[model][metric],
                    "ci_low": float(low),
                    "ci_high": float(high),
                    "replicates": replicates,
                    "finite_replicates": len(finite),
                    "seed": seed,
                    "resampling_unit": "learner",
                    "interval": "percentile_95",
                }
            )

    pair_rows: list[dict[str, object]] = []
    for comparison, (model_a, model_b) in PAIRED_COMPARISONS.items():
        for metric in PRIMARY_METRICS:
            observed = _oriented_difference(
                metric,
                observed_metrics[model_a][metric],
                observed_metrics[model_b][metric],
            )
            differences = np.asarray(
                [
                    _oriented_difference(metric, a, b)
                    for a, b in zip(
                        metric_samples[(model_a, metric)],
                        metric_samples[(model_b, metric)],
                        strict=True,
                    )
                ],
                dtype=float,
            )
            finite = differences[np.isfinite(differences)]
            if len(finite):
                low, high = np.quantile(finite, [0.025, 0.975])
            else:
                low = high = float("nan")
            learner_mean, effect_size, learner_count = _paired_learner_effect(
                frame,
                model_a=model_a,
                model_b=model_b,
                metric=metric,
            )
            pair_rows.append(
                {
                    "comparison": comparison,
                    "model_a": model_a,
                    "model_b": model_b,
                    "metric": metric,
                    "direction": "positive_favors_model_a",
                    "observed_difference": observed,
                    "ci_low": float(low),
                    "ci_high": float(high),
                    "raw_p": _centered_bootstrap_p(differences, observed),
                    "paired_learner_mean_difference": learner_mean,
                    "standardized_paired_mean_difference": effect_size,
                    "defined_learner_pairs": learner_count,
                    "replicates": replicates,
                    "finite_replicates": len(finite),
                    "seed": seed,
                    "resampling_unit": "learner",
                    "interval": "percentile_95",
                    "holm_family": "metric",
                }
            )

    pairs = pd.DataFrame(pair_rows)
    pairs["holm_adjusted_p"] = np.nan
    for metric, indices in pairs.groupby("metric", sort=False).groups.items():
        p_values = {
            str(pairs.at[index, "comparison"]): float(pairs.at[index, "raw_p"])
            for index in indices
        }
        adjusted = holm_adjust(p_values)
        for index in indices:
            pairs.at[index, "holm_adjusted_p"] = adjusted[
                str(pairs.at[index, "comparison"])
            ]
    return pd.DataFrame(ci_rows), pairs
