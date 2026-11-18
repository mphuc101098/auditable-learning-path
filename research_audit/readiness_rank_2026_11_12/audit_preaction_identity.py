"""Verify focused scenarios share the same pre-action learner vectors."""

from __future__ import annotations

import hashlib
import json
from collections import defaultdict
from pathlib import Path

from simulation_v2.contracts import ContractError
from simulation_v2.gate_p_archive import _write_once
from simulation_v2.rng import canonical_bytes

from runner import open_archive, preflight


ROOT = Path(__file__).resolve().parent


def audit() -> dict[str, object]:
    preflight()
    archive = open_archive("validation")
    archive.verify_completion()
    fingerprints: dict[tuple[int, int], dict[str, str]] = defaultdict(dict)
    for chunk_id in archive.expected:
        payload = archive.load_payload(chunk_id)
        key = payload["graph_draw_id"], payload["replication_id"]
        cell = payload["source_factor_cell"]
        if cell in fingerprints[key] or len(payload["traces"]) != 20:
            raise ContractError("duplicate cell or incomplete pre-action vector")
        vectors = [
            {"learner_id": item["learner_id"], "baseline": item["baseline"],
             "observations": item["observations"], "parameters": item["parameters"]}
            for item in payload["traces"]
        ]
        fingerprints[key][cell] = hashlib.sha256(canonical_bytes(vectors)).hexdigest()
    if len(fingerprints) != 80 or any(len(cells) != 10 or len(set(cells.values())) != 1
                                   for cells in fingerprints.values()):
        raise ContractError("pre-action vectors differ across focused scenario families")
    return {"schema": "focused-preaction-identity-audit-v1",
            "source": "completed prior validation only", "checkpoint_count": 800,
            "matched_coordinate_count": len(fingerprints), "cells_per_coordinate": 10,
            "learner_vectors_per_cell": 20, "all_focused_preaction_vectors_identical": True,
            "completion_sha256": hashlib.sha256((archive.root / "complete.json").read_bytes()).hexdigest(),
            "claim_boundary": "identical inputs do not establish identical outcomes or real-world prerequisites"}


if __name__ == "__main__":
    result = audit()
    target = ROOT / "PREACTION_IDENTITY_AUDIT.json"
    _write_once(target, result)
    print(json.dumps(result, sort_keys=True))
