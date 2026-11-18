"""Frozen schedule validation and fail-closed Gate I execution boundary."""

from __future__ import annotations

import json
import hashlib
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .contracts import ContractError, LatentState, LearnerParameters, ObservedResponses, PolicyView
from .estimation import estimate, estimated_weak
from .graph import DecisionGraph, EnvironmentGraph
from .outcomes import Outcome, evaluate
from .policies import POLICIES, full_path, prefix
from .rng import Streams
from .transition import TransitionConfig, event_disturbances, transition


FROZEN_ROOT = Path(__file__).resolve().parents[1] / "research_audit" / "phase_02_frozen"


def verify_frozen_snapshot(root: Path = FROZEN_ROOT) -> int:
    lines = (root / "FREEZE_SHA256_MANIFEST.md").read_text(encoding="utf-8").splitlines()
    entries = [re.fullmatch(r"([0-9a-f]{64})  (.+)", line) for line in lines]
    entries = [entry for entry in entries if entry is not None]
    if len(entries) != 39:
        raise ContractError("frozen inventory must contain 39 hashed files")
    for entry in entries:
        expected, relative = entry.groups()
        target = (root / relative).resolve()
        if not target.is_relative_to(root.resolve()) or not target.is_file():
            raise ContractError(f"missing or unsafe frozen file: {relative}")
        if hashlib.sha256(target.read_bytes()).hexdigest() != expected:
            raise ContractError(f"frozen snapshot hash mismatch: {relative}")
    return len(entries)


def load_manifest(path: Path = FROZEN_ROOT / "EXPERIMENT_MANIFEST.json") -> dict[str, Any]:
    if path.resolve() == (FROZEN_ROOT / "EXPERIMENT_MANIFEST.json").resolve():
        verify_frozen_snapshot()
    with path.open(encoding="utf-8") as stream:
        data = json.load(stream)
    validate_manifest(data)
    return data


def validate_manifest(data: dict[str, Any]) -> None:
    cells = data.get("cells", [])
    if len(cells) != 98 or len({c["cellId"] for c in cells}) != 98:
        raise ContractError("frozen manifest must have 98 unique cells")
    if sum(c["block"] == "core" for c in cells) != 38 or sum(c["block"] == "sensitivity" for c in cells) != 60:
        raise ContractError("core/sensitivity count mismatch")
    if sum(c["focused"] for c in cells) != 10:
        raise ContractError("focused cell count mismatch")
    if sum(c["graphDraws"] == 0 for c in cells) != 44 or sum(c["graphDraws"] == 20 for c in cells) != 54:
        raise ContractError("graph draw allocation mismatch")
    seen = set()
    expected = set()
    for budget in (5, 10):
        expected.add(("core", "A0", "NONE", budget, None, None))
    for environment in ("B_WEAK", "B_STRONG", "C_TRANSFER"):
        for mode in ("EXACT", "MISSING6", "EXTRA6", "REVERSE6", "PARTIAL_LOW3", "PARTIAL_HIGH9"):
            for budget in (5, 10):
                expected.add(("core", environment, mode, budget, None, None))
    for axis in ("eta", "response_discrimination", "learner_rate_width"):
        for level in ("low", "high"):
            for environment, mode in (
                ("A0", "NONE"), ("B_STRONG", "EXACT"), ("B_STRONG", "PARTIAL_HIGH9"),
                ("C_TRANSFER", "EXACT"), ("C_TRANSFER", "PARTIAL_HIGH9"),
            ):
                for budget in (5, 10):
                    expected.add(("sensitivity", environment, mode, budget, axis, level))
    values = {
        "eta": {"low": .04, "high": .16},
        "response_discrimination": {"low": .7, "high": 1.8},
        "learner_rate_width": {"low": .05, "high": .4},
    }
    for c in cells:
        if c["budget"] not in (5, 10) or c["status"] != "NOT_EXECUTED":
            raise ContractError("invalid budget or experiment status")
        if len(c["policies"]) != 7 or set(c["policies"]) != set(POLICIES):
            raise ContractError("policy schedule changed")
        sensitivity = c["sensitivity"]
        key = (c["block"], c["environment"], c["graphMode"], c["budget"],
               None if sensitivity is None else sensitivity["axis"],
               None if sensitivity is None else sensitivity["level"])
        if key in seen:
            raise ContractError("duplicate condition")
        seen.add(key)
        if key not in expected or (sensitivity is not None and sensitivity["value"] != values[sensitivity["axis"]][sensitivity["level"]]):
            raise ContractError("condition differs from frozen factorial")
        focused = c["block"] == "core" and (
            c["environment"] == "A0" or
            (c["environment"] in ("B_WEAK", "B_STRONG") and c["graphMode"] in ("EXACT", "PARTIAL_HIGH9"))
        )
        if c["focused"] != focused:
            raise ContractError("focused-cell assignment changed")
        expected_draws = 0 if c["graphMode"] in ("NONE", "EXACT") else 20
        if c["graphDraws"] != expected_draws or c["learnerReplicationsPerGraph"] != (80 if expected_draws == 0 else 4) or c["learnersPerReplication"] != 20:
            raise ContractError("replication schedule differs from freeze")
    if seen != expected:
        raise ContractError("frozen factorial is incomplete")
    if data.get("expandedConditionGraphRows") != 1124:
        raise ContractError("graph-instance expansion mismatch")


