"""Train/validation-only fitted PFA and BKT for the normative RQ1 protocol."""

from __future__ import annotations

import math
import logging
from dataclasses import asdict, dataclass
from typing import Iterable, Mapping

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit

from research_plan.final_experiments.rq1_methods import (
    BKT_GUESS_SLIP_MAX,
    BKT_PARAMETER_BOUNDS,
    BktParameters,
    binary_metrics,
    bkt_sequence_predictions,
)


REQUIRED_COLUMNS = {
    "student_id",
    "skill_id",
    "interaction_order",
    "correct",
    "prior_successes",
    "prior_failures",
    "prior_opportunities",
    "learner_split",
}

DEFAULT_BKT_STARTS = (
    BktParameters(0.20, 0.05, 0.20, 0.10),
    BktParameters(0.50, 0.10, 0.20, 0.10),
    BktParameters(0.80, 0.05, 0.10, 0.20),
    BktParameters(0.30, 0.20, 0.30, 0.05),
    BktParameters(0.70, 0.15, 0.05, 0.30),
)

LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True)
class PfaConfig:
    c_values: tuple[float, ...] = (0.01, 0.1, 1.0, 10.0)
    maxiter: int = 1000
    ftol: float = 1e-9
    tie_tolerance: float = 1e-6


@dataclass(frozen=True)
class PfaModel:
    global_intercept: float
    skill_offsets: Mapping[int, float]
    success_slope: float
    failure_slope: float

    def predict(self, frame: pd.DataFrame) -> np.ndarray:
        offsets = frame["skill_id"].map(self.skill_offsets).fillna(0.0).to_numpy(float)
        logits = (
            self.global_intercept
            + offsets
            + self.success_slope * frame["prior_successes"].to_numpy(float)
            + self.failure_slope * frame["prior_failures"].to_numpy(float)
        )
        return np.clip(expit(logits), 1e-7, 1.0 - 1e-7)

    def to_dict(self) -> dict[str, object]:
        return {
            "global_intercept": self.global_intercept,
            "skill_offsets": {
                str(skill): value for skill, value in sorted(self.skill_offsets.items())
            },
            "success_slope": self.success_slope,
            "failure_slope": self.failure_slope,
            "unseen_skill_fallback": "global_intercept",
        }


@dataclass(frozen=True)
class PfaCandidateDiagnostic:
    c: float
    optimizer_success: bool
    optimizer_status: int
    optimizer_message: str
    iterations: int
    objective: float
    validation_log_loss: float | None


@dataclass(frozen=True)
class PfaTrainingResult:
    model: PfaModel
    selected_c: float
    validation_log_loss: float
    candidates: tuple[PfaCandidateDiagnostic, ...]
    train_rows: int
    validation_rows: int

    def to_dict(self) -> dict[str, object]:
        return {
            "model": self.model.to_dict(),
            "selected_c": self.selected_c,
            "validation_log_loss": self.validation_log_loss,
            "train_rows": self.train_rows,
            "validation_rows": self.validation_rows,
            "candidates": [asdict(candidate) for candidate in self.candidates],
        }


@dataclass(frozen=True)
class BktConfig:
    shrinkage_values: tuple[float, ...] = (0.0, 0.1, 1.0, 10.0)
    minimum_interactions: tuple[int, ...] = (20, 50, 100)
    starts: tuple[BktParameters, ...] = DEFAULT_BKT_STARTS
    maxiter: int = 2000
    ftol: float = 1e-9
    tie_tolerance: float = 1e-6
    bound_tolerance: float = 1e-6


@dataclass(frozen=True)
class BktOptimizerDiagnostic:
    skill_id: int | None
    shrinkage_lambda: float
    success: bool
    accepted: bool
    objective: float | None
    iterations: int
    message: str
    bound_hit: bool
    hessian_finite: bool
    selected_start: int | None
    parameters: BktParameters | None

    def to_dict(self) -> dict[str, object]:
        payload = asdict(self)
        if self.parameters is not None:
            payload["parameters"] = asdict(self.parameters)
        return payload


@dataclass(frozen=True)
class BktConfigDiagnostic:
    shrinkage_lambda: float
    minimum_interactions: int
    validation_log_loss: float
    fitted_skills: int
    fallback_skills: int


