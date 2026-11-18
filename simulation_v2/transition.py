"""Policy-blind artificial latent transitions from the Gate F equations."""

from __future__ import annotations

import math
from dataclasses import dataclass

from .contracts import ContractError, LatentState, LearnerParameters
from .graph import EnvironmentGraph
from .rng import Streams


FAMILIES = ("A0", "B_WEAK", "B_STRONG", "C_TRANSFER")


@dataclass(frozen=True)
class TransitionConfig:
    eta: float = .09
    noise_sd: float = .01
    gamma_weak: float = .25
    gamma_strong: float = 2.5
    c_floor: float = .25
    c_weight: float = .75
    c_tau: float = .15


def clip(value: float) -> float:
    if not math.isfinite(value):
        raise ContractError("nonfinite latent update")
    return min(1.0, max(0.0, value))


def readiness(state: LatentState, graph: EnvironmentGraph, concept: str) -> float:
    parents = graph.parents(concept)
    return sum(state.values[p] for p in parents) / len(parents) if parents else 1.0


def learning_coefficient(config: TransitionConfig, parameters: LearnerParameters, concept: str) -> float:
    k = config.eta * parameters.concept_learnability[concept] * parameters.learner_rate
    if not math.isfinite(k) or not 0 < k <= .2688 + 1e-12:
        raise ContractError("learning coefficient outside frozen grid bound")
    return k


def transition(
    state: LatentState, studied: str, graph: EnvironmentGraph | None,
    parameters: LearnerParameters, family: str, disturbances: dict[str, float],
    config: TransitionConfig = TransitionConfig(),
) -> LatentState:
    if family not in FAMILIES or studied not in state.values:
        raise ContractError("invalid family/studied concept")
    if set(state.values) != set(parameters.concept_learnability):
        raise ContractError("latent and learning parameter dimensions differ")
    if family != "A0" and (graph is None or graph.nodes != state.values.keys()):
        raise ContractError("environment graph dimensions differ")
    if not math.isfinite(config.noise_sd) or config.noise_sd < 0:
        raise ContractError("invalid transition noise")
    if studied not in disturbances or any(not math.isfinite(v) for v in disturbances.values()):
        raise ContractError("missing or nonfinite disturbance")
    before = state.values
    result = dict(before)
    k = learning_coefficient(config, parameters, studied)
    old = before[studied]
    if family == "A0":
        gain = k * (1 - old)
    elif family in ("B_WEAK", "B_STRONG"):
        assert graph is not None
        gamma = config.gamma_weak if family == "B_WEAK" else config.gamma_strong
        gain = k * readiness(state, graph, studied) ** gamma * (1 - old)
    else:
        assert graph is not None
        gain = k * (1 - old) ** 2 * (config.c_floor + config.c_weight * readiness(state, graph, studied))
    result[studied] = clip(old + gain + disturbances[studied])
    if family == "C_TRANSFER":
        assert graph is not None
        for child in sorted(graph.children(studied)):
            if child not in disturbances:
                raise ContractError("missing child disturbance")
            child_k = learning_coefficient(config, parameters, child)
            # Every child uses its pre-action state, not another child's update.
            result[child] = clip(before[child] + config.c_tau * child_k * result[studied] * (1 - before[child]) + disturbances[child])
    return LatentState(result)


def event_disturbances(
    streams: Streams, graph_index: int, replication: int, learner: int,
    step: int, studied: str, graph: EnvironmentGraph | None, family: str,
    noise_sd: float = .01,
) -> dict[str, float]:
    affected = [studied]
    if family == "C_TRANSFER":
        if graph is None:
            raise ContractError("C requires environment graph")
        affected.extend(sorted(graph.children(studied)))
    return {
        concept: noise_sd * streams.normal(
            "transition", graph_index, replication, learner, step, studied, concept
        )
        for concept in affected
    }
