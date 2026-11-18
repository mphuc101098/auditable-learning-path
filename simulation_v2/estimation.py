"""Fixed BKT: predict, condition on observation, then learn."""

from __future__ import annotations

from dataclasses import dataclass

from .contracts import EstimatedMastery, EstimatedWeakSet, ObservedResponses


@dataclass(frozen=True)
class BKT:
    l0: float = .30
    learn: float = .09
    guess: float = .20
    slip: float = .10

    def __post_init__(self) -> None:
        if not all(0 < x < 1 for x in (self.l0, self.learn, self.guess, self.slip)) or self.guess + self.slip >= 1:
            raise ValueError("invalid BKT parameters")


def bkt_trace(observations: tuple[bool, ...], params: BKT = BKT()) -> tuple[tuple[float, ...], float]:
    prior = params.l0
    predictions = []
    for response in observations:
        prediction = prior * (1 - params.slip) + (1 - prior) * params.guess
        predictions.append(prediction)
        posterior = (
            prior * (1 - params.slip) / prediction
            if response else prior * params.slip / (1 - prediction)
        )
        prior = posterior + (1 - posterior) * params.learn
    return tuple(predictions), prior


def estimate(responses: ObservedResponses, params: BKT = BKT()) -> EstimatedMastery:
    return EstimatedMastery({concept: bkt_trace(seq, params)[1] for concept, seq in responses.values.items()})


def estimated_weak(mastery: EstimatedMastery, threshold: float = .5) -> EstimatedWeakSet:
    return EstimatedWeakSet(frozenset(c for c, value in mastery.values.items() if value < threshold))