@dataclass(frozen=True)
class BktTrainingResult:
    pooled_parameters: BktParameters
    selected_lambda: float
    selected_minimum_interactions: int
    skill_parameters: Mapping[int, BktParameters]
    fallback_reasons: Mapping[int, str]
    train_interactions: Mapping[int, int]
    pooled_diagnostic: BktOptimizerDiagnostic
    skill_diagnostics: tuple[BktOptimizerDiagnostic, ...]
    config_diagnostics: tuple[BktConfigDiagnostic, ...]
    validation_log_loss: float

    def predict(self, frame: pd.DataFrame) -> np.ndarray:
        return predict_bkt_frame(frame, self.pooled_parameters, self.skill_parameters)

    def diagnostics_dict(self) -> dict[str, object]:
        return {
            "selected_lambda": self.selected_lambda,
            "selected_minimum_interactions": self.selected_minimum_interactions,
            "validation_log_loss": self.validation_log_loss,
            "pooled": self.pooled_diagnostic.to_dict(),
            "skill_fits": [row.to_dict() for row in self.skill_diagnostics],
            "config_candidates": [asdict(row) for row in self.config_diagnostics],
            "fallback_counts": {
                reason: sum(1 for value in self.fallback_reasons.values() if value == reason)
                for reason in sorted(set(self.fallback_reasons.values()))
            },
        }

    def parameter_rows(self) -> list[dict[str, object]]:
        rows: list[dict[str, object]] = []
        for skill in sorted(self.train_interactions):
            parameters = self.skill_parameters.get(skill, self.pooled_parameters)
            rows.append(
                {
                    "skill_id": skill,
                    "parameter_source": "per_skill" if skill in self.skill_parameters else "pooled_fallback",
                    "fallback_reason": self.fallback_reasons.get(skill, ""),
                    "train_interactions": self.train_interactions[skill],
                    "l0": parameters.l0,
                    "learn": parameters.learn,
                    "guess": parameters.guess,
                    "slip": parameters.slip,
                    "selected_lambda": self.selected_lambda,
                    "selected_minimum_interactions": self.selected_minimum_interactions,
                }
            )
        return rows


@dataclass(frozen=True)
class _PreparedBktSequences:
    labels_by_time: tuple[np.ndarray, ...]
    sequence_count: int


def _prepare_bkt_sequences(
    sequences: Iterable[np.ndarray | Iterable[int | float]],
) -> _PreparedBktSequences:
    ordered = sorted(
        (np.asarray(list(sequence), dtype=float) for sequence in sequences),
        key=len,
        reverse=True,
    )
    if any(not np.isin(sequence, [0.0, 1.0]).all() for sequence in ordered):
        raise ValueError("BKT observations must be binary")
    maximum = max((len(sequence) for sequence in ordered), default=0)
    labels_by_time = tuple(
        np.asarray([sequence[index] for sequence in ordered if len(sequence) > index])
        for index in range(maximum)
    )
    return _PreparedBktSequences(labels_by_time, len(ordered))


def _prepared_bkt_nll(
    prepared: _PreparedBktSequences,
    parameters: BktParameters,
) -> float:
    mastery = np.full(prepared.sequence_count, parameters.l0, dtype=float)
    total = 0.0
    for labels in prepared.labels_by_time:
        active = len(labels)
        current = mastery[:active]
        probabilities = np.clip(
            current * (1.0 - parameters.slip)
            + (1.0 - current) * parameters.guess,
            1e-12,
            1.0 - 1e-12,
        )
        total -= float(
            np.sum(
                labels * np.log(probabilities)
                + (1.0 - labels) * np.log(1.0 - probabilities)
            )
        )
        correct = labels == 1.0
        posterior = np.empty(active, dtype=float)
        posterior[correct] = (
            current[correct] * (1.0 - parameters.slip) / probabilities[correct]
        )
        posterior[~correct] = (
            current[~correct]
            * parameters.slip
            / (1.0 - probabilities[~correct])
        )
        posterior = np.clip(posterior, 0.0, 1.0)
        mastery[:active] = np.clip(
            posterior + (1.0 - posterior) * parameters.learn,
            0.0,
            1.0,
        )
    return total


