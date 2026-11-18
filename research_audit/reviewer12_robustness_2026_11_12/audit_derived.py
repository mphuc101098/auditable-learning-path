"""Read-only independent consistency checks of the retained derived result tables."""

from __future__ import annotations

import csv
import hashlib
import json
import math
from collections import Counter
from pathlib import Path


ROOT = Path(__file__).resolve().parent
RESULTS = ROOT / "results"
CONTRASTS = {"P-G-M", "P-B3", "B3-B1"}


def rows(name: str) -> list[dict[str, str]]:
    with (RESULTS / name).open(newline="", encoding="utf-8") as stream:
        return list(csv.DictReader(stream))


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def interval_sign(row: dict[str, str]) -> str:
    low, high = float(row["ci95_low"]), float(row["ci95_high"])
    if not math.isfinite(low) or not math.isfinite(high) or low > high:
        raise ValueError("invalid interval")
    return "negative" if high < 0 else "positive" if low > 0 else "crosses_zero"


def audit() -> dict[str, object]:
    manifest = json.loads((RESULTS / "BOOTSTRAP_PROVENANCE.json").read_bytes())
    for name, expected in manifest["artifacts_sha256"].items():
        if sha(RESULTS / name) != expected:
            raise ValueError(f"bootstrap result hash differs: {name}")
    if sha(ROOT / "hierarchical_bootstrap.py") != manifest["source_sha256"]:
        raise ValueError("bootstrap source hash differs")
    cells = rows("BOOTSTRAP_CELL_CI.csv")
    profiles = rows("BOOTSTRAP_PROFILE_CI.csv")
    summary = rows("PROFILE_SUMMARY.csv")
    interactions = rows("BOOTSTRAP_INTERACTION_CI.csv")
    if (len(cells), len(profiles), len(summary), len(interactions)) != (270, 27, 27, 12):
        raise ValueError("result table dimensions differ")
    cell_keys = {(r["profile"], r["cell"], r["contrast"]) for r in cells}
    profile_keys = {(r["profile"], r["contrast"]) for r in profiles}
    if len(cell_keys) != 270 or len(profile_keys) != 27 or {r["contrast"] for r in cells} != CONTRASTS:
        raise ValueError("duplicate or missing result identity")
    profile_by_key = {(r["profile"], r["contrast"]): r for r in profiles}
    for row in summary:
        target = profile_by_key[(row["profile"], row["contrast"])]
        if not math.isclose(float(row["equal_ten_cell_mean"]), float(target["point"]), abs_tol=1e-14):
            raise ValueError("profile point differs from source summary")
        same_cells = [r for r in cells if (r["profile"], r["contrast"]) ==
                      (row["profile"], row["contrast"])]
        if len(same_cells) != 10 or not math.isclose(
                math.fsum(float(r["point"]) for r in same_cells) / 10,
                float(target["point"]), abs_tol=1e-14):
            raise ValueError("profile point differs from ten cells")
        positives = sum(float(r["point"]) > 0 for r in same_cells)
        negatives = sum(float(r["point"]) < 0 for r in same_cells)
        if (positives, negatives) != (int(row["positive_cells"]), int(row["negative_cells"])):
            raise ValueError("cell sign counts differ")
    signs = {c: dict(Counter(interval_sign(r) for r in profiles if r["contrast"] == c))
             for c in sorted(CONTRASTS)}
    cell_signs = {c: dict(Counter(interval_sign(r) for r in cells if r["contrast"] == c))
                  for c in sorted(CONTRASTS)}
    positive_pgm = [(r["profile"], r["cell"]) for r in cells
                    if r["contrast"] == "P-G-M" and float(r["point"]) > 0]
    negative_pb3 = [(r["profile"], r["cell"]) for r in cells
                    if r["contrast"] == "P-B3" and float(r["point"]) < 0]
    if (sorted(positive_pgm) != [("F04", "V2-002"), ("F04", "V2-014")]
            or negative_pb3 != [("F02", "V2-016")]):
        raise ValueError("adverse cell inventory differs")
    if len({(r["interaction"], r["contrast"]) for r in interactions}) != 12:
        raise ValueError("interaction identities differ")
    return {"cell_rows": len(cells), "profile_rows": len(profiles),
            "interaction_rows": len(interactions), "profile_interval_signs": signs,
            "cell_interval_signs": cell_signs, "positive_pgm_cells": positive_pgm,
            "negative_pb3_cells": negative_pb3, "bootstrap_manifest_sha256":
            sha(RESULTS / "BOOTSTRAP_PROVENANCE.json")}


if __name__ == "__main__":
    print(json.dumps(audit(), sort_keys=True))
