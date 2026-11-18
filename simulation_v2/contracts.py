"""Immutable scientific boundaries for the frozen Simulation V2 design."""

from __future__ import annotations

import math
from numbers import Integral, Real
from dataclasses import dataclass
from types import MappingProxyType
from typing import Mapping


class ContractError(ValueError):
    pass


def probabilities(values: Mapping[str, float], label: str) -> None:
    if not values or any(not math.isfinite(v) or not 0 <= v <= 1 for v in values.values()):
        raise ContractError(f"{label} must contain finite probabilities")


@dataclass(frozen=True)
class LatentState:
    values: Mapping[str, float]

    def __post_init__(self) -> None:
        probabilities(self.values, "latent state")
        object.__setattr__(self, "values", MappingProxyType(dict(self.values)))


@dataclass(frozen=True)
class EstimatedMastery:
    values: Mapping[str, float]

    def __post_init__(self) -> None:
        probabilities(self.values, "estimated mastery")
        object.__setattr__(self, "values", MappingProxyType(dict(self.values)))


@dataclass(frozen=True)
class TrueWeakSet:
    concepts: frozenset[str]


@dataclass(frozen=True)
class EstimatedWeakSet:
    concepts: frozenset[str]


@dataclass(frozen=True)
class ObservedResponses:
    values: Mapping[str, tuple[bool, ...]]

    def __post_init__(self) -> None:
        if not self.values or any(not seq or any(type(x) is not bool for x in seq) for seq in self.values.values()):
            raise ContractError("observations must be binary, grouped by concept")
        object.__setattr__(self, "values", MappingProxyType({key: tuple(seq) for key, seq in self.values.items()}))


@dataclass(frozen=True)
class LearnerParameters:
    concept_learnability: Mapping[str, float]
    learner_rate: float

    def __post_init__(self) -> None:
        if not math.isfinite(self.learner_rate) or self.learner_rate <= 0:
            raise ContractError("invalid learner rate")
        if not self.concept_learnability or any(not math.isfinite(v) or v <= 0 for v in self.concept_learnability.values()):
            raise ContractError("invalid concept learnability")
        object.__setattr__(self, "concept_learnability", MappingProxyType(dict(self.concept_learnability)))


@dataclass(frozen=True)
class PolicyView:
    mastery: EstimatedMastery
    weak: EstimatedWeakSet
    decision_graph: "DecisionGraph"

    def __post_init__(self) -> None:
        if not isinstance(self.weak, EstimatedWeakSet) or not self.weak.concepts <= self.mastery.values.keys() or not self.weak.concepts <= self.decision_graph.nodes:
            raise ContractError("policy weak set outside mastery/decision graph")


@dataclass(frozen=True)
class FullPath:
    concepts: tuple[str, ...]


@dataclass(frozen=True)
class ExecutedPrefix:
    concepts: tuple[str, ...]
    requested_budget: int


@dataclass(frozen=True)
class PolicyDecision:
    policy: str
    full_path: FullPath
    executed_prefix: ExecutedPrefix


@dataclass(frozen=True)
class LearningTransition:
    studied_concept: str
    step: int
    before: LatentState
    after: LatentState
    disturbance_by_concept: Mapping[str, float]


@dataclass(frozen=True)
class OutcomeRecord:
    cell_id: str
    graph_draw_id: int
    replication_id: int
    learner_id: int
    policy: str
    budget: int
    primary: float | None
    primary_reason: str | None
    actual_actions: int
    true_weak_count: int
    estimated_weak_count: int
    condition_factors: tuple[str, str, str, int, str | None, str | None, float | None] | None = None


def validate_outcome_record(row: OutcomeRecord) -> None:
    counters = (row.graph_draw_id, row.replication_id, row.learner_id, row.budget,
                row.actual_actions, row.true_weak_count, row.estimated_weak_count)
    if any(not isinstance(value, Integral) or isinstance(value, bool) for value in counters):
        raise ContractError("outcome identifiers and counters must be integers")
    if min(row.graph_draw_id, row.replication_id, row.learner_id, row.budget) < 1:
        raise ContractError("outcome identifiers and budget must be positive")
    if not 0 <= row.true_weak_count <= 28 or not 0 <= row.estimated_weak_count <= 28:
        raise ContractError("weak-set counts must be within the 28-concept domain")
    if row.actual_actions != min(row.budget, row.estimated_weak_count):
        raise ContractError("actual actions differ from frozen equal-cap prefix")
    if row.true_weak_count == 0:
        if row.primary is not None or row.primary_reason != "EMPTY_BASELINE_TRUE_WEAK_SET":
            raise ContractError("empty baseline true-weak set requires missing primary and exact reason")
        return
    if row.primary_reason is not None or row.primary is None:
        raise ContractError("nonempty baseline true-weak set requires available primary")
    if not isinstance(row.primary, Real) or isinstance(row.primary, bool) or not math.isfinite(row.primary) or not -1 <= row.primary <= 1:
        raise ContractError("primary outcome must be finite and within [-1,1]")
    if row.actual_actions == 0 and row.primary != 0:
        raise ContractError("no-action primary outcome must be zero")


@dataclass(frozen=True)
class ReplicationRecord:
    cell_id: str
    graph_draw_id: int
    replication_id: int
    learner_count: int
    status: str


@dataclass(frozen=True)
class StatisticalContrast:
    hypothesis_id: str
    first_policy: str
    second_policy: str
    signed_effect: float | None
    inferential_unit: str
    status: str


@dataclass(frozen=True)
class FailureRecord:
    stage: str
    cell_id: str
    graph_draw_id: int | None
    replication_id: int | None
    row_id: str | None
    cause: str
    status: str
    partial_artifacts: tuple[str, ...] = ()
    reviewed_disposition: str | None = None


@dataclass(frozen=True)
class ProvenanceManifest:
    protocol_sha256: str
    graph_sha256: str
    implementation_version: str
    runtime: str
    dependency_versions: Mapping[str, str]
    study_graph_hashes: str = "NOT_AVAILABLE"
    study_output_hashes: str = "NOT_AVAILABLE"


from .graph import DecisionGraph  # noqa: E402