def bkt_prepared_negative_log_likelihood(
    sequences: Iterable[np.ndarray | Iterable[int | float]],
    parameters: BktParameters,
) -> float:
    """Vectorized-across-sequences equivalent of the reference BKT NLL."""

    return _prepared_bkt_nll(_prepare_bkt_sequences(sequences), parameters)


def _validate_training_frames(train: pd.DataFrame, validation: pd.DataFrame) -> None:
    for name, frame, expected_split in (
        ("train", train, "train"),
        ("validation", validation, "validation"),
    ):
        missing = REQUIRED_COLUMNS - set(frame.columns)
        if missing:
            raise ValueError(f"{name} frame missing columns: {sorted(missing)}")
        splits = set(str(value) for value in frame["learner_split"].unique())
        if "test" in splits:
            raise ValueError(f"{name} frame contains the test split")
        if splits != {expected_split}:
            raise ValueError(f"{name} frame has unexpected splits: {sorted(splits)}")
        labels = frame["correct"].to_numpy()
        if not np.isin(labels, [0, 1]).all():
            raise ValueError(f"{name} frame has non-binary labels")
        histories = frame[["prior_successes", "prior_failures", "prior_opportunities"]]
        if (histories.to_numpy() < 0).any():
            raise ValueError(f"{name} frame has negative history values")
        if not (
            histories["prior_successes"] + histories["prior_failures"]
            == histories["prior_opportunities"]
        ).all():
            raise ValueError(f"{name} frame has inconsistent history values")
    overlap = set(train["student_id"].unique()) & set(validation["student_id"].unique())
    if overlap:
        raise ValueError("train and validation learners overlap")


def fit_regularized_pfa(
    train: pd.DataFrame,
    validation: pd.DataFrame,
    config: PfaConfig = PfaConfig(),
) -> PfaTrainingResult:
    _validate_training_frames(train, validation)
    if not config.c_values or any(value <= 0 for value in config.c_values):
        raise ValueError("PFA c_values must be positive")

    skills = sorted(int(value) for value in train["skill_id"].unique())
    skill_index = {skill: index for index, skill in enumerate(skills)}
    train_skill_indices = train["skill_id"].map(skill_index).to_numpy(int)
    y = train["correct"].to_numpy(float)
    successes = train["prior_successes"].to_numpy(float)
    failures = train["prior_failures"].to_numpy(float)
    positive_rate = (float(y.sum()) + 1.0) / (len(y) + 2.0)
    initial = np.zeros(len(skills) + 3, dtype=float)
    initial[0] = math.log(positive_rate / (1.0 - positive_rate))

    candidate_rows: list[PfaCandidateDiagnostic] = []
    fitted: dict[float, tuple[PfaModel, float]] = {}
    for c_value in sorted(set(float(value) for value in config.c_values)):
        inverse_c = 1.0 / c_value

        def objective(parameters: np.ndarray) -> tuple[float, np.ndarray]:
            global_intercept = parameters[0]
            offsets = parameters[1 : 1 + len(skills)]
            success_slope = parameters[-2]
            failure_slope = parameters[-1]
            logits = (
                global_intercept
                + offsets[train_skill_indices]
                + success_slope * successes
                + failure_slope * failures
            )
            probabilities = expit(logits)
            loss = float(np.sum(np.logaddexp(0.0, logits) - y * logits))
            regularized = parameters[1:]
            loss += 0.5 * inverse_c * float(np.dot(regularized, regularized))
            residual = probabilities - y
            gradient = np.empty_like(parameters)
            gradient[0] = float(residual.sum())
            gradient[1 : 1 + len(skills)] = np.bincount(
                train_skill_indices,
                weights=residual,
                minlength=len(skills),
            ) + inverse_c * offsets
            gradient[-2] = float(np.dot(residual, successes)) + inverse_c * success_slope
            gradient[-1] = float(np.dot(residual, failures)) + inverse_c * failure_slope
            return loss, gradient

        result = minimize(
            objective,
            initial,
            method="L-BFGS-B",
            jac=True,
            options={"maxiter": config.maxiter, "ftol": config.ftol, "maxls": 50},
        )
        validation_loss: float | None = None
        if result.success and np.isfinite(result.x).all() and math.isfinite(float(result.fun)):
            model = PfaModel(
                global_intercept=float(result.x[0]),
                skill_offsets={
                    skill: float(result.x[1 + index])
                    for skill, index in skill_index.items()
                },
                success_slope=float(result.x[-2]),
                failure_slope=float(result.x[-1]),
            )
            validation_loss = binary_metrics(
                validation["correct"].to_numpy(float), model.predict(validation)
            )["log_loss"]
            fitted[c_value] = (model, validation_loss)
        candidate_rows.append(
            PfaCandidateDiagnostic(
                c=c_value,
                optimizer_success=bool(result.success),
                optimizer_status=int(result.status),
                optimizer_message=str(result.message),
                iterations=int(result.nit),
                objective=float(result.fun) if math.isfinite(float(result.fun)) else float("nan"),
                validation_log_loss=validation_loss,
            )
        )

    if not fitted:
        raise RuntimeError("every PFA candidate failed to converge")
    best_loss = min(value[1] for value in fitted.values())
    tied = [
        c_value
        for c_value, (_, loss) in fitted.items()
        if loss <= best_loss + config.tie_tolerance
    ]
    selected_c = min(tied)
    model, validation_loss = fitted[selected_c]
    return PfaTrainingResult(
        model=model,
        selected_c=selected_c,
        validation_log_loss=float(validation_loss),
        candidates=tuple(candidate_rows),
        train_rows=len(train),
        validation_rows=len(validation),
    )


