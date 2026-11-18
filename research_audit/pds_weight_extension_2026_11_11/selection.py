"""Deterministic validation-only choice for the separate PDS extension."""

from __future__ import annotations

import math
from collections.abc import Mapping

from simulation_v2.contracts import ContractError


WEIGHTS = (0.0, 0.175, 0.35, 0.525, 0.70)
CELL_ENVIRONMENTS = {
    "V2-001": "A0", "V2-002": "A0",
    "V2-003": "B_WEAK", "V2-004": "B_WEAK",
    "V2-013": "B_WEAK", "V2-014": "B_WEAK",
    "V2-015": "B_STRONG", "V2-016": "B_STRONG",
    "V2-025": "B_STRONG", "V2-026": "B_STRONG",
}


def choose_weight(cell_means: Mapping[float, Mapping[str, float]]) -> tuple[float, dict[float, dict[str, object]]]:
    """Select from complete verified paired P(alpha)-G-M cell means.

    Input means must already be computed from paired learner vectors with the
    protocol's E80/G20 hierarchy. This function never reads held-out outcomes.
    """
    if set(cell_means) != set(WEIGHTS):
        raise ContractError("validation must contain exactly the frozen weight grid")
    summary: dict[float, dict[str, object]] = {}
    for alpha in WEIGHTS:
        cells = cell_means[alpha]
        if set(cells) != set(CELL_ENVIRONMENTS):
            raise ContractError("validation must contain exactly ten focused cells")
        if any(not isinstance(value, (float, int)) or isinstance(value, bool) or not math.isfinite(value)
               or not -2 <= value <= 2 for value in cells.values()):
            raise ContractError("paired cell contrasts must be finite and within [-2,2]")
        if alpha == 0 and any(value != 0 for value in cells.values()):
            raise ContractError("alpha zero must match G-M exactly")
        family = {
            environment: math.fsum(value for cell, value in cells.items()
                                   if CELL_ENVIRONMENTS[cell] == environment)
            / sum(name == environment for name in CELL_ENVIRONMENTS.values())
            for environment in ("A0", "B_WEAK", "B_STRONG")
        }
        overall = math.fsum(cells.values()) / len(CELL_ENVIRONMENTS)
        summary[alpha] = {
            "overall": overall,
            "family": family,
            "admissible": all(value >= 0 for value in family.values()),
        }
    admissible = [alpha for alpha in WEIGHTS if summary[alpha]["admissible"]]
    return min(admissible, key=lambda alpha: (-round(summary[alpha]["overall"], 12), alpha)), summary
