"""Per-draw Gate P provenance sidecars for immutable archived Graph records."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from .gate_p_archive import GatePArchiveError, _write_once
from .rng import canonical_bytes


def _hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def bind_graph_provenance(root: Path) -> dict[str, Any]:
    binding = json.loads((root / "binding.json").read_bytes())
    marker = json.loads((root / "complete.json").read_bytes())
    record_hashes = marker["record_sha256"]
    if marker["status"] != "COMPLETE" or len(record_hashes) != 100:
        raise GatePArchiveError("Graph archive is not complete")
    provenance_dir = root / "graph_provenance"
    provenance_dir.mkdir(exist_ok=True)
    checksums: dict[str, str] = {}
    for record_id in binding["expected_ids"]:
        path = root / "graph_variants" / f"{record_id}.json"
        if _hash(path) != record_hashes[record_id]:
            raise GatePArchiveError(f"Graph record checksum mismatch: {record_id}")
        wrapper = json.loads(path.read_bytes())
        payload = wrapper["payload"]
        if wrapper["payload_sha256"] != hashlib.sha256(canonical_bytes(payload)).hexdigest():
            raise GatePArchiveError(f"Graph payload checksum mismatch: {record_id}")
        provenance = {
            "record_id": record_id, "record_sha256": record_hashes[record_id],
            "source_graph_identifier": "final_research/rq2/adjudicated/knowledge_graph_adjudicated.json",
            "source_graph_file_sha256": binding["source_file_sha256"],
            "frozen_protocol_sha256": binding["frozen_protocol_sha256"],
            "gate_v_manifest_sha256": binding["gate_v_manifest_sha256"],
            "scientific_source_sha256": binding["scientific_source_sha256"],
            "gate_p_preflight_sha256": binding["gate_p_preflight_sha256"],
            "rng_engine": binding["bit_generator"], "rng_version": binding["rng_version"],
            "master_seed": binding["master_seed"], "child_seed": payload["child_seed"],
            "treatment": payload["treatment"], "draw_index": payload["draw_index"],
            "source_graph_hash": payload["source_graph_hash"],
            "derived_graph_hash": payload["derived_graph_hash"],
            "duplicate_of": payload["duplicate_of"],
            "dag_validated": payload["dag_validated"],
            "runtime_versions": binding["runtime_versions"],
            "scientific_execution": "NOT_EXECUTED",
        }
        target = provenance_dir / f"{record_id}.json"
        desired = canonical_bytes(provenance)
        if target.exists():
            if target.read_bytes() != desired:
                raise GatePArchiveError(f"Graph provenance changed: {record_id}")
        else:
            _write_once(target, provenance)
        checksums[record_id] = _hash(target)
    if len(list(provenance_dir.glob("*.json"))) != 100:
        raise GatePArchiveError("Graph provenance directory has extra or missing records")
    summary = {"records": 100, "provenance_sha256": checksums,
               "scientific_execution": "NOT_EXECUTED"}
    summary_path = root / "checksums" / "graph_provenance.json"
    if summary_path.exists():
        if summary_path.read_bytes() != canonical_bytes(summary):
            raise GatePArchiveError("Graph provenance checksum index changed")
    else:
        _write_once(summary_path, summary)
    return summary


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[1] / "research_audit" / "phase_02c_gate_p"
    result = bind_graph_provenance(root)
    print(json.dumps({"records": result["records"], "status": result["scientific_execution"]}))