def _parameter_array(parameters: BktParameters) -> np.ndarray:
    return np.array(
        [parameters.l0, parameters.learn, parameters.guess, parameters.slip],
        dtype=float,
    )


def _logit(values: np.ndarray) -> np.ndarray:
    clipped = np.clip(values, 1e-8, 1.0 - 1e-8)
    return np.log(clipped / (1.0 - clipped))


def _finite_hessian_is_finite(objective: object, point: np.ndarray) -> bool:
    step = 1e-4
    size = len(point)
    hessian = np.empty((size, size), dtype=float)
    try:
        for row in range(size):
            for column in range(size):
                e_row = np.zeros(size)
                e_col = np.zeros(size)
                e_row[row] = step
                e_col[column] = step
                values = (
                    objective(point + e_row + e_col)
                    - objective(point + e_row - e_col)
                    - objective(point - e_row + e_col)
                    + objective(point - e_row - e_col)
                ) / (4.0 * step * step)
                hessian[row, column] = float(values)
    except (FloatingPointError, ValueError, OverflowError):
        return False
    return bool(np.isfinite(hessian).all())


def _fit_bkt_parameters(
    sequences: Iterable[np.ndarray],
    *,
    starts: tuple[BktParameters, ...],
    shrinkage_lambda: float,
    pooled: BktParameters | None,
    config: BktConfig,
    skill_id: int | None,
) -> tuple[BktParameters | None, BktOptimizerDiagnostic]:
    sequence_list = [np.asarray(values, dtype=float) for values in sequences]
    prepared_sequences = _prepare_bkt_sequences(sequence_list)
    pooled_logits = _logit(_parameter_array(pooled)) if pooled is not None else None

    def objective(values: np.ndarray) -> float:
        try:
            parameters = BktParameters(*[float(value) for value in values])
        except ValueError:
            return 1e100
        loss = _prepared_bkt_nll(prepared_sequences, parameters)
        if pooled_logits is not None and shrinkage_lambda > 0:
            delta = _logit(values) - pooled_logits
            loss += 0.5 * shrinkage_lambda * float(np.dot(delta, delta))
        return float(loss)

    bounds = tuple(BKT_PARAMETER_BOUNDS.values())
    constraint = {
        "type": "ineq",
        "fun": lambda values: BKT_GUESS_SLIP_MAX - values[2] - values[3],
    }
    candidates: list[tuple[object, int]] = []
    for start_index, start in enumerate(starts):
        result = minimize(
            objective,
            _parameter_array(start),
            method="SLSQP",
            bounds=bounds,
            constraints=(constraint,),
            options={"maxiter": config.maxiter, "ftol": config.ftol, "disp": False},
        )
        if np.isfinite(result.x).all() and math.isfinite(float(result.fun)):
            candidates.append((result, start_index))
    if not candidates:
        diagnostic = BktOptimizerDiagnostic(
            skill_id=skill_id,
            shrinkage_lambda=shrinkage_lambda,
            success=False,
            accepted=False,
            objective=None,
            iterations=0,
            message="no finite optimizer result",
            bound_hit=False,
            hessian_finite=False,
            selected_start=None,
            parameters=None,
        )
        return None, diagnostic

    result, start_index = min(candidates, key=lambda row: float(row[0].fun))
    parameters: BktParameters | None
    try:
        parameters = BktParameters(*[float(value) for value in result.x])
    except ValueError:
        parameters = None
    bound_hit = any(
        abs(float(value) - lower) <= config.bound_tolerance
        or abs(float(value) - upper) <= config.bound_tolerance
        for value, (lower, upper) in zip(result.x, bounds, strict=True)
    )
    hessian_finite = _finite_hessian_is_finite(objective, np.asarray(result.x, dtype=float))
    accepted = bool(
        result.success
        and parameters is not None
        and hessian_finite
        and (skill_id is None or not bound_hit)
    )
    diagnostic = BktOptimizerDiagnostic(
        skill_id=skill_id,
        shrinkage_lambda=shrinkage_lambda,
        success=bool(result.success),
        accepted=accepted,
        objective=float(result.fun),
        iterations=int(result.nit),
        message=str(result.message),
        bound_hit=bound_hit,
        hessian_finite=hessian_finite,
        selected_start=start_index,
        parameters=parameters,
    )
    return (parameters if accepted else None), diagnostic


