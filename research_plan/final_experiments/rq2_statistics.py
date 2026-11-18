"""Central learner-paired statistical comparison pipeline for RQ2."""

from __future__ import annotations

import math
from statistics import mean, median
from typing import Mapping, Sequence

import numpy as np
from scipy.stats import rankdata, wilcoxon

PRIMARY_COMPARISONS = (
    ("B1", "B3"),
    ("B3", "PROPOSED"),
)
SECONDARY_COMPARISONS = (("PROPOSED", "B0"), ("PROPOSED", "B2"))


def run_paired_comparisons(
    records: Sequence[Mapping[str, object]],
    *,
    bootstrap_replicates: int = 1000,
    seed: int = 20260824,
) -> list[dict[str, object]]:
    if bootstrap_replicates <= 0:
        raise ValueError("bootstrap_replicates must be positive")
    index: dict[tuple[str, str], Mapping[str, object]] = {}
    methods: set[str] = set()
    learners: set[str] = set()
    metric_names: set[str] = set()
    for record in records:
        learner = str(record.get("learnerId", "")).strip()
        method = str(record.get("method", "")).strip()
        metrics = record.get("metrics")
        if not learner or not method or not isinstance(metrics, Mapping):
            raise ValueError("invalid metric record")
        key = (learner, method)
        if key in index:
            raise ValueError(f"duplicate learner/method record: {key}")
        index[key] = metrics
        learners.add(learner)
        methods.add(method)
        metric_names.update(str(name) for name in metrics)

    rng = np.random.default_rng(seed)
    rows: list[dict[str, object]] = []
    for metric in sorted(metric_names):
        metric_primary: list[dict[str, object]] = []
        for scope, comparisons in (
            ("primary", PRIMARY_COMPARISONS),
            ("secondary", SECONDARY_COMPARISONS),
        ):
            for model_a, model_b in comparisons:
                if model_a not in methods or model_b not in methods:
                    continue
                differences: list[float] = []
                excluded = 0
                for learner in sorted(learners):
                    a = _finite_metric(index.get((learner, model_a)), metric)
                    b = _finite_metric(index.get((learner, model_b)), metric)
                    if a is None or b is None:
                        excluded += 1
                    else:
                        differences.append(a - b)
                if not differences:
                    row = {
                        "metric": metric,
                        "comparison": f"{model_a}_vs_{model_b}",
                        "comparisonScope": scope,
                        "modelA": model_a,
                        "modelB": model_b,
                        "status": "NA",
                        "reason": "no_valid_paired_observations",
                        "nPairs": 0,
                        "nExcluded": excluded,
                        "meanDifference": None,
                        "medianDifference": None,
                        "bootstrapCi95Low": None,
                        "bootstrapCi95High": None,
                        "wilcoxonP": None,
                        "rankBiserial": None,
                        "holmAdjustedP": None,
                        "bootstrapReplicates": bootstrap_replicates,
                        "seed": seed,
                    }
                    rows.append(row)
                    if scope == "primary":
                        metric_primary.append(row)
                    continue
                ci_low, ci_high = _bootstrap_mean_ci(differences, bootstrap_replicates, rng)
                nonzero = [value for value in differences if value != 0.0]
                p_value = None
                effect = None
                if len(nonzero) >= 10:
                    p_value = float(wilcoxon(nonzero, alternative="two-sided").pvalue)
                    effect = _rank_biserial(nonzero)
                row = {
                    "metric": metric,
                    "comparison": f"{model_a}_vs_{model_b}",
                    "comparisonScope": scope,
                    "modelA": model_a,
                    "modelB": model_b,
                    "status": "OK",
                    "reason": None,
                    "nPairs": len(differences),
                    "nExcluded": excluded,
                    "meanDifference": mean(differences),
                    "medianDifference": median(differences),
                    "bootstrapCi95Low": ci_low,
                    "bootstrapCi95High": ci_high,
                    "wilcoxonP": p_value,
                    "rankBiserial": effect,
                    "holmAdjustedP": None,
                    "bootstrapReplicates": bootstrap_replicates,
                    "seed": seed,
                }
                rows.append(row)
                if scope == "primary":
                    metric_primary.append(row)
        _apply_holm(metric_primary)
    return rows


def _finite_metric(metrics: Mapping[str, object] | None, name: str) -> float | None:
    if metrics is None:
        return None
    value = metrics.get(name)
    if not isinstance(value, int | float):
        return None
    number = float(value)
    return number if math.isfinite(number) else None


def _bootstrap_mean_ci(
    differences: Sequence[float],
    replicates: int,
    rng: np.random.Generator,
) -> tuple[float, float]:
    values = np.asarray(differences, dtype=float)
    indices = rng.integers(0, len(values), size=(replicates, len(values)))
    boot = values[indices].mean(axis=1)
    low, high = np.percentile(boot, [2.5, 97.5])
    return float(low), float(high)


def _rank_biserial(differences: Sequence[float]) -> float:
    values = np.asarray(differences, dtype=float)
    ranks = rankdata(np.abs(values), method="average")
    positive = float(ranks[values > 0].sum())
    negative = float(ranks[values < 0].sum())
    total = positive + negative
    return (positive - negative) / total if total else 0.0


def _apply_holm(rows: Sequence[dict[str, object]]) -> None:
    eligible = [row for row in rows if row["wilcoxonP"] is not None]
    ordered = sorted(eligible, key=lambda row: float(row["wilcoxonP"]))
    running = 0.0
    total = len(ordered)
    for index, row in enumerate(ordered):
        adjusted = min(1.0, (total - index) * float(row["wilcoxonP"]))
        running = max(running, adjusted)
        row["holmAdjustedP"] = running
