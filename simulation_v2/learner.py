"""Callable latent-state and observation generators; no import-time draws."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Iterable

from .contracts import LatentState, LearnerParameters, ObservedResponses, TrueWeakSet
from .rng import Streams


def logistic(value: float) -> float:
    if not math.isfinite(value):
        raise ValueError("nonfinite logit")
    if value >= 0:
        result = 1 / (1 + math.exp(-value))
    else:
        e = math.exp(value)
        result = e / (1 + e)
    return min(math.nextafter(1.0, 0.0), max(math.nextafter(0.0, 1.0), result))


def logit(probability: float) -> float:
    if not math.isfinite(probability) or not 0 < probability < 1:
        raise ValueError("logit requires an interior probability")
    return math.log(probability) - math.log1p(-probability)


@dataclass(frozen=True)
class Baseline:
    latent: LatentState
    parameters: LearnerParameters


def draw_baseline(
    concepts: Iterable[str], streams: Streams, graph_index: int, replication: int,
    learner: int, rate_width: float = 0.20,
) -> Baseline:
    nodes = tuple(sorted(concepts))
    if not nodes or len(set(nodes)) != len(nodes) or not 0 <= rate_width < 1:
        raise ValueError("invalid baseline dimensions")
    ability = .7 * streams.normal("concept_and_learner", graph_index, replication, learner, "ability")
    rate = 1 - rate_width + 2 * rate_width * streams.uniform(
        "concept_and_learner", graph_index, replication, learner, "rate"
    )
    latent: dict[str, float] = {}
    learnability: dict[str, float] = {}
    for concept in nodes:
        difficulty = .5 * streams.normal("concept_and_learner", graph_index, replication, concept, "difficulty")
        learnability[concept] = .8 + .4 * streams.uniform(
            "concept_and_learner", graph_index, replication, concept, "learnability"
        )
        deviation = .35 * streams.normal("concept_and_learner", graph_index, replication, learner, concept, "deviation")
        latent[concept] = logistic(ability - difficulty + deviation)
    return Baseline(LatentState(latent), LearnerParameters(learnability, rate))


def draw_observations(
    latent: LatentState, streams: Streams, graph_index: int, replication: int,
    learner: int, discrimination: float = 1.2, items_per_concept: int = 6,
) -> ObservedResponses:
    if not math.isfinite(discrimination) or discrimination <= 0 or items_per_concept <= 0:
        raise ValueError("invalid observation configuration")
    out: dict[str, tuple[bool, ...]] = {}
    for concept in sorted(latent.values):
        answers = []
        for item in range(items_per_concept):
            item_difficulty = .35 * streams.normal("item_difficulty", graph_index, replication, concept, item)
            p = logistic(discrimination * (logit(latent.values[concept]) - item_difficulty))
            u = streams.uniform("response_uniform", graph_index, replication, learner, concept, item)
            answers.append(u < p)
        out[concept] = tuple(answers)
    return ObservedResponses(out)


def true_weak(latent: LatentState, threshold: float = .5) -> TrueWeakSet:
    return TrueWeakSet(frozenset(c for c, value in latent.values.items() if value < threshold))