def _skill_sequences(frame: pd.DataFrame) -> dict[int, list[np.ndarray]]:
    order_columns = ["student_id", "skill_id"]
    if "event_sequence_index" in frame.columns:
        order_columns.append("event_sequence_index")
    order_columns.append("interaction_order")
    ordered = frame.sort_values(order_columns, kind="stable")
    result: dict[int, list[np.ndarray]] = {}
    for (_, skill), group in ordered.groupby(["student_id", "skill_id"], sort=False):
        result.setdefault(int(skill), []).append(group["correct"].to_numpy(float))
    return result


def predict_bkt_frame(
    frame: pd.DataFrame,
    pooled_parameters: BktParameters,
    skill_parameters: Mapping[int, BktParameters],
) -> np.ndarray:
    predictions = pd.Series(index=frame.index, dtype=float)
    order_columns = ["student_id", "skill_id"]
    if "event_sequence_index" in frame.columns:
        order_columns.append("event_sequence_index")
    order_columns.append("interaction_order")
    ordered = frame.sort_values(order_columns, kind="stable")
    for (_, skill), group in ordered.groupby(["student_id", "skill_id"], sort=False):
        parameters = skill_parameters.get(int(skill), pooled_parameters)
        values = bkt_sequence_predictions(group["correct"].to_numpy(float), parameters)
        predictions.loc[group.index] = values
    return predictions.loc[frame.index].to_numpy(float)


