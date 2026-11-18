"""Gate P graph-only preflight. This module cannot generate learners or outcomes."""

from __future__ import annotations

import argparse
import hashlib
import inspect
import json
import platform
import shutil
import sys
import zipfile
from pathlib import Path
from typing import Any

import numpy as np
import scipy

from .experiment import FROZEN_ROOT, execute_study, verify_frozen_snapshot
from .gate_p_archive import GatePArchiveError, GraphArchive, _write_once
from .graph import GraphError, TREATMENT_OPERATIONS, load_decision_graph, transform
from .rng import RNG_VERSION, Streams, canonical_bytes


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "research_audit" / "phase_02c_gate_p"
GRAPH_FILE = ROOT / "final_research" / "rq2" / "adjudicated" / "knowledge_graph_adjudicated.json"
GRAPH_SHA = "baa46bb6dd54ac09a28dd5ea82d4745da86167a8433969bcc6d53b3a371b7769"
REVIEW_SHA = "e65eb3eed6f43acb4009b2936c9257ad344ab9d11a4eee416739b82a364b40bf"
ZIP_SHA = "cca5c14b60530f4b6d24a9d5a7f999108cffc251d6cfb829e95ddced00369ee0"
MANIFEST_SHA = "17b3279381d0d61eb1306f049f4fff38bad29a14e13cbd4e6633c855752b2d08"
MASTER_SEED = 20261014
TREATMENTS = tuple(t for t in TREATMENT_OPERATIONS if t != "EXACT")
EXPECTED_IDS = tuple(f"{t}-{i:02}" for t in TREATMENTS for i in range(1, 21))


class GatePPreflightError(RuntimeError):
    pass


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def source_checks() -> dict[str, str]:
    reviewer = ROOT / "research_audit" / "independent_reviews" / "gate_v" / "GATE_V_FINAL_INDEPENDENT_VERIFICATION.md"
    if sha(reviewer) != REVIEW_SHA:
        raise GatePPreflightError("reviewer Markdown hash mismatch")
    reviewed_zip = ROOT / "Gate_V_Final_Verification.zip"
    if sha(reviewed_zip) != ZIP_SHA:
        raise GatePPreflightError("independently reviewed ZIP hash mismatch")
    manifest_path = ROOT / "research_audit" / "phase_02b_gate_v_remediation" / "07_UPDATED_IMPLEMENTATION_MANIFEST.json"
    if sha(manifest_path) != MANIFEST_SHA:
        raise GatePPreflightError("Gate V reviewed manifest hash mismatch")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    for item in manifest["sha256"]:
        if sha(ROOT / item["path"]) != item["sha256"]:
            raise GatePPreflightError(f"Gate V workspace file hash mismatch: {item['path']}")
    scientific_hashes: dict[str, str] = {}
    with zipfile.ZipFile(reviewed_zip) as package:
        for name in package.namelist():
            relative = name.replace("\\", "/")
            if not relative.startswith("simulation_v2/") or not (relative.endswith(".py") or relative.endswith("requirements.txt")):
                continue
            expected = hashlib.sha256(package.read(name)).hexdigest()
            if sha(ROOT / relative) != expected:
                raise GatePPreflightError(f"scientific source differs from reviewed ZIP: {relative}")
            scientific_hashes[relative] = expected
    if len(scientific_hashes) != 14 or verify_frozen_snapshot() != 39:
        raise GatePPreflightError("source/frozen inventory incomplete")
    if sha(GRAPH_FILE) != GRAPH_SHA or sha(FROZEN_ROOT / "source_snapshot" / GRAPH_FILE.name) != GRAPH_SHA:
        raise GatePPreflightError("original or frozen Graph file hash mismatch")
    source = load_decision_graph(GRAPH_FILE, GRAPH_SHA)
    if len(source.nodes) != 28 or len(source.edges) != 29 or len(source.topological_order()) != 28:
        raise GatePPreflightError("source Graph shape or DAG status changed")
    raw = json.loads(GRAPH_FILE.read_text(encoding="utf-8"))
    if sum(e["relation"] == "supports" for e in raw["edges"]) != 5 or any(e["validation"]["status"] != "pending_review" for e in raw["edges"]):
        raise GatePPreflightError("support edge count or D03 status changed")
    if "raise PermissionError" not in inspect.getsource(execute_study):
        raise GatePPreflightError("scientific execution guard is not active")
    return scientific_hashes


