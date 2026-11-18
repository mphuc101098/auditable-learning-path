"""Separate read-only Graph audit using reconstructed edits, not transform()."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np


ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / "research_audit" / "phase_02c_gate_p"
SOURCE = ROOT / "final_research" / "rq2" / "adjudicated" / "knowledge_graph_adjudicated.json"
SOURCE_SHA = "baa46bb6dd54ac09a28dd5ea82d4745da86167a8433969bcc6d53b3a371b7769"
RNG_VERSION = "sha256-json-v1+numpy-PCG64"
OPERATIONS = {
    "MISSING6": ("delete",) * 6,
    "EXTRA6": ("add",) * 6,
    "REVERSE6": ("reverse",) * 6,
    "PARTIAL_LOW3": ("delete", "add", "reverse"),
    "PARTIAL_HIGH9": ("delete",) * 3 + ("add",) * 3 + ("reverse",) * 3,
}


def canonical(value: object) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode("utf-8")


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def closure(nodes: set[str], edges: set[tuple[str, str]]) -> set[tuple[str, str]] | None:
    children = {node: set() for node in nodes}
    for a, b in edges:
        if a not in nodes or b not in nodes or a == b:
            return None
        children[a].add(b)
    result = set()
    for root in nodes:
        seen = set()
        pending = list(children[root])
        while pending:
            node = pending.pop()
            if node == root:
                return None
            if node not in seen:
                seen.add(node)
                pending.extend(children[node])
        result.update((root, node) for node in seen)
    return result


def child_seed(treatment: str, index: int) -> int:
    payload = {"version": RNG_VERSION, "master_seed": 20261014,
               "domain": "graph_transform", "key": [treatment, index]}
    return int.from_bytes(hashlib.sha256(canonical(payload)).digest()[:16], "big")


def graph_hash(nodes: set[str], edges: set[tuple[str, str]]) -> str:
    return digest(canonical({"nodes": sorted(nodes), "edges": [list(e) for e in sorted(edges)]}))


def attempt(nodes: set[str], edges: set[tuple[str, str]], operation: str,
            edge: tuple[str, str], accepted: list[tuple[str, tuple[str, str]]]) -> tuple[set[tuple[str, str]] | None, str]:
    a, b = edge
    if a == b:
        return None, "self_loop"
    inverse = {"add": ("delete", edge), "delete": ("add", edge),
               "reverse": ("reverse", (b, a))}[operation]
    if inverse in accepted:
        return None, "undo_previous_edit"
    updated = set(edges)
    if operation == "delete":
        if edge not in updated:
            return None, "edge_absent"
        updated.remove(edge)
    elif operation == "add":
        if edge in updated:
            return None, "edge_present"
        updated.add(edge)
    else:
        if edge not in updated or (b, a) in updated:
            return None, "not_reversible"
        updated.remove(edge)
        updated.add((b, a))
    new_closure = closure(nodes, updated)
    if new_closure is None:
        return None, "cycle_or_invalid"
    if operation == "reverse" and new_closure == closure(nodes, edges):
        return None, "reachability_unchanged"
    return updated, "accepted"


def audit(root: Path = ARCHIVE) -> dict[str, object]:
    assert digest(SOURCE.read_bytes()) == SOURCE_SHA
    raw_source = json.loads(SOURCE.read_bytes())
    nodes = {n["conceptId"] for n in raw_source["nodes"]}
    source_edges = {(e["from"], e["to"]) for e in raw_source["edges"]
                    if e["relation"] == "prerequisite" and e["hard_constraint"] is True}
    assert len(nodes) == 28 and len(source_edges) == 29
    assert sum(e["relation"] == "supports" for e in raw_source["edges"]) == 5
    assert all(e["validation"]["status"] == "pending_review" for e in raw_source["edges"])
    source_closure = closure(nodes, source_edges)
    assert source_closure is not None
    binding = json.loads((root / "binding.json").read_bytes())
    binding_sha = digest(canonical(binding))
    assert binding["master_seed"] == 20261014 and binding["source_file_sha256"] == SOURCE_SHA
    expected_ids = [f"{t}-{i:02}" for t in OPERATIONS for i in range(1, 21)]
    assert set(binding["expected_ids"]) == set(expected_ids) and len(binding["expected_ids"]) == 100
    archived_hashes = {}
    provenance_index = json.loads((root / "checksums" / "graph_provenance.json").read_bytes())
    assert provenance_index["records"] == 100
    duplicates = {}
    rejected_total = 0
    for treatment, sequence in OPERATIONS.items():
        first_hash = {}
        for index in range(1, 21):
            record_id = f"{treatment}-{index:02}"
            path = root / "graph_variants" / f"{record_id}.json"
            wrapper_bytes = path.read_bytes()
            wrapper = json.loads(wrapper_bytes)
            payload = wrapper["payload"]
            assert wrapper["record_id"] == payload["record_id"] == record_id
            assert wrapper["binding_sha256"] == binding_sha
            assert wrapper["payload_sha256"] == digest(canonical(payload))
            archived_hashes[record_id] = digest(wrapper_bytes)
            seed = child_seed(treatment, index)
            assert payload["master_seed"] == 20261014 and payload["child_seed"] == seed
            assert payload["treatment"] == treatment and payload["draw_index"] == index
            assert payload["source_file_sha256"] == SOURCE_SHA
            assert payload["source_graph_hash"] == graph_hash(nodes, source_edges)
            rng = np.random.Generator(np.random.PCG64(seed))
            current = set(source_edges)
            accepted: list[tuple[str, tuple[str, str]]] = []
            log_position = 0
            for operation in sequence:
                candidates = (sorted(current) if operation in ("delete", "reverse") else
                              sorted((a, b) for a in nodes for b in nodes if a != b and (a, b) not in current))
                step_accepted = False
                for candidate_index in rng.permutation(len(candidates)):
                    edge = candidates[int(candidate_index)]
                    replacement, reason = attempt(nodes, current, operation, edge, accepted)
                    assert log_position < len(payload["operations"])
                    logged = payload["operations"][log_position]
                    assert logged == {"operation": operation, "edge": list(edge),
                                      "accepted": replacement is not None, "reason": reason}
                    log_position += 1
                    if replacement is not None:
                        current = replacement
                        accepted.append((operation, edge))
                        step_accepted = True
                        break
                    rejected_total += 1
                assert step_accepted
            assert log_position == len(payload["operations"])
            assert payload["accepted_sequence"] == list(sequence)
            assert payload["accepted_count"] == len(sequence)
            assert payload["rejected_count"] == log_position - len(sequence)
            assert payload["nodes"] == sorted(nodes)
            assert payload["edges"] == [list(edge) for edge in sorted(current)]
            assert payload["edge_count"] == len(current)
            assert payload["derived_graph_hash"] == graph_hash(nodes, current)
            current_closure = closure(nodes, current)
            assert current_closure is not None and payload["dag_validated"] is True
            assert payload["direct_added"] == [list(edge) for edge in sorted(current - source_edges)]
            assert payload["direct_removed"] == [list(edge) for edge in sorted(source_edges - current)]
            assert payload["reachability_added"] == len(current_closure - source_closure)
            assert payload["reachability_removed"] == len(source_closure - current_closure)
            assert payload["duplicate_of"] == first_hash.get(payload["derived_graph_hash"])
            first_hash.setdefault(payload["derived_graph_hash"], index)
            log = json.loads((root / "graph_operation_logs" / f"{record_id}.json").read_bytes())
            assert log["record_id"] == record_id and log["operations"] == payload["operations"]
            assert log["record_payload_sha256"] == digest(canonical(payload))
            provenance_path = root / "graph_provenance" / f"{record_id}.json"
            provenance = json.loads(provenance_path.read_bytes())
            assert provenance_index["provenance_sha256"][record_id] == digest(provenance_path.read_bytes())
            assert provenance["record_sha256"] == archived_hashes[record_id]
            assert provenance["frozen_protocol_sha256"] == binding["frozen_protocol_sha256"]
            assert provenance["gate_v_manifest_sha256"] == binding["gate_v_manifest_sha256"]
            assert provenance["scientific_source_sha256"] == binding["scientific_source_sha256"]
            assert provenance["child_seed"] == seed and provenance["rng_engine"] == "PCG64"
        duplicates[treatment] = 20 - len(first_hash)
    assert not list((root / "failures").glob("*.json"))
    assert len(list((root / "graph_variants").glob("*.json"))) == 100
    assert len(list((root / "graph_operation_logs").glob("*.json"))) == 100
    assert len(list((root / "graph_provenance").glob("*.json"))) == 100
    marker = json.loads((root / "complete.json").read_bytes())
    assert marker["binding_sha256"] == binding_sha
    assert marker["record_sha256"] == archived_hashes and marker["status"] == "COMPLETE"
    return {"records_verified": len(archived_hashes), "operation_logs_verified": 100,
            "provenance_sidecars_verified": 100,
            "rejected_candidates_verified": rejected_total, "duplicate_draws_by_treatment": duplicates,
            "archive_complete": True, "scientific_execution": "NOT_EXECUTED"}


if __name__ == "__main__":
    print(json.dumps(audit(), sort_keys=True))
