"""Descriptive joint E80/G20 bootstrap for the completed factorial extension."""

from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path

import numpy as np

from research_audit.reviewer12_robustness_2026_11_12.factorial_extension import (
    CONTRASTS, ROOT, cells, profiles,
)


SEED = 20261115
DRAWS = 4000
CONTRAST_NAMES = tuple(f"{a}-{b}" for a, b in CONTRASTS)
RUN_ID = "1b34b605b1499c970a415cc29e595380d2586b79d5f4294d96aaf723680b061c"
ANALYSIS_PATH = Path("artifacts/SimulationV2/reviewer12-factorial") / RUN_ID / "analysis.json"
COMPLETE_PATH = ANALYSIS_PATH.parent / "complete.json"
BACKUP_ROOT = Path("artifacts/SimulationV2/reviewer12-factorial-backups") / RUN_ID
ANALYSIS_SHA = "762b937e239d9fe6450b9d0879633fb9fbd1d5a840ea0262cad21fd44f445904"
COMPLETE_SHA = "e98963a3f1901b2082661461c04aa7e6e6e45239159f5c6167f4b476dfc1345e"
PLAN_PATH = ROOT / "results/bootstrap_plan.npz"
DRAW_PATH = ROOT / "results/bootstrap_draws.npz"
CELL_PATH = ROOT / "results/BOOTSTRAP_CELL_CI.csv"
PROFILE_PATH = ROOT / "results/BOOTSTRAP_PROFILE_CI.csv"
INTERACTION_PATH = ROOT / "results/BOOTSTRAP_INTERACTION_CI.csv"
MANIFEST_PATH = ROOT / "results/BOOTSTRAP_PROVENANCE.json"


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify_inputs() -> dict[str, object]:
    if sha(ANALYSIS_PATH) != ANALYSIS_SHA or sha(COMPLETE_PATH) != COMPLETE_SHA:
        raise ValueError("completed analysis or archive identity differs")
    marker = COMPLETE_PATH.read_bytes()
    for version in ("v1", "v2"):
        if (BACKUP_ROOT / version / "complete.json").read_bytes() != marker:
            raise ValueError(f"{version} completion marker differs")
    analysis = json.loads(ANALYSIS_PATH.read_bytes())
    if analysis.get("archive_complete_sha256") != COMPLETE_SHA:
        raise ValueError("analysis is not bound to completed archive")
    return analysis


def unit_array(analysis: dict[str, object]) -> np.ndarray:
    unit_rows = analysis["unit_rows"]
    if len(unit_rows) != 21600:
        raise ValueError("expected complete 21,600 upper-unit rows")
    p_index = {p.profile_id: i for i, p in enumerate(profiles())}
    c_index = {c.source_id: i for i, c in enumerate(cells())}
    k_index = {name: i for i, name in enumerate(CONTRAST_NAMES)}
    values = np.full((9, 10, 3, 20, 4), np.nan, dtype=np.float64)
    for row in unit_rows:
        key = (p_index[row["profile"]], c_index[row["cell"]],
               k_index[row["contrast"]], row["graph"] - 1, row["replication"] - 1)
        if not np.isnan(values[key]) or not 1 <= row["eligible"] <= 20:
            raise ValueError("duplicate upper unit or invalid denominator")
        values[key] = float(row["mean"])
    if not np.isfinite(values).all():
        raise ValueError("missing or nonfinite upper-unit contrast")
    for row in analysis["summary_rows"]:
        i, j, k = p_index[row["profile"]], c_index[row["cell"]], k_index[row["contrast"]]
        if not np.isclose(values[i, j, k].mean(), row["mean"], atol=1e-12, rtol=0):
            raise ValueError("stored upper-unit mean differs from final cell mean")
    return values


def resampling_plan(draws: int = DRAWS, seed: int = SEED) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    if draws <= 0 or seed != SEED:
        raise ValueError("unapproved bootstrap draws or seed")
    rng = np.random.Generator(np.random.PCG64(seed))
    e80 = rng.integers(0, 80, size=(draws, 80), dtype=np.int16)
    graph = rng.integers(0, 20, size=(draws, 20), dtype=np.int16)
    nested = rng.integers(0, 4, size=(draws, 20, 4), dtype=np.int16)
    return e80, graph, nested


def bootstrap_draws(values: np.ndarray, plan: tuple[np.ndarray, np.ndarray, np.ndarray],
                    block_size: int = 50) -> np.ndarray:
    if values.shape != (9, 10, 3, 20, 4) or not np.isfinite(values).all():
        raise ValueError("invalid upper-unit cube")
    e80, graph, nested = plan
    if (e80.ndim != 2 or e80.shape[1] != 80 or graph.shape != (len(e80), 20)
            or nested.shape != (len(e80), 20, 4)
            or not (0 <= e80).all() or not (e80 < 80).all()
            or not (0 <= graph).all() or not (graph < 20).all()
            or not (0 <= nested).all() or not (nested < 4).all()):
        raise ValueError("invalid hierarchical resampling plan")
    exact = [i for i, cell in enumerate(cells()) if cell.graph_mode != "PARTIAL_HIGH9"]
    mismatch = [i for i, cell in enumerate(cells()) if cell.graph_mode == "PARTIAL_HIGH9"]
    result = np.empty((len(e80), 9, 10, 3), dtype=np.float64)
    e_values = values[:, exact].reshape(9, len(exact), 3, 80)
    g_values = values[:, mismatch]
    for start in range(0, len(e80), block_size):
        stop = min(start + block_size, len(e80))
        selected_e = np.take(e_values, e80[start:stop], axis=-1)
        result[start:stop, :, exact, :] = selected_e.mean(axis=-1).transpose(3, 0, 1, 2)
        selected_g = np.take(g_values, graph[start:stop], axis=3)
        selected_r = np.take_along_axis(selected_g,
                                        nested[start:stop][None, None, None, :, :, :],
                                        axis=-1)
        result[start:stop, :, mismatch, :] = selected_r.mean(axis=(-1, -2)).transpose(3, 0, 1, 2)
    if not np.isfinite(result).all():
        raise ValueError("nonfinite bootstrap draw")
    return result


