"""Pure, deterministic RQ2 baseline methods and path metrics."""

from __future__ import annotations

import math
import random
from collections import defaultdict
from dataclasses import dataclass
from typing import Iterable, Mapping, Sequence


MAX_CONCEPT_PATH_LENGTH = 28


@dataclass(frozen=True)
class HardGraph:
    concepts: frozenset[str]
    prerequisites: Mapping[str, frozenset[str]]

    @classmethod
    def from_relations(
        cls,
        *,
        concepts: Iterable[str],
        relations: Iterable[tuple[str, str, str]],
    ) -> "HardGraph":
        concept_set = frozenset(str(item) for item in concepts)
        prerequisites: dict[str, set[str]] = defaultdict(set)
        for source, target, relation in relations:
            source_id, target_id = str(source), str(target)
            if source_id not in concept_set or target_id not in concept_set:
                raise ValueError(f"relation endpoint is outside concept catalog: {source_id}->{target_id}")
            if relation == "prerequisite":
                prerequisites[target_id].add(source_id)
        frozen = {
            concept: frozenset(prerequisites.get(concept, set()))
            for concept in concept_set
        }
        graph = cls(concepts=concept_set, prerequisites=frozen)
        _topological_order(concept_set, graph, {})
        return graph

    def ancestors(self, concept: str) -> frozenset[str]:
        found: set[str] = set()
        stack = list(self.prerequisites.get(concept, frozenset()))
        while stack:
            current = stack.pop()
            if current in found:
                continue
            found.add(current)
            stack.extend(self.prerequisites.get(current, frozenset()))
        return frozenset(found)


def priority_score(
    concept: str,
    mastery: Mapping[str, float],
    graph: HardGraph,
    *,
    weight: float = 0.35,
) -> float:
    value = _mastery(mastery, concept)
    direct = graph.prerequisites.get(concept, frozenset())
    prerequisite_deficiency = (
        sum(1.0 - _mastery(mastery, item) for item in direct) / len(direct)
        if direct
        else 0.0
    )
    return (1.0 - value) + float(weight) * prerequisite_deficiency


def mastery_only_path(weak: Iterable[str], mastery: Mapping[str, float]) -> list[str]:
    return _enforce_path_limit(
        sorted(_validate_subset(weak, set(mastery)), key=lambda item: (_mastery(mastery, item), item))
    )


def random_weak_path(weak: Iterable[str], *, seed: int) -> list[str]:
    ordered = sorted(str(item) for item in weak)
    random.Random(seed).shuffle(ordered)
    return _enforce_path_limit(ordered)


def graph_only_path(weak: Iterable[str], graph: HardGraph) -> list[str]:
    targets = _validate_subset(weak, graph.concepts)
    expanded = set(targets)
    for concept in targets:
        expanded.update(graph.ancestors(concept))
    return _enforce_path_limit(_topological_order(expanded, graph, {}))


def kt_graph_path(weak: Iterable[str], graph: HardGraph) -> list[str]:
    targets = _validate_subset(weak, graph.concepts)
    return _enforce_path_limit(_topological_order(targets, graph, {}))


def proposed_path(
    weak: Iterable[str],
    mastery: Mapping[str, float],
    graph: HardGraph,
    *,
    weight: float = 0.35,
) -> list[str]:
    targets = _validate_subset(weak, graph.concepts)
    priority = {
        concept: priority_score(concept, mastery, graph, weight=weight)
        for concept in targets
    }
    return _enforce_path_limit(_topological_order(targets, graph, priority))


def root_gaps(weak: Iterable[str], graph: HardGraph) -> frozenset[str]:
    targets = _validate_subset(weak, graph.concepts)
    return frozenset(
        concept for concept in targets if not (graph.ancestors(concept) & targets)
    )


def concept_path_metrics(
    *,
    path: Sequence[str],
    weak: Iterable[str],
    root_gaps: Iterable[str],
    mastery: Mapping[str, float],
    graph: HardGraph,
    instructional_action_count: int,
    method: str | None = None,
    traceability_records: Sequence[Mapping[str, object]] | None = None,
) -> dict[str, float | int | None]:
    sequence = [str(item) for item in path]
    if len(sequence) != len(set(sequence)):
        raise ValueError("concept path contains duplicate concepts")
    _validate_subset(sequence, graph.concepts)
    _enforce_path_limit(sequence)
    weak_set = set(str(item) for item in weak)
    roots = set(str(item) for item in root_gaps)
    positions = {concept: index for index, concept in enumerate(sequence)}
    top = sequence[: min(5, len(sequence))]

    required_pairs = {
        (prerequisite, concept)
        for concept in sequence
        for prerequisite in graph.ancestors(concept)
    }
    present_pairs = [pair for pair in required_pairs if pair[0] in positions]
    violations = sum(positions[source] > positions[target] for source, target in present_pairs)
    need_alignment = (
        sum(1.0 - _mastery(mastery, concept) for concept in top) / len(top)
        if top
        else None
    )
    root_coverage = len(roots & set(top)) / len(roots) if roots else None
    added = set(sequence) - weak_set

    return {
        "need_alignment_at_5": need_alignment,
        "expansion_ratio": len(sequence) / len(weak_set) if weak_set else None,
        "root_gap_coverage_at_5": root_coverage,
        "concept_path_length": len(sequence),
        "instructional_action_count": int(instructional_action_count),
        "prerequisite_concepts_added": len(added),
        "non_weak_path_percentage": len(added) / len(sequence) if sequence else None,
        "prerequisite_violation_rate": violations / len(present_pairs) if present_pairs else 0.0,
        "prerequisite_evaluable_pairs": len(present_pairs),
        "prerequisite_required_pairs": len(required_pairs),
        "prerequisite_coverage": (
            len(present_pairs) / len(required_pairs) if required_pairs else None
        ),
        "traceability_coverage": (
            traceability_coverage(traceability_records, method=method)
            if traceability_records is not None and method is not None
            else None
        ),
    }


