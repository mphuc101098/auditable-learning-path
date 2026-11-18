"""Prespecified descriptive paired-bootstrap plan, shared across budgets."""

from __future__ import annotations

import numpy as np

from simulation_v2.contracts import ContractError
from simulation_v2.rng import Streams

from schedule import cells
from selection import CELL_ENVIRONMENTS


BOOTSTRAP_SEED = 20261113
BOOTSTRAP_DRAWS = 4000


def bootstrap(audit: dict[str, object], split: str,
              weights: tuple[float, ...], draws: int = BOOTSTRAP_DRAWS) -> tuple[dict[str, object], dict[str, object]]:
    """Return raw indices and unadjusted 95% descriptive percentile intervals."""
    if audit.get("split") != split or type(draws) is not int or draws < 1:
        raise ContractError("bootstrap split or draw count differs")
    cell_defs = cells(split)
    means = audit.get("replication_means")
    if not isinstance(means, dict) or set(means) != {cell.cell_id for cell in cell_defs}:
        raise ContractError("bootstrap input lacks complete replication means")
    streams = Streams(BOOTSTRAP_SEED)
    groups = sorted({(cell.environment, cell.graph_mode) for cell in cell_defs})
    plan: dict[str, object] = {"schema": "pds-bootstrap-plan-v1", "seed": BOOTSTRAP_SEED,
                               "split": split, "draws": draws, "groups": {}}
    for environment, mode in groups:
        rng = streams.generator("statistical_bootstrap", split, environment, mode)
        key = f"{environment}--{mode}"
        if mode in ("NONE", "EXACT"):
            plan["groups"][key] = {"unit": "E80", "indices": rng.integers(0, 80, size=(draws, 80)).tolist()}
        else:
            plan["groups"][key] = {
                "unit": "G20", "graph_indices": rng.integers(0, 20, size=(draws, 20)).tolist(),
                "nested_rep_indices": rng.integers(0, 4, size=(draws, 20, 4)).tolist(),
            }
    results: dict[str, object] = {}
    for alpha in weights:
        draw_by_cell: dict[str, np.ndarray] = {}
        for cell in cell_defs:
            rows = means[cell.cell_id].get(str(alpha))
            if not isinstance(rows, dict) or len(rows) != 80:
                raise ContractError("bootstrap policy lacks 80 replication units")
            values = np.array([[rows[f"g{graph:02}-r{rep:02}"] for rep in range(1, 5)]
                               for graph in range(1, 21)], dtype=float)
            if not np.isfinite(values).all() or np.any(values < -2) or np.any(values > 2):
                raise ContractError("bootstrap contrast outside valid range")
            group = plan["groups"][f"{cell.environment}--{cell.graph_mode}"]
            if group["unit"] == "E80":
                index = np.asarray(group["indices"], dtype=int)
                draw_by_cell[cell.source_cell_id] = values.reshape(80)[index].mean(axis=1)
            else:
                graph_index = np.asarray(group["graph_indices"], dtype=int)
                rep_index = np.asarray(group["nested_rep_indices"], dtype=int)
                draw_by_cell[cell.source_cell_id] = values[graph_index[:, :, None], rep_index].mean(axis=(1, 2))
        overall = np.mean(np.stack(list(draw_by_cell.values())), axis=0)
        family = {env: np.mean(np.stack([draw_by_cell[cell] for cell, value in CELL_ENVIRONMENTS.items()
                                          if value == env]), axis=0)
                  for env in ("A0", "B_WEAK", "B_STRONG")}
        interval = lambda values: [float(np.percentile(values, 2.5)), float(np.percentile(values, 97.5))]
        results[str(alpha)] = {"overall_ci95_unadjusted": interval(overall),
                               "family_ci95_unadjusted": {env: interval(values) for env, values in family.items()},
                               "cell_ci95_unadjusted": {cell: interval(values) for cell, values in draw_by_cell.items()}}
    return plan, {"schema": "pds-bootstrap-summary-v1", "draws": draws,
                  "interval_type": "descriptive unadjusted percentile 95%, not familywise inference",
                  "weights": results}
