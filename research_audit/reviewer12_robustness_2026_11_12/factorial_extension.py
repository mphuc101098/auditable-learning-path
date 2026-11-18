"""Separate, prospective synthetic factorial extension; no import-time sampling."""

from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import math
import shutil
from dataclasses import asdict, dataclass
from pathlib import Path

from research_audit.pds_weight_extension_2026_11_11.archive import ExtensionArchive, sha
from simulation_v2.contracts import ContractError, OutcomeRecord, PolicyView, validate_outcome_record
from simulation_v2.estimation import estimate, estimated_weak
from simulation_v2.experiment import verify_frozen_snapshot
from simulation_v2.gate_p_archive import GatePArchiveError, _write_once
from simulation_v2.gate_p_preflight import GRAPH_FILE, GRAPH_SHA, runtime_checks, source_checks
from simulation_v2.graph import DecisionGraph, EnvironmentGraph, load_decision_graph, transform
from simulation_v2.learner import draw_baseline, draw_observations
from simulation_v2.outcomes import evaluate, path_diagnostics
from simulation_v2.policies import full_path, prefix
from simulation_v2.rng import RNG_VERSION, Streams, canonical_bytes
from simulation_v2.transition import TransitionConfig, event_disturbances, transition


ROOT = Path(__file__).resolve().parent
PROJECT = ROOT.parents[1]
MANIFEST = PROJECT / "research_audit/phase_02_frozen/EXPERIMENT_MANIFEST.json"
PROTOCOL = ROOT / "FACTORIAL_EXTENSION_PROTOCOL.md"
ARCHIVE_SOURCE = PROJECT / "research_audit/pds_weight_extension_2026_11_11/archive.py"
FREEZE = ROOT / "SOURCE_FREEZE.json"
ARCHIVE_BASE = Path("artifacts/SimulationV2/reviewer12-factorial")
BACKUP_BASE = Path("artifacts/SimulationV2/reviewer12-factorial-backups")
MASTER_SEED = 20261114
MIN_FREE = 24 * 1024**3
POLICIES = ("B1", "B3", "P", "G-M")
CONTRASTS = (("P", "G-M"), ("P", "B3"), ("B3", "B1"))


@dataclass(frozen=True)
class Profile:
    profile_id: str
    eta: float
    discrimination: float
    noise_sd: float


@dataclass(frozen=True)
class Cell:
    source_id: str
    environment: str
    graph_mode: str
    budget: int


def profiles() -> tuple[Profile, ...]:
    corners = tuple(Profile(f"F{i:02}", eta, discrimination, noise)
                    for i, (eta, discrimination, noise) in enumerate(
                        itertools.product((.04, .16), (.7, 1.8), (.005, .02)), 1))
    return (Profile("CENTER", .09, 1.2, .01), *corners)


def cells() -> tuple[Cell, ...]:
    data = json.loads(MANIFEST.read_bytes())
    focused = tuple(Cell(x["cellId"], x["environment"], x["graphMode"], x["budget"])
                    for x in data["cells"] if x["focused"])
    if (len(focused) != 10 or {x.source_id for x in focused} != {
            "V2-001", "V2-002", "V2-003", "V2-004", "V2-013", "V2-014",
            "V2-015", "V2-016", "V2-025", "V2-026"}
            or any(x.graph_mode not in ("NONE", "EXACT", "PARTIAL_HIGH9") for x in focused)):
        raise ContractError("focused cell set differs from prospective design")
    return focused


def checkpoint_id(profile: Profile, cell: Cell, graph: int, rep: int) -> str:
    return f"PDS-RB-{profile.profile_id}-{cell.source_id}--g{graph:02}--r{rep:02}"


def expected_ids() -> tuple[str, ...]:
    result = tuple(checkpoint_id(p, c, g, r) for p in profiles() for c in cells()
                   for g in range(1, 21) for r in range(1, 5))
    if len(result) != 7200 or len(set(result)) != 7200:
        raise ContractError("factorial schedule is not 7,200 unique checkpoints")
    return result


def source_freeze() -> dict[str, object]:
    if not FREEZE.is_file():
        raise GatePArchiveError("factorial source freeze is missing")
    freeze = json.loads(FREEZE.read_bytes())
    expected = {"factorial_extension.py": sha(Path(__file__)),
                "FACTORIAL_EXTENSION_PROTOCOL.md": sha(PROTOCOL),
                "pds_extension_archive.py": sha(ARCHIVE_SOURCE)}
    if (freeze.get("schema") != "reviewer12-factorial-source-v1"
            or freeze.get("source_sha256") != expected
            or freeze.get("frozen_manifest_sha256") != sha(MANIFEST)
            or freeze.get("original_graph_sha256") != GRAPH_SHA
            or freeze.get("master_seed") != MASTER_SEED):
        raise GatePArchiveError("factorial source freeze differs")
    return freeze


