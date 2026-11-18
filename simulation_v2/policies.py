"""Seven frozen weak-set-only policies; no latent/environment inputs."""

from __future__ import annotations

from .contracts import ContractError, ExecutedPrefix, FullPath, PolicyView
from .rng import Streams


POLICIES = ("RANDOM", "B1", "B3", "P", "G-M", "G-R", "G-PDS")


def pds(concept: str, view: PolicyView) -> float:
    parents = view.decision_graph.parents(concept)
    return sum(1 - view.mastery.values[p] for p in parents) / len(parents) if parents else 0.0


def priority(concept: str, view: PolicyView) -> float:
    return (1 - view.mastery.values[concept]) + .35 * pds(concept, view)


def full_path(policy: str, view: PolicyView, streams: Streams | None = None, key: tuple[object, ...] = ()) -> FullPath:
    if policy not in POLICIES:
        raise ContractError("unknown policy")
    remaining = set(view.weak.concepts)
    path: list[str] = []
    if policy == "B1":
        return FullPath(tuple(sorted(remaining, key=lambda c: (view.mastery.values[c], c))))
    if policy == "RANDOM":
        if streams is None:
            raise ContractError("random policy requires a stream")
        candidates = sorted(remaining)
        streams.generator("policy_random", "RANDOM", *key).shuffle(candidates)
        return FullPath(tuple(candidates))
    while remaining:
        eligible = sorted(c for c in remaining if not (view.decision_graph.ancestors(c) & remaining))
        if not eligible:
            raise ContractError("cycle in weak-set induced graph")
        if policy == "B3":
            chosen = eligible[0]
        elif policy == "P":
            chosen = min(eligible, key=lambda c: (-priority(c, view), c))
        elif policy == "G-M":
            chosen = min(eligible, key=lambda c: (-(1 - view.mastery.values[c]), c))
        elif policy == "G-PDS":
            chosen = min(eligible, key=lambda c: (-pds(c, view), c))
        else:
            if streams is None:
                raise ContractError("random policy requires a stream")
            chosen = eligible[int(streams.generator("policy_random", "G-R", *key, len(path)).integers(len(eligible)))]
        path.append(chosen)
        remaining.remove(chosen)
    if set(path) != view.weak.concepts or len(path) != len(view.weak.concepts):
        raise ContractError("path membership invariant failed")
    positions = {concept: index for index, concept in enumerate(path)}
    if any(
        positions[ancestor] > positions[concept]
        for concept in path
        for ancestor in view.decision_graph.ancestors(concept) & view.weak.concepts
    ):
        raise ContractError("transitive prerequisite order violated")
    return FullPath(tuple(path))


def prefix(path: FullPath, budget: int) -> ExecutedPrefix:
    if budget not in (5, 10):
        raise ContractError("budget must be 5 or 10")
    if len(path.concepts) != len(set(path.concepts)):
        raise ContractError("duplicate path concept")
    return ExecutedPrefix(path.concepts[:min(budget, len(path.concepts))], budget)
