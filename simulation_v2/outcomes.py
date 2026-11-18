"""Outcome calculation and structural diagnostics, isolated from policy choice."""

from __future__ import annotations

from dataclasses import dataclass

from .contracts import ContractError, ExecutedPrefix, FullPath, LatentState
from .graph import Graph
from .learner import true_weak


@dataclass(frozen=True)
class Outcome:
    primary: float | None
    primary_reason: str | None
    final_true_weak_mastery: float | None
    threshold_crossings: int
    threshold_crossing_fraction: float | None
    all_concept_gain: float
    gain_per_action: float | None
    harmful_primary: bool | None
    true_weak_count: int
    actual_actions: int


@dataclass(frozen=True)
class PathDiagnostics:
    direct_violations: int
    transitive_violations: int
    direct_evaluable_pairs: int
    transitive_evaluable_pairs: int
    missing_prerequisite_pairs: int


def evaluate(before: LatentState, after: LatentState, actions: ExecutedPrefix, threshold: float = .5) -> Outcome:
    if set(before.values) != set(after.values):
        raise ContractError("state dimensions differ")
    baseline_weak = true_weak(before, threshold).concepts
    differences = {c: after.values[c] - before.values[c] for c in before.values}
    total = sum(differences.values())
    count = len(baseline_weak)
    primary = sum(differences[c] for c in baseline_weak) / count if count else None
    if not actions.concepts and count and any(differences.values()):
        raise ContractError("no-action outcome changed state")
    crossings = sum(after.values[c] >= threshold for c in baseline_weak)
    return Outcome(
        primary=primary, primary_reason=None if count else "EMPTY_BASELINE_TRUE_WEAK_SET",
        final_true_weak_mastery=(sum(after.values[c] for c in baseline_weak) / count if count else None),
        threshold_crossings=crossings,
        threshold_crossing_fraction=crossings / count if count else None,
        all_concept_gain=total / len(before.values),
        gain_per_action=total / len(actions.concepts) if actions.concepts else None,
        harmful_primary=primary < 0 if primary is not None else None,
        true_weak_count=count, actual_actions=len(actions.concepts),
    )


def path_diagnostics(path: FullPath | ExecutedPrefix, graph: Graph) -> PathDiagnostics:
    concepts = path.concepts
    if len(concepts) != len(set(concepts)) or not set(concepts) <= graph.nodes:
        raise ContractError("invalid path for diagnostics")
    pos = {c: i for i, c in enumerate(concepts)}
    direct = [(p, c) for c in concepts for p in graph.parents(c)]
    transitive = [(p, c) for c in concepts for p in graph.ancestors(c)]
    direct_present = [(p, c) for p, c in direct if p in pos]
    transitive_present = [(p, c) for p, c in transitive if p in pos]
    return PathDiagnostics(
        direct_violations=sum(pos[p] > pos[c] for p, c in direct_present),
        transitive_violations=sum(pos[p] > pos[c] for p, c in transitive_present),
        direct_evaluable_pairs=len(direct_present),
        transitive_evaluable_pairs=len(transitive_present),
        missing_prerequisite_pairs=len(transitive) - len(transitive_present),
    )