def _check_destination(root: Path, drive: str) -> dict[str, object]:
    if root.drive.upper() != drive or not str(root).replace("\\", "/").lower().startswith(
            f"{drive.lower()}/edtechresearch/simulationv2/"):
        raise GatePArchiveError("noncanonical extension destination")
    ancestor = None
    for part in (root, *root.parents):
        if part.exists():
            if (part.is_symlink() or getattr(part, "is_junction", lambda: False)()
                    or getattr(part.lstat(), "st_file_attributes", 0) & 0x400):
                raise GatePArchiveError("extension destination is redirected")
            ancestor = ancestor or part
    if ancestor is None or shutil.disk_usage(ancestor).free < MIN_FREE:
        raise GatePArchiveError("extension volume has less than 24 GiB free")
    return {"path": str(root), "free_bytes": shutil.disk_usage(ancestor).free}


def preflight() -> dict[str, object]:
    source_freeze()
    if verify_frozen_snapshot() != 39 or sha(GRAPH_FILE) != GRAPH_SHA:
        raise GatePArchiveError("frozen protocol or Graph differs")
    scientific = source_checks()
    runtime = runtime_checks()
    return {"gate_f_entries": 39, "scientific_sources": len(scientific),
            "runtime": runtime, "archive": _check_destination(ARCHIVE_BASE, "."),
            "backup": _check_destination(BACKUP_BASE, ".")}


def binding() -> dict[str, object]:
    freeze = source_freeze()
    return {"schema": "pds-extension-binding-v1", "experiment": "reviewer12-factorial-v1",
            "master_seed": MASTER_SEED, "rng_version": RNG_VERSION,
            "source_sha256": freeze["source_sha256"],
            "frozen_manifest_sha256": sha(MANIFEST), "original_graph_sha256": GRAPH_SHA,
            "profiles": [asdict(p) for p in profiles()],
            "cells": [asdict(c) for c in cells()],
            "expected_ids": list(expected_ids()), "learners_per_checkpoint": 20,
            "policies": list(POLICIES)}


def open_archive() -> ExtensionArchive:
    conf = binding()
    run_id = hashlib.sha256(canonical_bytes(conf)).hexdigest()
    return ExtensionArchive(ARCHIVE_BASE / run_id, BACKUP_BASE / run_id, conf)


def _environment(cell: Cell, decision: DecisionGraph, graph: int,
                 streams: Streams) -> tuple[EnvironmentGraph | None, dict[str, object] | None]:
    if cell.graph_mode == "NONE":
        return None, None
    if cell.graph_mode == "EXACT":
        return EnvironmentGraph(decision.nodes, decision.edges), None
    derived, record = transform(decision, cell.graph_mode, graph, streams)
    return derived, {"treatment": record.treatment, "seed": record.seed,
                     "operations": [asdict(op) for op in record.operations]}


