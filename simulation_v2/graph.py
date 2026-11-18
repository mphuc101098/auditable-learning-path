"""Decision/environment graph separation and outcome-blind toy-compatible edits."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

from .rng import Streams, canonical_bytes


Edge = tuple[str, str]


class GraphError(ValueError):
    pass


@dataclass(frozen=True)
class Graph:
    nodes: frozenset[str]
    edges: frozenset[Edge]

    def __post_init__(self) -> None:
        if not self.nodes or any(a not in self.nodes or b not in self.nodes or a == b for a, b in self.edges):
            raise GraphError("invalid graph nodes/edges")
        self.topological_order()

    def parents(self, node: str) -> frozenset[str]:
        return frozenset(a for a, b in self.edges if b == node)

    def children(self, node: str) -> frozenset[str]:
        return frozenset(b for a, b in self.edges if a == node)

    def ancestors(self, node: str) -> frozenset[str]:
        seen: set[str] = set()
        todo = list(self.parents(node))
        while todo:
            parent = todo.pop()
            if parent not in seen:
                seen.add(parent)
                todo.extend(self.parents(parent))
        return frozenset(seen)

    def reachability(self) -> frozenset[Edge]:
        return frozenset((a, b) for b in self.nodes for a in self.ancestors(b))

    def topological_order(self) -> tuple[str, ...]:
        remaining = set(self.nodes)
        result: list[str] = []
        while remaining:
            eligible = sorted(n for n in remaining if not (self.parents(n) & remaining))
            if not eligible:
                raise GraphError("cycle in directed graph")
            chosen = eligible[0]
            result.append(chosen)
            remaining.remove(chosen)
        return tuple(result)

    def hash(self) -> str:
        return hashlib.sha256(canonical_bytes({"nodes": sorted(self.nodes), "edges": sorted(self.edges)})).hexdigest()


@dataclass(frozen=True)
class DecisionGraph(Graph):
    """Graph visible to policies."""


@dataclass(frozen=True)
class EnvironmentGraph(Graph):
    """Artificial causal graph visible only to transitions."""


def load_decision_graph(path: Path, expected_file_sha256: str) -> DecisionGraph:
    """Read a locked source; exclude supports from the hard-order graph."""
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected_file_sha256.lower():
        raise GraphError("decision graph source checksum mismatch")
    data = json.loads(raw)
    concepts = frozenset(item["conceptId"] for item in data["nodes"])
    hard = frozenset(
        (item["from"], item["to"])
        for item in data["edges"]
        if item["relation"] == "prerequisite" and item["hard_constraint"] is True
    )
    supports = [item for item in data["edges"] if item["relation"] == "supports"]
    if len(concepts) != 28 or len(hard) != 29 or len(supports) != 5 or len(data["edges"]) != 34:
        raise GraphError("locked graph shape changed")
    if any(item["validation"]["status"] != "pending_review" for item in data["edges"]):
        raise GraphError("D03 status changed")
    return DecisionGraph(concepts, hard)


@dataclass(frozen=True)
class EditLog:
    operation: str
    edge: Edge
    accepted: bool
    reason: str


@dataclass(frozen=True)
class TransformationRecord:
    treatment: str
    draw_index: int
    source_hash: str
    derived_hash: str
    seed: int
    operations: tuple[EditLog, ...]
    duplicate_of: int | None = None


TREATMENT_OPERATIONS: dict[str, tuple[str, ...]] = {
    "EXACT": (),
    "MISSING6": ("delete",) * 6,
    "EXTRA6": ("add",) * 6,
    "REVERSE6": ("reverse",) * 6,
    "PARTIAL_LOW3": ("delete", "add", "reverse"),
    "PARTIAL_HIGH9": ("delete",) * 3 + ("add",) * 3 + ("reverse",) * 3,
}


def _attempt(graph: Graph, operation: str, edge: Edge, history: tuple[EditLog, ...]) -> tuple[Graph | None, str]:
    a, b = edge
    if a == b:
        return None, "self_loop"
    undo = {
        "add": ("delete", edge),
        "delete": ("add", edge),
        "reverse": ("reverse", (b, a)),
    }
    if any(x.accepted and (x.operation, x.edge) == undo[operation] for x in history):
        return None, "undo_previous_edit"
    edges = set(graph.edges)
    if operation == "delete":
        if edge not in edges:
            return None, "edge_absent"
        edges.remove(edge)
    elif operation == "add":
        if edge in edges:
            return None, "edge_present"
        edges.add(edge)
    elif operation == "reverse":
        if edge not in edges or (b, a) in edges:
            return None, "not_reversible"
        edges.remove(edge)
        edges.add((b, a))
    else:
        raise GraphError("unknown operation")
    try:
        result = EnvironmentGraph(graph.nodes, frozenset(edges))
    except GraphError:
        return None, "cycle_or_invalid"
    if operation == "reverse" and result.reachability() == graph.reachability():
        return None, "reachability_unchanged"
    return result, "accepted"


def transform(
    source: DecisionGraph, treatment: str, draw_index: int, streams: Streams,
    operations: tuple[str, ...] | None = None,
) -> tuple[EnvironmentGraph, TransformationRecord]:
    if treatment not in TREATMENT_OPERATIONS and operations is None:
        raise GraphError("unknown treatment")
    requested = TREATMENT_OPERATIONS[treatment] if operations is None else operations
    if draw_index < 1:
        raise GraphError("draw_index must be positive")
    seed = streams.child_seed("graph_transform", treatment, draw_index)
    rng = streams.generator("graph_transform", treatment, draw_index)
    current = EnvironmentGraph(source.nodes, source.edges)
    log: list[EditLog] = []
    for operation in requested:
        if operation in ("delete", "reverse"):
            candidates = sorted(current.edges)
        elif operation == "add":
            candidates = sorted((a, b) for a in current.nodes for b in current.nodes if a != b and (a, b) not in current.edges)
        else:
            raise GraphError("unknown operation")
        if not candidates:
            raise GraphError(f"infeasible {treatment}: no candidates for {operation}")
        accepted = False
        for idx in rng.permutation(len(candidates)):
            candidate = candidates[int(idx)]
            replacement, reason = _attempt(current, operation, candidate, tuple(log))
            log.append(EditLog(operation, candidate, replacement is not None, reason))
            if replacement is not None:
                current = EnvironmentGraph(replacement.nodes, replacement.edges)
                accepted = True
                break
        if not accepted:
            raise GraphError(f"infeasible {treatment}: {operation}")
    return current, TransformationRecord(treatment, draw_index, source.hash(), current.hash(), seed, tuple(log))


def retain_duplicate_draws(records: Iterable[TransformationRecord]) -> tuple[TransformationRecord, ...]:
    """Annotate repeated hashes but never discard independently seeded draws."""
    from dataclasses import replace
    first: dict[str, int] = {}
    result = []
    for record in records:
        duplicate = first.get(record.derived_hash)
        result.append(replace(record, duplicate_of=duplicate))
        first.setdefault(record.derived_hash, record.draw_index)
    return tuple(result)
