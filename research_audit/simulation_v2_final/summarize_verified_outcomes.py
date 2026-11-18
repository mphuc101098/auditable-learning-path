"""Describe validated Simulation V2 outcomes without changing frozen estimands."""

from __future__ import annotations

import csv
import hashlib
import json
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

from simulation_v2.contracts import validate_outcome_record
from simulation_v2.preexecution_outcome_archive import _row_from_json

from .run_frozen_analysis import DEADLINE_UTC, EXPECTED, RUN_ID, require_window, verify_sources


ROOT = Path("artifacts/SimulationV2/runs") / RUN_ID / "research-study"
OUTPUT = Path(__file__).resolve().parent
POLICIES = ("RANDOM", "B1", "B3", "P", "G-M", "G-R", "G-PDS")


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def main() -> None:
    require_window()
    verify_sources()
    evidence = json.loads((OUTPUT / "FROZEN_ANALYSIS_EVIDENCE.json").read_text(encoding="utf-8"))
    marker_bytes = (ROOT / "complete.json").read_bytes()
    if evidence["run_id"] != RUN_ID or evidence["po01_handoff_sha256"] != sha256(marker_bytes):
        raise RuntimeError("statistical handoff evidence does not bind this archive")
    records = json.loads(marker_bytes)["record_sha256"]
    if len(records) != 7840:
        raise RuntimeError("incomplete frozen schedule")

    buckets = defaultdict(lambda: {"total": 0, "available": 0, "missing": 0, "negative": 0,
                                  "zero": 0, "positive": 0, "sum_primary": 0.0,
                                  "sum_actions": 0, "sum_true_weak": 0, "sum_estimated_weak": 0})
    graph_buckets = defaultdict(lambda: [0.0, 0])
    for index, chunk_id in enumerate(sorted(records), 1):
        if index % 80 == 1:
            require_window()
        path = ROOT / "chunks" / f"{chunk_id}.json"
        data = path.read_bytes()
        if sha256(data) != records[chunk_id]:
            raise RuntimeError(f"checkpoint differs after validated handoff: {chunk_id}")
        payload = json.loads(data)["payload"]
        if payload["chunk_id"] != chunk_id:
            raise RuntimeError(f"checkpoint identity differs: {chunk_id}")
        for raw in payload["rows"]:
            row = _row_from_json(raw)
            validate_outcome_record(row)
            key = (row.cell_id, row.policy)
            b = buckets[key]
            b["total"] += 1
            b["sum_actions"] += row.actual_actions
            b["sum_true_weak"] += row.true_weak_count
            b["sum_estimated_weak"] += row.estimated_weak_count
            if row.primary is None:
                b["missing"] += 1
                continue
            b["available"] += 1
            b["sum_primary"] += row.primary
            b["negative" if row.primary < 0 else "positive" if row.primary > 0 else "zero"] += 1
            g = graph_buckets[(row.cell_id, row.policy, row.graph_draw_id)]
            g[0] += row.primary
            g[1] += 1
        if index % 800 == 0:
            print(f"DESCRIPTIVE_CHECKPOINTS_VERIFIED {index}/7840", flush=True)
    if len(buckets) != 98 * 7 or any(b["total"] != 1600 for b in buckets.values()):
        raise RuntimeError("observed policy/condition count differs from frozen schedule")

    rows = []
    for cell_id, policy in sorted(buckets):
        b = buckets[(cell_id, policy)]
        graphs = [graph_buckets[(cell_id, policy, draw)] for draw in range(1, 21)]
        graph_means = [total / count for total, count in graphs if count]
        rows.append({
            "cell_id": cell_id, "policy": policy, "total": b["total"],
            "primary_available": b["available"], "primary_missing_empty_baseline": b["missing"],
            "negative": b["negative"], "zero": b["zero"], "positive": b["positive"],
            "mean_primary_available": b["sum_primary"] / b["available"] if b["available"] else None,
            "mean_actions": b["sum_actions"] / b["total"],
            "mean_true_weak_count": b["sum_true_weak"] / b["total"],
            "mean_estimated_weak_count": b["sum_estimated_weak"] / b["total"],
            "graph_mean_min": min(graph_means) if graph_means else None,
            "graph_mean_max": max(graph_means) if graph_means else None,
            "graphs_with_available_primary": len(graph_means),
        })
    require_window()
    target = OUTPUT / "DESCRIPTIVE_98_CELL_POLICY_SUMMARY.csv"
    if target.exists():
        raise RuntimeError("descriptive output is write-once")
    with target.open("x", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print("DESCRIPTIVE_98_CELL_POLICY_SUMMARY_COMMITTED", sha256(target.read_bytes()), flush=True)


if __name__ == "__main__":
    main()