def produce_checkpoint(profile: Profile, cell: Cell, graph: int, rep: int,
                       decision: DecisionGraph, environment: EnvironmentGraph | None,
                       streams: Streams, *, learners: int = 20) -> dict[str, object]:
    """Generate a full checkpoint; tests may inject a tiny explicit learner count."""
    if profile not in profiles() or cell not in cells() or not 1 <= graph <= 20 or not 1 <= rep <= 4:
        raise ContractError("checkpoint factors or coordinates differ")
    if ((cell.graph_mode == "NONE") != (environment is None)
            or environment is not None and environment.nodes != decision.nodes
            or cell.graph_mode == "EXACT" and environment is not None
            and environment.edges != decision.edges):
        raise ContractError("environment Graph mismatch")
    if not 1 <= learners <= 20:
        raise ContractError("invalid injected learner count")
    config = TransitionConfig(eta=profile.eta, noise_sd=profile.noise_sd)
    traces = []
    for learner_id in range(1, learners + 1):
        baseline = draw_baseline(decision.nodes, streams, graph, rep, learner_id, .20)
        observations = draw_observations(baseline.latent, streams, graph, rep,
                                         learner_id, profile.discrimination)
        mastery = estimate(observations)
        weak = estimated_weak(mastery)
        view = PolicyView(mastery, weak, decision)
        outcomes = {}
        for name in POLICIES:
            path = full_path(name, view)
            if name != "B1":
                diag = path_diagnostics(path, decision)
                if diag.direct_violations or diag.transitive_violations:
                    raise ContractError("Graph-aware path has prerequisite violation")
            actions = prefix(path, cell.budget)
            state = baseline.latent
            steps = []
            for step, studied in enumerate(actions.concepts):
                disturbance = event_disturbances(streams, graph, rep, learner_id,
                                                  step, studied, environment,
                                                  cell.environment, config.noise_sd)
                state = transition(state, studied, environment, baseline.parameters,
                                   cell.environment, disturbance, config)
                steps.append({"studied": studied, "disturbance": disturbance,
                              "state": dict(state.values)})
            outcome = evaluate(baseline.latent, state, actions)
            record = OutcomeRecord(cell.source_id, graph, rep, learner_id, name,
                                   cell.budget, outcome.primary, outcome.primary_reason,
                                   outcome.actual_actions, outcome.true_weak_count,
                                   len(weak.concepts))
            validate_outcome_record(record)
            outcomes[name] = {"path": list(path.concepts),
                              "actions": list(actions.concepts), "record": asdict(record),
                              "steps": steps, "final_state": dict(state.values)}
        reasons = {value["record"]["primary_reason"] for value in outcomes.values()}
        if len(reasons) != 1:
            raise ContractError("asymmetric paired primary missingness")
        traces.append({"learner_id": learner_id,
                       "baseline": dict(baseline.latent.values),
                       "parameters": {"learner_rate": baseline.parameters.learner_rate,
                                      "concept_learnability": dict(baseline.parameters.concept_learnability)},
                       "observations": {k: list(v) for k, v in observations.values.items()},
                       "mastery": dict(mastery.values), "estimated_weak": sorted(weak.concepts),
                       "policies": outcomes})
    return {"schema": "pds-extension-checkpoint-v1", "experiment": "reviewer12-factorial-v1",
            "profile": asdict(profile), "cell_id": cell.source_id,
            "environment": cell.environment, "graph_mode": cell.graph_mode,
            "budget": cell.budget, "graph_draw_id": graph, "replication_id": rep,
            "decision_graph_sha256": decision.hash(),
            "environment_graph_sha256": environment.hash() if environment else None,
            "master_seed": streams.master_seed, "traces": traces}


def run() -> dict[str, object]:
    preflight()
    archive = open_archive()
    decision = load_decision_graph(GRAPH_FILE, GRAPH_SHA)
    streams = Streams(MASTER_SEED)
    existing = archive.inspect()
    for chunk_id in existing:
        archive.backup(chunk_id)
    completed = len(existing)
    for profile in profiles():
        for cell in cells():
            for graph in range(1, 21):
                environment, graph_record = _environment(cell, decision, graph, streams)
                for rep in range(1, 5):
                    chunk_id = checkpoint_id(profile, cell, graph, rep)
                    if chunk_id in existing:
                        continue
                    _check_destination(ARCHIVE_BASE, ".")
                    _check_destination(BACKUP_BASE, ".")
                    payload = produce_checkpoint(profile, cell, graph, rep, decision,
                                                 environment, streams)
                    payload["chunk_id"] = chunk_id
                    if graph_record is not None:
                        payload["graph_transform"] = graph_record
                    archive.save(chunk_id, payload)
                    archive.backup(chunk_id)
                    completed += 1
                    if completed % 40 == 0:
                        print(json.dumps({"committed": completed, "total": 7200,
                                          "run_id": archive.run_id}), flush=True)
    completion_sha = archive.complete()
    return {"run_id": archive.run_id, "checkpoints": completed,
            "completion_sha256": completion_sha}


