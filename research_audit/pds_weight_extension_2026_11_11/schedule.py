"""Prospective PDS extension identities; no research sampling at import time."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

from simulation_v2.contracts import ContractError
from simulation_v2.rng import Streams, canonical_bytes

from selection import CELL_ENVIRONMENTS


ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ROOT / "research_audit/phase_02_frozen/EXPERIMENT_MANIFEST.json"
SPLIT_SEEDS = {"validation": 20261111, "heldout": 20261112}


@dataclass(frozen=True)
class ExtensionCell:
    source_cell_id: str
    cell_id: str
    environment: str
    graph_mode: str
    budget: int
    split: str


def cells(split: str) -> tuple[ExtensionCell, ...]:
    if split not in SPLIT_SEEDS:
        raise ContractError("unknown extension split")
    source = json.loads(MANIFEST.read_bytes())
    focused = [item for item in source["cells"] if item["focused"]]
    if len(focused) != 10 or {item["cellId"]: item["environment"] for item in focused} != CELL_ENVIRONMENTS:
        raise ContractError("focused factors differ from frozen manifest")
    return tuple(ExtensionCell(item["cellId"], f"PDS-{split.upper()}-{item['cellId']}",
                               item["environment"], item["graphMode"], item["budget"], split)
                 for item in focused)


def checkpoints(split: str) -> tuple[tuple[ExtensionCell, int, int], ...]:
    return tuple((cell, graph, rep) for cell in cells(split)
                 for graph in range(1, 21) for rep in range(1, 5))


def split_fingerprint(split: str) -> str:
    if split not in SPLIT_SEEDS:
        raise ContractError("unknown extension split")
    streams = Streams(SPLIT_SEEDS[split])
    seeds = [streams.child_seed(domain, 1, 1, 1) for domain in
             ("graph_transform", "concept_and_learner", "response_uniform", "transition")]
    return hashlib.sha256(canonical_bytes({"split": split, "master_seed": SPLIT_SEEDS[split],
                                            "sample_child_seeds": seeds,
                                            "cell_ids": [cell.cell_id for cell in cells(split)]})).hexdigest()