def runtime_checks() -> dict[str, Any]:
    if (sys.version_info.major, sys.version_info.minor, sys.version_info.micro) != (3, 12, 10):
        raise GatePPreflightError("Python version differs from declared pinned runtime")
    if (np.__version__, scipy.__version__) != ("2.4.6", "1.18.0"):
        raise GatePPreflightError("NumPy/SciPy differ from declared pinned runtime")
    if np.random.PCG64.__name__ != "PCG64":
        raise GatePPreflightError("NumPy RNG engine mismatch")
    if shutil.disk_usage(OUTPUT).free < 8 * 1024**3:
        raise GatePPreflightError("frozen 8 GiB free-disk threshold not met")
    return {"python": platform.python_version(), "numpy": np.__version__, "scipy": scipy.__version__,
            "platform": platform.platform(), "machine": platform.machine(), "python_executable": sys.executable,
            "rng_version": RNG_VERSION, "bit_generator": "PCG64",
            "free_bytes_at_preflight": shutil.disk_usage(OUTPUT).free}


def _closure(nodes: set[str], edges: set[tuple[str, str]]) -> set[tuple[str, str]]:
    children: dict[str, set[str]] = {node: set() for node in nodes}
    for a, b in edges:
        if a not in nodes or b not in nodes or a == b:
            raise GatePPreflightError("invalid independent graph edge")
        children[a].add(b)
    closure: set[tuple[str, str]] = set()
    for origin in nodes:
        seen: set[str] = set()
        todo = list(children[origin])
        while todo:
            node = todo.pop()
            if node == origin:
                raise GatePPreflightError("independent graph audit found cycle")
            if node not in seen:
                seen.add(node)
                todo.extend(children[node])
        closure.update((origin, node) for node in seen)
    return closure


def _payload(source: Any, graph: Any, record: Any, duplicate_of: int | None) -> dict[str, Any]:
    source_closure = _closure(set(source.nodes), set(source.edges))
    derived_closure = _closure(set(graph.nodes), set(graph.edges))
    accepted = [item.operation for item in record.operations if item.accepted]
    if tuple(accepted) != TREATMENT_OPERATIONS[record.treatment]:
        raise GatePPreflightError("accepted edit sequence differs from frozen treatment")
    if record.source_hash != source.hash() or record.derived_hash != graph.hash():
        raise GatePPreflightError("Graph hash mismatch before archive")
    return {
        "record_id": f"{record.treatment}-{record.draw_index:02}",
        "treatment": record.treatment, "draw_index": record.draw_index,
        "master_seed": MASTER_SEED, "child_seed": record.seed,
        "source_file_sha256": GRAPH_SHA, "source_graph_hash": source.hash(),
        "derived_graph_hash": graph.hash(), "nodes": sorted(graph.nodes),
        "edges": [list(edge) for edge in sorted(graph.edges)],
        "accepted_sequence": accepted,
        "operations": [{"operation": item.operation, "edge": list(item.edge),
                        "accepted": item.accepted, "reason": item.reason}
                       for item in record.operations],
        "accepted_count": sum(item.accepted for item in record.operations),
        "rejected_count": sum(not item.accepted for item in record.operations),
        "edge_count": len(graph.edges), "topological_order": list(graph.topological_order()),
        "direct_added": [list(edge) for edge in sorted(graph.edges - source.edges)],
        "direct_removed": [list(edge) for edge in sorted(source.edges - graph.edges)],
        "reachability_added": len(derived_closure - source_closure),
        "reachability_removed": len(source_closure - derived_closure),
        "duplicate_of": duplicate_of,
        "dag_validated": True, "support_edges_excluded_from_source": True,
        "validation_status": "GRAPH_ONLY_VALIDATED",
    }