def traceability_coverage(
    recommendations: Sequence[Mapping[str, object]],
    *,
    method: str,
) -> float | None:
    """Return the proportion of recommendations with the required evidence chain."""

    if not recommendations:
        return None
    normalized = method.upper()
    common = {"sourceInteractions", "mappingVersion", "mastery", "state", "action"}
    required = set(common)
    if normalized in {"B2", "B3", "PROPOSED"}:
        required.add("graphRationale")
    if normalized == "PROPOSED":
        required.add("priorityRationale")

    complete = 0
    for record in recommendations:
        if all(_trace_value_present(record.get(field)) for field in required):
            complete += 1
    return complete / len(recommendations)


def validate_path_semantics(
    *,
    method: str,
    path: Sequence[str],
    weak: Iterable[str],
    graph: HardGraph,
) -> dict[str, bool | int]:
    """Validate the protocol-specific set and ordering invariants for one path."""

    normalized = method.upper()
    if normalized not in {"B0", "B1", "B2", "B3", "PROPOSED"}:
        raise ValueError(f"unknown RQ2 method: {method}")
    sequence = [str(item) for item in path]
    if len(sequence) != len(set(sequence)):
        raise ValueError("concept path contains duplicate concepts")
    _validate_subset(sequence, graph.concepts)
    _enforce_path_limit(sequence)
    weak_set = _validate_subset(weak, graph.concepts)
    path_set = set(sequence)
    if normalized in {"B0", "B1", "B3", "PROPOSED"} and path_set != weak_set:
        raise ValueError(f"{normalized} path must equal the weak concept set")
    if normalized == "B2":
        expected = set(weak_set)
        for concept in weak_set:
            expected.update(graph.ancestors(concept))
        if path_set != expected:
            raise ValueError("B2 path must equal weak concepts plus full prerequisite closure")
    positions = {concept: index for index, concept in enumerate(sequence)}
    if normalized in {"B2", "B3", "PROPOSED"}:
        for concept in sequence:
            for prerequisite in graph.ancestors(concept) & path_set:
                if positions[prerequisite] > positions[concept]:
                    raise ValueError(
                        f"{normalized} violates prerequisite order: {prerequisite}->{concept}"
                    )
    return {
        "unique": True,
        "withinMaximumLength": True,
        "setContractSatisfied": True,
        "hardOrderSatisfied": normalized not in {"B0", "B1"},
        "conceptPathLength": len(sequence),
    }


def _mastery(mastery: Mapping[str, float], concept: str) -> float:
    if concept not in mastery:
        raise ValueError(f"mastery is missing concept {concept}")
    value = float(mastery[concept])
    if not math.isfinite(value) or not 0.0 <= value <= 1.0:
        raise ValueError(f"mastery for {concept} is outside [0,1]")
    return value


def _validate_subset(values: Iterable[str], catalog: Iterable[str]) -> set[str]:
    result = {str(item) for item in values}
    missing = result - set(catalog)
    if missing:
        raise ValueError(f"unknown concepts: {sorted(missing)}")
    return result


def _enforce_path_limit(path: Sequence[str]) -> list[str]:
    if len(path) > MAX_CONCEPT_PATH_LENGTH:
        raise ValueError(
            f"concept path exceeds protocol maximum {MAX_CONCEPT_PATH_LENGTH}: {len(path)}"
        )
    return list(path)


def _trace_value_present(value: object) -> bool:
    if value is None:
        return False
    if isinstance(value, str):
        return bool(value.strip())
    if isinstance(value, Sequence) and not isinstance(value, str):
        return len(value) > 0
    return True


def _topological_order(
    concepts: Iterable[str],
    graph: HardGraph,
    priority: Mapping[str, float],
) -> list[str]:
    subset = set(str(item) for item in concepts)
    required_within_subset = {
        concept: set(graph.ancestors(concept)) & subset
        for concept in subset
    }
    in_degree = {
        concept: len(required_within_subset[concept])
        for concept in subset
    }
    downstream: dict[str, set[str]] = defaultdict(set)
    for concept in subset:
        for prerequisite in required_within_subset[concept]:
            downstream[prerequisite].add(concept)

    def key(concept: str) -> tuple[float, str]:
        return (-float(priority.get(concept, 0.0)), concept)

    queue = sorted((item for item, degree in in_degree.items() if degree == 0), key=key)
    ordered: list[str] = []
    while queue:
        concept = queue.pop(0)
        ordered.append(concept)
        for child in sorted(downstream.get(concept, set())):
            in_degree[child] -= 1
            if in_degree[child] == 0:
                queue.append(child)
        queue.sort(key=key)
    if len(ordered) != len(subset):
        raise ValueError("hard prerequisite graph contains a cycle")
    return ordered
