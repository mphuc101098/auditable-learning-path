"""Leakage-safe RQ1 primitives independent of final experiment orchestration."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Iterable, Mapping

import numpy as np


BKT_PARAMETER_BOUNDS = {
    "l0": (0.01, 0.99),
    "learn": (0.001, 0.30),
    "guess": (0.01, 0.40),
    "slip": (0.01, 0.40),
}
BKT_GUESS_SLIP_MAX = 0.95


@dataclass(frozen=True)
class BktParameters:
    l0: float
    learn: float
    guess: float
    slip: float

    def __post_init__(self) -> None:
        for name, (lower, upper) in BKT_PARAMETER_BOUNDS.items():
            value = float(getattr(self, name))
            if not math.isfinite(value) or not lower <= value <= upper:
                raise ValueError(f"{name}={value} is outside [{lower},{upper}]")
        if self.guess + self.slip > BKT_GUESS_SLIP_MAX:
            raise ValueError(f"guess + slip must be <= {BKT_GUESS_SLIP_MAX}")


def bkt_sequence_predictions(
    labels: Iterable[int | float], parameters: BktParameters
) -> np.ndarray:
    observations = np.asarray(list(labels), dtype=float)
    if not np.isin(observations, [0.0, 1.0]).all():
        raise ValueError("BKT observations must be binary")
    mastery = float(parameters.l0)
    predictions = np.empty(len(observations), dtype=float)
    for index, label in enumerate(observations):
        # Prediction is emitted before the current response changes state.
        predictions[index] = mastery * (1.0 - parameters.slip) + (
            1.0 - mastery
        ) * parameters.guess
        if label == 1.0:
            denominator = predictions[index]
            posterior = mastery * (1.0 - parameters.slip) / max(denominator, 1e-12)
        else:
            denominator = 1.0 - predictions[index]
            posterior = mastery * parameters.slip / max(denominator, 1e-12)
        mastery = posterior + (1.0 - posterior) * parameters.learn
        mastery = min(1.0, max(0.0, mastery))
    return predictions


def bkt_negative_log_likelihood(
    sequences: Iterable[Iterable[int | float]], parameters: BktParameters
) -> float:
    total = 0.0
    for labels in sequences:
        values = np.asarray(list(labels), dtype=float)
        probabilities = np.clip(
            bkt_sequence_predictions(values, parameters), 1e-7, 1.0 - 1e-7
        )
        total -= float(
            np.sum(values * np.log(probabilities) + (1.0 - values) * np.log(1.0 - probabilities))
        )
    return total


def auc_score(labels: np.ndarray, probabilities: np.ndarray) -> float:
    y = np.asarray(labels, dtype=float)
    p = np.asarray(probabilities, dtype=float)
    positive = int(y.sum())
    negative = len(y) - positive
    if positive == 0 or negative == 0:
        return float("nan")
    order = np.argsort(p, kind="mergesort")
    sorted_p = p[order]
    ranks = np.empty(len(y), dtype=float)
    start = 0
    while start < len(y):
        end = start + 1
        while end < len(y) and sorted_p[end] == sorted_p[start]:
            end += 1
        ranks[order[start:end]] = (start + 1 + end) / 2.0
        start = end
    rank_sum = float(ranks[y == 1].sum())
    return (rank_sum - positive * (positive + 1) / 2.0) / (positive * negative)


def binary_metrics(labels: np.ndarray, probabilities: np.ndarray) -> dict[str, float]:
    y = np.asarray(labels, dtype=float)
    p = np.clip(np.asarray(probabilities, dtype=float), 1e-7, 1.0 - 1e-7)
    if len(y) == 0 or len(y) != len(p) or not np.isin(y, [0.0, 1.0]).all():
        raise ValueError("labels/probabilities must be non-empty aligned binary data")
    errors = p - y
    return {
        "auc": float(auc_score(y, p)),
        "log_loss": float(-np.mean(y * np.log(p) + (1.0 - y) * np.log(1.0 - p))),
        "brier": float(np.mean(errors**2)),
        "rmse": float(np.sqrt(np.mean(errors**2))),
        "accuracy": float(np.mean((p >= 0.5) == y)),
    }


def holm_adjust(p_values: Mapping[str, float]) -> dict[str, float]:
    ordered = sorted(
        ((str(name), float(value)) for name, value in p_values.items()),
        key=lambda row: row[1],
    )
    result: dict[str, float] = {}
    running = 0.0
    total = len(ordered)
    for index, (name, value) in enumerate(ordered):
        adjusted = min(1.0, (total - index) * value)
        running = max(running, adjusted)
        result[name] = running
    return result


def paired_learner_bootstrap(
    learner_ids: np.ndarray,
    labels: np.ndarray,
    model_a: np.ndarray,
    model_b: np.ndarray,
    *,
    metric: str,
    replicates: int,
    seed: int,
) -> dict[str, float | int | str]:
    learners = np.asarray(learner_ids)
    y = np.asarray(labels, dtype=float)
    a = np.asarray(model_a, dtype=float)
    b = np.asarray(model_b, dtype=float)
    if not (len(learners) == len(y) == len(a) == len(b)):
        raise ValueError("paired arrays must have equal length")
    unique = np.unique(learners)
    if len(unique) < 2 or replicates < 1:
        raise ValueError("bootstrap requires at least two learners and one replicate")
    groups = {learner: np.flatnonzero(learners == learner) for learner in unique}

    def difference(indices: np.ndarray) -> float:
        metrics_a = binary_metrics(y[indices], a[indices])
        metrics_b = binary_metrics(y[indices], b[indices])
        if metric == "auc":
            return metrics_a[metric] - metrics_b[metric]
        if metric in {"log_loss", "brier", "rmse"}:
            return metrics_b[metric] - metrics_a[metric]
        if metric == "accuracy":
            return metrics_a[metric] - metrics_b[metric]
        raise ValueError(f"unsupported bootstrap metric: {metric}")

    observed = difference(np.arange(len(y)))
    rng = np.random.default_rng(seed)
    samples = np.empty(replicates, dtype=float)
    for index in range(replicates):
        sampled = rng.choice(unique, size=len(unique), replace=True)
        row_indices = np.concatenate([groups[learner] for learner in sampled])
        samples[index] = difference(row_indices)
    finite = samples[np.isfinite(samples)]
    if len(finite) == 0:
        raise ValueError("bootstrap metric is undefined in every replicate")
    low, high = np.quantile(finite, [0.025, 0.975])
    centered = finite - observed
    p_value = min(
        1.0,
        2.0
        * min(
            float(np.mean(centered <= -abs(observed))),
            float(np.mean(centered >= abs(observed))),
        ),
    )
    return {
        "metric": metric,
        "difference": float(observed),
        "ci_low": float(low),
        "ci_high": float(high),
        "p_value": p_value,
        "replicates": int(replicates),
        "finite_replicates": int(len(finite)),
        "seed": int(seed),
        "resampling_unit": "learner",
    }