def interaction_weights() -> dict[str, np.ndarray]:
    corners = profiles()[1:]
    signs = {
        "eta": np.array([-1 if p.eta == .04 else 1 for p in corners]),
        "discrimination": np.array([-1 if p.discrimination == .7 else 1 for p in corners]),
        "noise": np.array([-1 if p.noise_sd == .005 else 1 for p in corners]),
    }
    terms = (("eta", "discrimination"), ("eta", "noise"),
             ("discrimination", "noise"), ("eta", "discrimination", "noise"))
    return {"x".join(term): np.prod([signs[name] for name in term], axis=0)
            / (2 if len(term) == 2 else 1) for term in terms}


def percentile_rows(values: np.ndarray, draws: np.ndarray) -> dict[str, list[dict[str, object]]]:
    if draws.shape != (DRAWS, 9, 10, 3):
        raise ValueError("bootstrap draw count differs")
    points = values.mean(axis=(-1, -2))
    cell_rows = []
    profile_rows = []
    interaction_rows = []
    for i, profile in enumerate(profiles()):
        for k, contrast in enumerate(CONTRAST_NAMES):
            sample = draws[:, i, :, k].mean(axis=1)
            low, high = np.percentile(sample, [2.5, 97.5])
            profile_rows.append({"profile": profile.profile_id, "contrast": contrast,
                                 "point": float(points[i, :, k].mean()),
                                 "ci95_low": float(low), "ci95_high": float(high)})
            for j, cell in enumerate(cells()):
                sample = draws[:, i, j, k]
                low, high = np.percentile(sample, [2.5, 97.5])
                cell_rows.append({"profile": profile.profile_id, "cell": cell.source_id,
                                  "contrast": contrast, "hierarchy": "G20" if cell.graph_mode == "PARTIAL_HIGH9" else "E80",
                                  "point": float(points[i, j, k]),
                                  "ci95_low": float(low), "ci95_high": float(high)})
    for term, weights in interaction_weights().items():
        for k, contrast in enumerate(CONTRAST_NAMES):
            sample = np.einsum("p,dp->d", weights, draws[:, 1:, :, k].mean(axis=2))
            low, high = np.percentile(sample, [2.5, 97.5])
            interaction_rows.append({"interaction": term, "contrast": contrast,
                                     "point": float(np.dot(weights, points[1:, :, k].mean(axis=1))),
                                     "ci95_low": float(low), "ci95_high": float(high)})
    return {"BOOTSTRAP_CELL_CI.csv": cell_rows,
            "BOOTSTRAP_PROFILE_CI.csv": profile_rows,
            "BOOTSTRAP_INTERACTION_CI.csv": interaction_rows}


def write_csv_once(path: Path, rows: list[dict[str, object]]) -> None:
    with path.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def run() -> dict[str, object]:
    for output in (PLAN_PATH, DRAW_PATH, CELL_PATH, PROFILE_PATH, INTERACTION_PATH, MANIFEST_PATH):
        if output.exists():
            raise FileExistsError(f"bootstrap artifact already exists: {output}")
    analysis = verify_inputs()
    values = unit_array(analysis)
    plan = resampling_plan()
    draws = bootstrap_draws(values, plan)
    rows = percentile_rows(values, draws)
    np.savez_compressed(PLAN_PATH, e80=plan[0], graph=plan[1], nested=plan[2],
                        seed=np.array(SEED), source_version=np.array("reviewer12-hier-bootstrap-v1"))
    np.savez_compressed(DRAW_PATH, cell_contrasts=draws)
    for name, table in rows.items():
        write_csv_once(ROOT / "results" / name, table)
    manifest = {"schema": "reviewer12-hier-bootstrap-provenance-v1",
                "analysis_sha256": ANALYSIS_SHA, "complete_sha256": COMPLETE_SHA,
                "source_sha256": sha(Path(__file__)), "seed": SEED, "draws": DRAWS,
                "resampling": "joint E80 replication and G20 graph+nested replication across all profiles, policies and budgets",
                "interval_status": "unadjusted descriptive percentile; not H01-H16",
                "artifacts_sha256": {p.name: sha(p) for p in (PLAN_PATH, DRAW_PATH, CELL_PATH,
                                                       PROFILE_PATH, INTERACTION_PATH)}}
    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return {"cell_rows": len(rows[CELL_PATH.name]), "profile_rows": len(rows[PROFILE_PATH.name]),
            "interaction_rows": len(rows[INTERACTION_PATH.name]), "manifest_sha256": sha(MANIFEST_PATH)}


if __name__ == "__main__":
    print(json.dumps(run(), sort_keys=True))
