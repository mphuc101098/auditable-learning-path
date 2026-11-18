"""Outcome-blind first PDS decision breakpoint on verified validation views."""

from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path

from simulation_v2.contracts import ContractError, EstimatedMastery, EstimatedWeakSet, PolicyView
from simulation_v2.gate_p_archive import _write_once
from simulation_v2.gate_p_preflight import GRAPH_FILE, GRAPH_SHA
from simulation_v2.graph import load_decision_graph
from simulation_v2.policies import full_path, pds

from runner import open_archive, preflight


ROOT = Path(__file__).resolve().parent
PROBES = (0.0001, 0.001, 0.005, 0.01, 0.025)


def first_crossover(view: PolicyView) -> float:
    """Infimum of positive weights at which G-M's exact path can change."""
    remaining = set(view.weak.concepts)
    threshold = math.inf
    while remaining:
        eligible = sorted(c for c in remaining if not (view.decision_graph.ancestors(c) & remaining))
        if not eligible:
            raise ContractError("cycle in weak-set induced graph")
        chosen = min(eligible, key=lambda c: (view.mastery.values[c], c))
        chosen_base = 1 - view.mastery.values[chosen]
        chosen_pds = pds(chosen, view)
        for other in eligible:
            if other == chosen:
                continue
            pds_advantage = pds(other, view) - chosen_pds
            if pds_advantage > 0:
                base_gap = chosen_base - (1 - view.mastery.values[other])
                if base_gap < -1e-12:
                    raise ContractError("G-M choice has lower mastery deficit")
                threshold = min(threshold, max(0.0, base_gap) / pds_advantage)
        remaining.remove(chosen)
    return threshold


def audit() -> dict[str, object]:
    preflight()
    archive = open_archive("validation")
    archive.verify_completion()
    if len(archive.expected) != 800:
        raise ContractError("validation checkpoint inventory changed")
    graph = load_decision_graph(GRAPH_FILE, GRAPH_SHA)
    counts = {str(probe): 0 for probe in PROBES}
    finite = 0
    zero = 0
    minimum_positive = math.inf
    views = 0
    for checkpoint in archive.expected:
        payload = archive.load_payload(checkpoint)
        if payload["decision_graph_sha256"] != graph.hash():
            raise ContractError("saved Graph differs")
        for trace in payload["traces"]:
            view = PolicyView(EstimatedMastery(trace["estimated_mastery"]),
                              EstimatedWeakSet(frozenset(trace["estimated_weak"])), graph)
            if list(full_path("G-M", view).concepts) != trace["policies"]["G-M"]["path"]:
                raise ContractError("saved G-M path differs")
            point = first_crossover(view)
            views += 1
            if math.isfinite(point):
                finite += 1
                if point == 0:
                    zero += 1
                else:
                    minimum_positive = min(minimum_positive, point)
                for probe in PROBES:
                    if point < probe:
                        counts[str(probe)] += 1
    if views != 16000:
        raise ContractError("validation view count changed")
    return {"schema": "pds-first-breakpoint-audit-v1", "split": "validation_only",
            "checkpoint_count": len(archive.expected), "view_count": views,
            "source_complete_sha256": hashlib.sha256((archive.root / "complete.json").read_bytes()).hexdigest(),
            "graph_source_sha256": GRAPH_SHA, "finite_breakpoint_views": finite,
            "zero_breakpoint_views": zero,
            "minimum_positive_breakpoint": minimum_positive if math.isfinite(minimum_positive) else None,
            "views_with_infimum_below_probe": counts,
            "interpretation": "Outcome-blind necessary crossover bound; counts do not prove actual path changes at a probe."}


if __name__ == "__main__":
    result = audit()
    target = ROOT / "PATH_BREAKPOINTS.json"
    _write_once(target, result)
    print(json.dumps(result, sort_keys=True))
