"""Pre-specified Priority-weight sensitivity analysis for RQ2."""

from __future__ import annotations

from typing import Mapping, Sequence

from scipy.stats import spearmanr

from research_plan.final_experiments.rq2_methods import (
    HardGraph,
    concept_path_metrics,
    proposed_path,
    root_gaps,
)

SENSITIVITY_WEIGHTS = (0.0, 0.175, 0.35, 0.525, 0.70)
DEFAULT_PRIORITY_WEIGHT = 0.35


def run_priority_sensitivity(
    learners: Sequence[Mapping[str, object]],
    graph: HardGraph,
) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    for learner in learners:
        learner_id = str(learner.get("learnerId", "")).strip()
        mastery_raw = learner.get("mastery")
        if not learner_id or not isinstance(mastery_raw, Mapping):
            raise ValueError("learnerId and mastery are required")
        mastery = {str(key): float(value) for key, value in mastery_raw.items()}
        weak = _weak_concepts(learner)
        roots = root_gaps(weak, graph)
        default_path = proposed_path(weak, mastery, graph, weight=DEFAULT_PRIORITY_WEIGHT)
        for weight in SENSITIVITY_WEIGHTS:
            path = proposed_path(weak, mastery, graph, weight=weight)
            metrics = concept_path_metrics(
                path=path,
                weak=weak,
                root_gaps=roots,
                mastery=mastery,
                graph=graph,
                instructional_action_count=len(path),
            )
            rows.append(
                {
                    "learnerId": learner_id,
                    "weight": weight,
                    "referenceWeight": DEFAULT_PRIORITY_WEIGHT,
                    "path": path,
                    "spearman": _spearman_order(default_path, path),
                    "jaccard_at_5": _jaccard(default_path[:5], path[:5]),
                    "path_order_stability": _order_stability(default_path, path),
                    "concept_path_length": metrics["concept_path_length"],
                    "need_alignment_at_5": metrics["need_alignment_at_5"],
                    "prerequisite_coverage": metrics["prerequisite_coverage"],
                }
            )
    return rows


def _weak_concepts(learner: Mapping[str, object]) -> set[str]:
    explicit = learner.get("weakConcepts")
    if isinstance(explicit, Sequence) and not isinstance(explicit, str):
        return {str(value) for value in explicit}
    states = learner.get("states")
    if isinstance(states, Mapping):
        return {
            str(concept)
            for concept, state in states.items()
            if str(state).lower() in {"gap", "developing"}
        }
    raise ValueError("weakConcepts or states are required")


def _spearman_order(reference: Sequence[str], candidate: Sequence[str]) -> float | None:
    shared = sorted(set(reference) & set(candidate))
    if not shared:
        return None
    if len(shared) == 1:
        return 1.0
    ref_positions = {value: index for index, value in enumerate(reference)}
    candidate_positions = {value: index for index, value in enumerate(candidate)}
    value = spearmanr(
        [ref_positions[item] for item in shared],
        [candidate_positions[item] for item in shared],
    ).statistic
    return float(value)


def _jaccard(left: Sequence[str], right: Sequence[str]) -> float | None:
    union = set(left) | set(right)
    return len(set(left) & set(right)) / len(union) if union else None


def _order_stability(reference: Sequence[str], candidate: Sequence[str]) -> float:
    denominator = max(len(reference), len(candidate))
    return 1.0 - _levenshtein(reference, candidate) / denominator if denominator else 1.0


def _levenshtein(left: Sequence[str], right: Sequence[str]) -> int:
    previous = list(range(len(right) + 1))
    for left_index, left_value in enumerate(left, start=1):
        current = [left_index]
        for right_index, right_value in enumerate(right, start=1):
            current.append(
                min(
                    current[-1] + 1,
                    previous[right_index] + 1,
                    previous[right_index - 1] + (left_value != right_value),
                )
            )
        previous = current
    return previous[-1]