def _archive_binding(scientific_hashes: dict[str, str], runtime: dict[str, Any]) -> dict[str, Any]:
    return {"expected_ids": list(EXPECTED_IDS), "master_seed": MASTER_SEED,
            "source_file_sha256": GRAPH_SHA, "frozen_protocol_sha256": sha(FROZEN_ROOT / "PROTOCOL_V2_FROZEN.md"),
            "gate_v_manifest_sha256": MANIFEST_SHA, "reviewer_sha256": REVIEW_SHA,
            "scientific_source_sha256": scientific_hashes,
            "gate_p_preflight_sha256": sha(Path(__file__)),
            "rng_version": RNG_VERSION, "bit_generator": "PCG64",
            "runtime_versions": {k: runtime[k] for k in ("python", "numpy", "scipy")}}


def _write_if_absent_or_equal(path: Path, payload: dict[str, Any]) -> None:
    desired = canonical_bytes(payload)
    if path.exists():
        if path.read_bytes() != desired:
            raise GatePPreflightError(f"existing operation log differs: {path.name}")
    else:
        _write_once(path, payload)


def run(mode: str, root: Path = OUTPUT) -> dict[str, Any]:
    scientific_hashes = source_checks()
    runtime = runtime_checks()
    source = load_decision_graph(GRAPH_FILE, GRAPH_SHA)
    streams = Streams(MASTER_SEED)
    archive = GraphArchive(root, _archive_binding(scientific_hashes, runtime))
    if any((root / "failures").glob("*.json")):
        raise GatePPreflightError("failed prescribed Graph draw exists; cannot replace its seed")
    log_root = root / "graph_operation_logs"
    log_root.mkdir(exist_ok=True)
    first_hash: dict[str, dict[str, int]] = {t: {} for t in TREATMENTS}
    for treatment in TREATMENTS:
        for draw_index in range(1, 21):
            record_id = f"{treatment}-{draw_index:02}"
            try:
                graph, record = transform(source, treatment, draw_index, streams)
            except GraphError as exc:
                if mode == "materialize":
                    archive.fail(record_id, str(exc))
                raise GatePPreflightError(f"infeasible prescribed Graph draw {record_id}: {exc}") from exc
            duplicate_of = first_hash[treatment].get(record.derived_hash)
            first_hash[treatment].setdefault(record.derived_hash, draw_index)
            expected = _payload(source, graph, record, duplicate_of)
            if mode == "materialize":
                if record_id not in archive.inspect():
                    archive.save(record_id, expected)
                if archive.load(record_id) != expected:
                    raise GatePPreflightError(f"restarted record differs from deterministic replay: {record_id}")
                _write_if_absent_or_equal(log_root / f"{record_id}.json",
                                          {"record_id": record_id, "operations": expected["operations"],
                                           "record_payload_sha256": hashlib.sha256(canonical_bytes(expected)).hexdigest()})
            elif mode == "replay":
                if archive.load(record_id) != expected:
                    raise GatePPreflightError(f"Graph replay mismatch: {record_id}")
                _write_if_absent_or_equal(log_root / f"{record_id}.json",
                                          {"record_id": record_id, "operations": expected["operations"],
                                           "record_payload_sha256": hashlib.sha256(canonical_bytes(expected)).hexdigest()})
            else:
                raise GatePPreflightError("unknown preflight mode")
    records = archive.inspect()
    if len(records) != 100 or len(list(log_root.glob("*.json"))) != 100:
        raise GatePPreflightError("prescribed Graph record/log count differs from 100")
    if mode == "materialize":
        archive.complete()
    elif not (root / "complete.json").exists():
        raise GatePPreflightError("replay requires verified complete archive")
    checksum_root = root / "checksums"
    checksum_root.mkdir(exist_ok=True)
    summary = {"mode": mode, "draw_count": 100,
               "unique_hashes_by_treatment": {t: len(first_hash[t]) for t in TREATMENTS},
               "record_sha256": records, "scientific_execution": "NOT_EXECUTED"}
    _write_if_absent_or_equal(checksum_root / f"{mode}_verification.json", summary)
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description="Gate P graph-only preflight")
    parser.add_argument("mode", choices=("materialize", "replay"))
    args = parser.parse_args()
    print(json.dumps(run(args.mode), sort_keys=True))


if __name__ == "__main__":
    main()
