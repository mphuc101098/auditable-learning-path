"""Parameterized PDS path for a separately versioned extension study."""

from __future__ import annotations

import math

from simulation_v2.contracts import ContractError, FullPath, PolicyView
from simulation_v2.policies import pds


def weighted_path(view: PolicyView, alpha: float) -> FullPath:
    if not isinstance(alpha, (int, float)) or isinstance(alpha, bool) or not math.isfinite(alpha) or alpha < 0:
        raise ContractError("PDS weight must be a finite nonnegative number")
    remaining = set(view.weak.concepts)
    path: list[str] = []
    while remaining:
        eligible = sorted(c for c in remaining if not (view.decision_graph.ancestors(c) & remaining))
        if not eligible:
            raise ContractError("cycle in weak-set induced graph")
        selected = min(
            eligible,
            key=lambda c: (-(1 - view.mastery.values[c] + alpha * pds(c, view)), c),
        )
        path.append(selected)
        remaining.remove(selected)
    if len(path) != len(view.weak.concepts) or set(path) != view.weak.concepts:
        raise ContractError("weak-set membership invariant failed")
    positions = {concept: index for index, concept in enumerate(path)}
    if any(positions[ancestor] > positions[concept]
           for concept in path
           for ancestor in view.decision_graph.ancestors(concept) & view.weak.concepts):
        raise ContractError("transitive prerequisite order violated")
    return FullPath(tuple(path))
