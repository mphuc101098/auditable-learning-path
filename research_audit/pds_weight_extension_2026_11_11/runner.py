"""Separate validation/held-out PDS extension; never touches the V2 archive."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
from pathlib import Path

from simulation_v2.experiment import verify_frozen_snapshot
from simulation_v2.gate_p_archive import GatePArchiveError, _write_once
from simulation_v2.gate_p_preflight import GRAPH_FILE, GRAPH_SHA, runtime_checks, source_checks
from simulation_v2.graph import EnvironmentGraph, load_decision_graph, transform
from simulation_v2.preexecution_producer import draw_input_for_cell
from simulation_v2.rng import RNG_VERSION, Streams, canonical_bytes

from analysis import cell_means
from archive import ExtensionArchive, sha
from bootstrap import BOOTSTRAP_SEED, bootstrap
from producer import produce_checkpoint
from schedule import MANIFEST, SPLIT_SEEDS, cells, checkpoints
from selection import WEIGHTS, choose_weight


ROOT = Path(__file__).resolve().parent
RELEASE_FILE = ROOT / "SOURCE_FREEZE.json"
SOURCE_FILES = ("archive.py", "analysis.py", "bootstrap.py", "producer.py", "runner.py", "schedule.py",
                "selection.py", "weighted_policy.py", "PROTOCOL_CANDIDATE.md")
ARCHIVE_BASE = Path("artifacts/SimulationV2/pds-weight-extension")
BACKUP_BASE = Path("artifacts/SimulationV2/pds-weight-extension-backups")
MIN_FREE_BYTES = 24 * 1024**3


def release_check() -> dict[str, object]:
    if not RELEASE_FILE.is_file():
        raise GatePArchiveError("extension source freeze manifest is missing")
    try:
        release = json.loads(RELEASE_FILE.read_bytes())
    except (OSError, ValueError) as exc:
        raise GatePArchiveError("extension source freeze manifest is unreadable") from exc
    if (not isinstance(release, dict)
            or set(release) != {"schema", "source_sha256", "frozen_manifest_sha256",
                                "original_graph_sha256", "validation_seed", "heldout_seed", "bootstrap_seed"}
            or release["schema"] != "pds-extension-source-freeze-v1"
            or set(release["source_sha256"]) != set(SOURCE_FILES)
            or release["frozen_manifest_sha256"] != sha(MANIFEST)
            or release["original_graph_sha256"] != GRAPH_SHA
            or release["validation_seed"] != SPLIT_SEEDS["validation"]
            or release["heldout_seed"] != SPLIT_SEEDS["heldout"]
            or release["bootstrap_seed"] != BOOTSTRAP_SEED):
        raise GatePArchiveError("extension source freeze schema or parameters differ")
    for name in SOURCE_FILES:
        if sha(ROOT / name) != release["source_sha256"][name]:
            raise GatePArchiveError(f"extension source differs from freeze: {name}")
    return release


def preflight() -> dict[str, object]:
    release_check()
    if verify_frozen_snapshot() != 39:
        raise GatePArchiveError("Gate F inventory differs")
    scientific = source_checks()
    runtime = runtime_checks()
    if sha(GRAPH_FILE) != GRAPH_SHA:
        raise GatePArchiveError("original Graph differs")
    if ARCHIVE_BASE.drive.upper() != "." or BACKUP_BASE.drive.upper() != ".":
        raise GatePArchiveError("extension archive/backup volume differs")
    for root in (ARCHIVE_BASE, BACKUP_BASE):
        for component in (root, *root.parents):
            if component.exists() and (component.is_symlink()
                                       or getattr(component, "is_junction", lambda: False)()
                                       or getattr(component.lstat(), "st_file_attributes", 0) & 0x400):
                raise GatePArchiveError("extension destination is redirected")
        ancestor = next((path for path in (root, *root.parents) if path.exists()), None)
        if ancestor is None or shutil.disk_usage(ancestor).free < MIN_FREE_BYTES:
            raise GatePArchiveError("insufficient extension archive or backup capacity")
    return {"gate_f": 39, "scientific_sources": len(scientific),
            "runtime": runtime, "graph_sha256": GRAPH_SHA,
            "archive_base": str(ARCHIVE_BASE), "backup_base": str(BACKUP_BASE)}


def binding(split: str, selection_sha: str | None = None) -> dict[str, object]:
    if split not in SPLIT_SEEDS or (split == "heldout" and selection_sha is None):
        raise GatePArchiveError("invalid extension split or missing frozen selection")
    ids = [f"{cell.cell_id}--g{graph:02}--r{rep:02}"
           for cell, graph, rep in checkpoints(split)]
    if len(ids) != 800 or len(set(ids)) != 800:
        raise GatePArchiveError("extension schedule differs")
    return {"schema": "pds-extension-binding-v1", "split": split,
            "master_seed": SPLIT_SEEDS[split], "rng_version": RNG_VERSION,
            "source_sha256": {name: sha(ROOT / name) for name in SOURCE_FILES},
            "frozen_manifest_sha256": sha(MANIFEST), "original_graph_sha256": GRAPH_SHA,
            "selection_sha256": selection_sha, "expected_ids": ids,
            "learners_per_checkpoint": 20, "weights": list(WEIGHTS) if split == "validation" else None}


def open_archive(split: str, selection_sha: str | None = None) -> ExtensionArchive:
    conf = binding(split, selection_sha)
    run_id = hashlib.sha256(canonical_bytes(conf)).hexdigest()
    return ExtensionArchive(ARCHIVE_BASE / run_id / split,
                            BACKUP_BASE / run_id / split, conf)


def selection_path(validation: ExtensionArchive) -> Path:
    return validation.root / "selection.json"


def selected_weight() -> tuple[float, str, ExtensionArchive]:
    validation = open_archive("validation")
    validation.verify_completion()
    path = selection_path(validation)
    if not path.is_file():
        raise GatePArchiveError("held-out split requires frozen validation selection")
    artifact = json.loads(path.read_bytes())
    if (artifact.get("schema") != "pds-selection-v1"
            or artifact.get("validation_complete_sha256") != sha(validation.root / "complete.json")
            or artifact.get("selected_weight") not in WEIGHTS
            or artifact.get("validation_binding_sha256") != validation.binding_sha):
        raise GatePArchiveError("validation selection identity differs")
    return artifact["selected_weight"], sha(path), validation


def analyze_validation() -> dict[str, object]:
    preflight()
    validation = open_archive("validation")
    means, audit = cell_means(validation, "validation", WEIGHTS)
    selected, summary = choose_weight(means)
    plan, intervals = bootstrap(audit, "validation", WEIGHTS)
    plan_path = validation.root / "bootstrap_plan.json"
    if plan_path.exists():
        if plan_path.read_bytes() != canonical_bytes(plan):
            raise GatePArchiveError("validation bootstrap plan differs")
    else:
        _write_once(plan_path, plan)
    value = {"schema": "pds-selection-v1", "selected_weight": selected,
             "validation_binding_sha256": validation.binding_sha,
             "validation_complete_sha256": sha(validation.root / "complete.json"),
             "cell_means": {str(alpha): means[alpha] for alpha in WEIGHTS},
             "summary": {str(alpha): summary[alpha] for alpha in WEIGHTS},
             "bootstrap_plan_sha256": sha(plan_path), "bootstrap_intervals": intervals,
             "audit": audit,
             "claim_boundary": "best within five weights, ten cells and frozen synthetic assumptions"}
    path = selection_path(validation)
    if path.exists():
        if path.read_bytes() != canonical_bytes(value):
            raise GatePArchiveError("existing validation selection differs")
    else:
        _write_once(path, value)
    return {"selected_weight": selected, "selection_sha256": sha(path), "audit": audit}


def run_split(split: str) -> dict[str, object]:
    preflight()
    if split == "validation":
        selected = None
        selection_sha = None
        weights = WEIGHTS
    elif split == "heldout":
        selected, selection_sha, _ = selected_weight()
        weights = tuple(alpha for alpha in WEIGHTS if alpha in {0.0, .35, selected})
    else:
        raise GatePArchiveError("unknown extension split")
    archive = open_archive(split, selection_sha)
    decision = load_decision_graph(GRAPH_FILE, GRAPH_SHA)
    manifest = json.loads(MANIFEST.read_bytes())
    factors = {item["cellId"]: item for item in manifest["cells"]}
    streams = Streams(SPLIT_SEEDS[split])
    existing = archive.inspect()
    for chunk_id in existing:
        archive.backup(chunk_id)
    generated = 0
    graph_cache: dict[tuple[str, int], tuple[EnvironmentGraph, object]] = {}
    for cell, graph, rep in checkpoints(split):
        chunk_id = f"{cell.cell_id}--g{graph:02}--r{rep:02}"
        if chunk_id in existing:
            continue
        if shutil.disk_usage(ARCHIVE_BASE).free < MIN_FREE_BYTES or shutil.disk_usage(BACKUP_BASE).free < MIN_FREE_BYTES:
            raise GatePArchiveError("extension disk headroom fell below 24 GiB")
        if cell.graph_mode == "NONE":
            environment = None
            graph_record = None
        elif cell.graph_mode == "EXACT":
            environment = EnvironmentGraph(decision.nodes, decision.edges)
            graph_record = None
        else:
            graph_key = (cell.graph_mode, graph)
            if graph_key not in graph_cache:
                graph_cache[graph_key] = transform(decision, cell.graph_mode, graph, streams)
            environment, graph_record = graph_cache[graph_key]
        supplied = tuple(draw_input_for_cell(factors[cell.source_cell_id], decision.nodes,
                                             streams, graph, rep, learner)
                         for learner in range(1, 21))
        payload = produce_checkpoint(cell, graph, rep, supplied, decision, environment,
                                     streams, weights=weights)
        payload["chunk_id"] = chunk_id
        if graph_record is not None:
            payload["graph_transform"] = {"treatment": graph_record.treatment,
                                          "seed": graph_record.seed,
                                          "operations": [{"operation": op.operation,
                                                          "edge": list(op.edge),
                                                          "accepted": op.accepted,
                                                          "reason": op.reason}
                                                         for op in graph_record.operations]}
        archive.save(chunk_id, payload)
        archive.backup(chunk_id)
        existing[chunk_id] = archive._check_chunk(chunk_id)
        generated += 1
        if generated % 20 == 0:
            print(json.dumps({"split": split, "committed": len(existing),
                              "total": len(archive.expected), "run_id": archive.run_id}), flush=True)
    archive.complete()
    return {"split": split, "run_id": archive.run_id,
            "committed": len(archive.expected), "new_checkpoints": generated,
            "completion_sha256": sha(archive.root / "complete.json")}


def analyze_heldout() -> dict[str, object]:
    preflight()
    selected, selection_sha, _ = selected_weight()
    archive = open_archive("heldout", selection_sha)
    weights = tuple(alpha for alpha in WEIGHTS if alpha in {0.0, .35, selected})
    means, audit = cell_means(archive, "heldout", weights)
    plan, intervals = bootstrap(audit, "heldout", weights)
    plan_path = archive.root / "bootstrap_plan.json"
    if plan_path.exists():
        if plan_path.read_bytes() != canonical_bytes(plan):
            raise GatePArchiveError("held-out bootstrap plan differs")
    else:
        _write_once(plan_path, plan)
    from selection import CELL_ENVIRONMENTS
    family = {env: sum(means[selected][cell] for cell, value in CELL_ENVIRONMENTS.items()
                       if value == env) / sum(value == env for value in CELL_ENVIRONMENTS.values())
              for env in ("A0", "B_WEAK", "B_STRONG")}
    overall = sum(means[selected].values()) / 10
    value = {"schema": "pds-heldout-report-v1", "selected_weight": selected,
             "selection_sha256": selection_sha,
             "heldout_binding_sha256": archive.binding_sha,
             "heldout_complete_sha256": sha(archive.root / "complete.json"),
             "cell_means": {str(alpha): means[alpha] for alpha in weights},
             "selected_overall_minus_gm": overall,
             "selected_environment_means_minus_gm": family,
             "bootstrap_plan_sha256": sha(plan_path), "bootstrap_intervals": intervals,
             "retained_validation_rule": bool(overall > 0 and all(value >= 0 for value in family.values())),
             "audit": audit,
             "scope": "conditional synthetic result; no observed learner effectiveness claim"}
    path = archive.root / "heldout_report.json"
    if path.exists():
        if path.read_bytes() != canonical_bytes(value):
            raise GatePArchiveError("existing held-out report differs")
    else:
        _write_once(path, value)
    return {"selected_weight": selected, "heldout_report_sha256": sha(path),
            "selected_overall_minus_gm": overall, "retained_validation_rule": value["retained_validation_rule"]}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=("preflight", "run-validation", "analyze-validation",
                                            "run-heldout", "analyze-heldout"))
    args = parser.parse_args()
    if args.command == "preflight":
        result = preflight()
    elif args.command == "run-validation":
        result = run_split("validation")
    elif args.command == "analyze-validation":
        result = analyze_validation()
    elif args.command == "run-heldout":
        result = run_split("heldout")
    else:
        result = analyze_heldout()
    print(json.dumps(result, sort_keys=True), flush=True)


if __name__ == "__main__":
    main()