def analyze() -> dict[str, object]:
    preflight()
    archive = open_archive()
    archive.verify_completion()
    unit_rows = []
    summaries = []
    for profile in profiles():
        for cell in cells():
            by_contrast = {f"{a}-{b}": {} for a, b in CONTRASTS}
            eligible_count = 0
            for graph in range(1, 21):
                for rep in range(1, 5):
                    cid = checkpoint_id(profile, cell, graph, rep)
                    payload = archive.load_payload(cid)
                    if (payload.get("profile") != asdict(profile)
                            or payload.get("cell_id") != cell.source_id
                            or payload.get("graph_draw_id") != graph
                            or payload.get("replication_id") != rep
                            or len(payload.get("traces", ())) != 20):
                        raise ContractError("factorial checkpoint identity differs")
                    if {t["learner_id"] for t in payload["traces"]} != set(range(1, 21)):
                        raise ContractError("factorial learner identities differ")
                    values = {contrast: [] for contrast in by_contrast}
                    for trace in payload["traces"]:
                        policies = trace["policies"]
                        if set(policies) != set(POLICIES):
                            raise ContractError("factorial policy set differs")
                        records = {name: policies[name]["record"] for name in POLICIES}
                        counts = {record["true_weak_count"] for record in records.values()}
                        reasons = {record["primary_reason"] for record in records.values()}
                        missing = {record["primary"] is None for record in records.values()}
                        if len(counts) != 1 or len(reasons) != 1 or len(missing) != 1:
                            raise ContractError("factorial paired outcome asymmetry")
                        count = next(iter(counts))
                        if next(iter(missing)) != (count == 0):
                            raise ContractError("factorial invalid primary missingness")
                        if count == 0:
                            if reasons != {"EMPTY_BASELINE_TRUE_WEAK_SET"}:
                                raise ContractError("factorial missingness reason differs")
                            continue
                        if reasons != {None}:
                            raise ContractError("factorial nonmissing outcome has reason")
                        eligible_count += 1
                        for name, record in records.items():
                            value = record["primary"]
                            if not isinstance(value, (int, float)) or not math.isfinite(value) or not -1 <= value <= 1:
                                raise ContractError(f"factorial invalid primary for {name}")
                        for a, b in CONTRASTS:
                            values[f"{a}-{b}"].append(records[a]["primary"] - records[b]["primary"])
                    if not values["P-G-M"]:
                        raise ContractError("factorial replication lacks eligible learners")
                    for contrast, paired in values.items():
                        mean = math.fsum(paired) / len(paired)
                        by_contrast[contrast][(graph, rep)] = mean
                        unit_rows.append({"profile": profile.profile_id, "cell": cell.source_id,
                                          "environment": cell.environment, "graph_mode": cell.graph_mode,
                                          "budget": cell.budget, "graph": graph, "replication": rep,
                                          "contrast": contrast, "eligible": len(paired), "mean": mean})
            for contrast, units in by_contrast.items():
                if len(units) != 80:
                    raise ContractError("factorial cell lacks 80 units")
                if cell.graph_mode == "PARTIAL_HIGH9":
                    mean = math.fsum(math.fsum(units[(g, r)] for r in range(1, 5)) / 4
                                     for g in range(1, 21)) / 20
                    hierarchy = "G20"
                else:
                    mean = math.fsum(units.values()) / 80
                    hierarchy = "E80"
                summaries.append({"profile": profile.profile_id, "eta": profile.eta,
                                  "discrimination": profile.discrimination,
                                  "noise_sd": profile.noise_sd, "cell": cell.source_id,
                                  "environment": cell.environment, "graph_mode": cell.graph_mode,
                                  "budget": cell.budget, "contrast": contrast,
                                  "mean": mean, "hierarchy": hierarchy,
                                  "eligible_learners": eligible_count})
    if len(summaries) != 270 or len(unit_rows) != 21600:
        raise ContractError("factorial analysis inventory differs")
    return {"summary_rows": summaries, "unit_rows": unit_rows,
            "archive_complete_sha256": sha(archive.root / "complete.json")}


def write_analysis() -> dict[str, object]:
    data = analyze()
    archive = open_archive()
    output = {"schema": "reviewer12-factorial-analysis-v1",
              "archive_complete_sha256": data["archive_complete_sha256"],
              "summary_rows": data["summary_rows"], "unit_rows": data["unit_rows"],
              "uncertainty": "not estimated; descriptive point estimates only"}
    path = archive.root / "analysis.json"
    if path.exists():
        if path.read_bytes() != canonical_bytes(output):
            raise GatePArchiveError("factorial analysis differs from existing output")
    else:
        _write_once(path, output)
    return {"analysis_sha256": sha(path), "summary_rows": len(data["summary_rows"]),
            "upper_unit_rows": len(data["unit_rows"])}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=("preflight", "run", "analyze"))
    args = parser.parse_args()
    result = preflight() if args.command == "preflight" else run() if args.command == "run" else write_analysis()
    print(json.dumps(result, sort_keys=True), flush=True)


if __name__ == "__main__":
    main()
