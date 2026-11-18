"""Independent arithmetic replay of archived bootstrap index draws."""

from __future__ import annotations

import csv
import argparse
import hashlib
import json
import math
from pathlib import Path

import numpy as np

from research_audit.reviewer12_robustness_2026_11_12.hierarchical_bootstrap import (
    ANALYSIS_PATH, DRAW_PATH, MANIFEST_PATH, PLAN_PATH, PROFILE_PATH,
)


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def replay(analysis_path: Path = ANALYSIS_PATH) -> dict[str, object]:
    manifest = json.loads(MANIFEST_PATH.read_bytes())
    if sha(analysis_path) != manifest["analysis_sha256"]:
        raise ValueError("analysis identity differs from bootstrap provenance")
    for path in (PLAN_PATH, DRAW_PATH, PROFILE_PATH):
        if sha(path) != manifest["artifacts_sha256"][path.name]:
            raise ValueError(f"bootstrap artifact differs: {path.name}")
    analysis = json.loads(analysis_path.read_bytes())
    units = {(r["profile"], r["cell"], r["contrast"], r["graph"] - 1, r["replication"] - 1): r["mean"]
             for r in analysis["unit_rows"]}
    if len(units) != 21600:
        raise ValueError("upper-unit identities are incomplete")
    with np.load(PLAN_PATH, allow_pickle=False) as plan:
        e80 = plan["e80"]
        graph = plan["graph"]
        nested = plan["nested"]
        if int(plan["seed"]) != 20261115 or e80.shape != (4000, 80):
            raise ValueError("resampling plan identity differs")
    with np.load(DRAW_PATH, allow_pickle=False) as saved:
        draws = saved["cell_contrasts"]
        if draws.shape != (4000, 9, 10, 3):
            raise ValueError("bootstrap draw cube differs")
        cases = (("CENTER", "V2-001", "P-G-M", 0, 0, 0, "E80"),
                 ("F04", "V2-014", "P-G-M", 4, 5, 0, "G20"),
                 ("F08", "V2-025", "P-B3", 8, 8, 1, "G20"))
        checked = 0
        for profile, cell, contrast, pi, ci, ki, mode in cases:
            for draw_id in (0, 1111, 3999):
                if mode == "E80":
                    sampled = [units[(profile, cell, contrast, int(idx) // 4, int(idx) % 4)]
                               for idx in e80[draw_id]]
                else:
                    sampled = [units[(profile, cell, contrast, int(graph[draw_id, g]),
                                      int(nested[draw_id, g, r]))]
                               for g in range(20) for r in range(4)]
                independently_replayed = math.fsum(sampled) / 80
                if not math.isclose(independently_replayed, float(draws[draw_id, pi, ci, ki]),
                                    abs_tol=1e-15, rel_tol=0):
                    raise ValueError(f"bootstrap draw replay differs: {profile}/{cell}/{draw_id}")
                checked += 1
        with PROFILE_PATH.open(encoding="utf-8", newline="") as stream:
            summary = {(r["profile"], r["contrast"]): r for r in csv.DictReader(stream)}
        f04 = summary[("F04", "P-G-M")]
        manual_profile = np.mean(draws[:, 4, :, 0], axis=1)
        low, high = np.percentile(manual_profile, [2.5, 97.5])
        if not (math.isclose(float(f04["ci95_low"]), float(low), abs_tol=1e-15)
                and math.isclose(float(f04["ci95_high"]), float(high), abs_tol=1e-15)):
            raise ValueError("profile interval replay differs")
    return {"draw_cases_checked": checked, "profile_interval_replayed": "F04/P-G-M",
            "analysis_sha256": sha(analysis_path), "plan_sha256": sha(PLAN_PATH),
            "draws_sha256": sha(DRAW_PATH)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--analysis", type=Path, default=ANALYSIS_PATH)
    print(json.dumps(replay(parser.parse_args().analysis), sort_keys=True))