def fit_bkt(
    train: pd.DataFrame,
    validation: pd.DataFrame,
    config: BktConfig = BktConfig(),
) -> BktTrainingResult:
    _validate_training_frames(train, validation)
    if not config.shrinkage_values or any(value < 0 for value in config.shrinkage_values):
        raise ValueError("BKT shrinkage values must be non-negative")
    if not config.minimum_interactions or any(value < 1 for value in config.minimum_interactions):
        raise ValueError("BKT minimum_interactions must be positive")
    if not config.starts:
        raise ValueError("BKT requires at least one fixed start")

    train_sequences = _skill_sequences(train)
    all_sequences = [sequence for rows in train_sequences.values() for sequence in rows]
    pooled_parameters, pooled_diagnostic = _fit_bkt_parameters(
        all_sequences,
        starts=config.starts,
        shrinkage_lambda=0.0,
        pooled=None,
        config=config,
        skill_id=None,
    )
    if pooled_parameters is None:
        raise RuntimeError(f"pooled BKT failed: {pooled_diagnostic.message}")

    train_interactions = {
        skill: int(sum(len(sequence) for sequence in rows))
        for skill, rows in train_sequences.items()
    }
    lowest_minimum = min(config.minimum_interactions)
    fitted_by_lambda: dict[float, dict[int, BktParameters]] = {}
    diagnostic_by_lambda: dict[float, dict[int, BktOptimizerDiagnostic]] = {}
    all_skill_diagnostics: list[BktOptimizerDiagnostic] = []
    for shrinkage_lambda in sorted(set(float(value) for value in config.shrinkage_values)):
        LOGGER.info("Fitting per-skill BKT candidates for lambda=%s", shrinkage_lambda)
        fitted_by_lambda[shrinkage_lambda] = {}
        diagnostic_by_lambda[shrinkage_lambda] = {}
        for skill in sorted(train_sequences):
            if train_interactions[skill] < lowest_minimum:
                continue
            parameters, diagnostic = _fit_bkt_parameters(
                train_sequences[skill],
                starts=config.starts,
                shrinkage_lambda=shrinkage_lambda,
                pooled=pooled_parameters,
                config=config,
                skill_id=skill,
            )
            diagnostic_by_lambda[shrinkage_lambda][skill] = diagnostic
            all_skill_diagnostics.append(diagnostic)
            if parameters is not None:
                fitted_by_lambda[shrinkage_lambda][skill] = parameters
        LOGGER.info(
            "Completed lambda=%s: accepted=%s attempted=%s",
            shrinkage_lambda,
            len(fitted_by_lambda[shrinkage_lambda]),
            len(diagnostic_by_lambda[shrinkage_lambda]),
        )

    config_rows: list[BktConfigDiagnostic] = []
    candidate_parameters: dict[tuple[float, int], dict[int, BktParameters]] = {}
    validation_labels = validation["correct"].to_numpy(float)
    for shrinkage_lambda in sorted(fitted_by_lambda):
        for minimum in sorted(set(int(value) for value in config.minimum_interactions)):
            parameters = {
                skill: value
                for skill, value in fitted_by_lambda[shrinkage_lambda].items()
                if train_interactions[skill] >= minimum
            }
            predictions = predict_bkt_frame(validation, pooled_parameters, parameters)
            validation_loss = binary_metrics(validation_labels, predictions)["log_loss"]
            candidate_parameters[(shrinkage_lambda, minimum)] = parameters
            config_rows.append(
                BktConfigDiagnostic(
                    shrinkage_lambda=shrinkage_lambda,
                    minimum_interactions=minimum,
                    validation_log_loss=float(validation_loss),
                    fitted_skills=len(parameters),
                    fallback_skills=len(train_interactions) - len(parameters),
                )
            )

    best_loss = min(row.validation_log_loss for row in config_rows)
    tied = [
        row
        for row in config_rows
        if row.validation_log_loss <= best_loss + config.tie_tolerance
    ]
    selected = max(tied, key=lambda row: (row.shrinkage_lambda, row.minimum_interactions))
    selected_parameters = candidate_parameters[
        (selected.shrinkage_lambda, selected.minimum_interactions)
    ]
    fallback_reasons: dict[int, str] = {}
    selected_diagnostics = diagnostic_by_lambda[selected.shrinkage_lambda]
    for skill, count in train_interactions.items():
        if count < selected.minimum_interactions:
            fallback_reasons[skill] = "below_minimum_interactions"
        elif skill not in selected_parameters:
            diagnostic = selected_diagnostics.get(skill)
            fallback_reasons[skill] = (
                "optimization_failed"
                if diagnostic is None or not diagnostic.success
                else "unreliable_fit"
            )

    return BktTrainingResult(
        pooled_parameters=pooled_parameters,
        selected_lambda=selected.shrinkage_lambda,
        selected_minimum_interactions=selected.minimum_interactions,
        skill_parameters=selected_parameters,
        fallback_reasons=fallback_reasons,
        train_interactions=train_interactions,
        pooled_diagnostic=pooled_diagnostic,
        skill_diagnostics=tuple(all_skill_diagnostics),
        config_diagnostics=tuple(config_rows),
        validation_log_loss=selected.validation_log_loss,
    )
