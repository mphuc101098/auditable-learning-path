"""Emit a chunk-ID-only archive plan; does not create research data."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from .experiment import FROZEN_ROOT, build_schedule, load_manifest
from .gate_p_archive import GatePArchiveError, _write_once
from .rng import canonical_bytes


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "research_audit" / "phase_02c_gate_p" / "study_archive_plan.json"


def build_plan() -> dict[str, object]:
    schedule = build_schedule(load_manifest())
    expected = [f"{row.cell_id}--g{graph:02}--r{rep:02}"
                for row in schedule for graph, rep in row.replication_keys]
    if len(schedule) != 1124 or len(expected) != 7840 or len(set(expected)) != len(expected):
        raise GatePArchiveError("planned replication checkpoint count differs")
    return {
        "schema_version": "gate-p-study-chunks-v1",
        "status": "PLANNED_NOT_EXECUTED",
        "frozen_protocol_sha256": hashlib.sha256((FROZEN_ROOT / "PROTOCOL_V2_FROZEN.md").read_bytes()).hexdigest(),
        "experiment_manifest_sha256": hashlib.sha256((FROZEN_ROOT / "EXPERIMENT_MANIFEST.json").read_bytes()).hexdigest(),
        "master_seed": 20261014,
        "planned_cells": 98,
        "planned_condition_graph_rows": 1124,
        "planned_replication_checkpoints": 7840,
        "learners_per_checkpoint": 20,
        "expected_ids": expected,
        "learner_artifacts": "NOT_AVAILABLE",
        "outcome_artifacts": "NOT_AVAILABLE",
    }


def main() -> None:
    plan = build_plan()
    if OUTPUT.exists():
        if OUTPUT.read_bytes() != canonical_bytes(plan):
            raise GatePArchiveError("study archive plan changed")
    else:
        _write_once(OUTPUT, plan)
    print(json.dumps({"planned_condition_graph_rows": plan["planned_condition_graph_rows"],
                      "planned_replication_checkpoints": plan["planned_replication_checkpoints"],
                      "status": plan["status"]}))


if __name__ == "__main__":
    main()