@dataclass(frozen=True)
class FixtureResult:
    policy: str
    full_path: tuple[str, ...]
    executed_prefix: tuple[str, ...]
    outcome: Outcome


@dataclass(frozen=True)
class PlannedGraphInstance:
    cell_id: str
    graph_mode: str
    graph_draw_index: int | None
    learner_replications: int
    learners_per_replication: int
    replication_keys: tuple[tuple[int, int], ...]
    status: str = "PLANNED_NOT_EXECUTED"


def build_schedule(manifest: dict[str, Any]) -> tuple[PlannedGraphInstance, ...]:
    """Expand IDs only; do not draw graphs, learners or outcomes."""
    validate_manifest(manifest)
    rows = []
    for cell in manifest["cells"]:
        indices = range(1, 21) if cell["graphDraws"] == 20 else (None,)
        for graph_index in indices:
            rows.append(PlannedGraphInstance(
                cell["cellId"], cell["graphMode"], graph_index,
                cell["learnerReplicationsPerGraph"], cell["learnersPerReplication"],
                tuple((g, r) for g in range(1, 21) for r in range(1, 5))
                if graph_index is None else tuple((graph_index, r) for r in range(1, 5)),
            ))
    if len(rows) != 1124:
        raise ContractError("planned graph-instance schedule differs from freeze")
    return tuple(rows)


def evaluate_toy_fixture(
    before: LatentState, parameters: LearnerParameters, responses: ObservedResponses,
    decision_graph: DecisionGraph, environment_graph: EnvironmentGraph | None,
    family: str, budget: int, streams: Streams, config: TransitionConfig = TransitionConfig(),
) -> tuple[FixtureResult, ...]:
    """Explicit fixture-only integration path. It rejects research-scale inputs/seeds."""
    if len(before.values) > 5 or streams.master_seed == 20261014:
        raise ContractError("Gate I fixture path rejects frozen study seed/size")
    if set(before.values) != decision_graph.nodes or set(responses.values) != decision_graph.nodes:
        raise ContractError("fixture dimensions differ")
    mastery = estimate(responses)
    view = PolicyView(mastery, estimated_weak(mastery), decision_graph)
    results = []
    for policy in POLICIES:
        path = full_path(policy, view, streams, (1, 1, 1))
        actions = prefix(path, budget)
        state = before
        for step, studied in enumerate(actions.concepts):
            noise = event_disturbances(streams, 1, 1, 1, step, studied, environment_graph, family, config.noise_sd)
            state = transition(state, studied, environment_graph, parameters, family, noise, config)
        results.append(FixtureResult(policy, path.concepts, actions.concepts, evaluate(before, state, actions)))
    return tuple(results)


def execute_study(*_args: object, **_kwargs: object) -> None:
    raise PermissionError("Gate I: study execution is disabled; separate Gate E authorization required")
