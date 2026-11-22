"""Gate E production orchestration; activation requires a separately reviewed decision."""

from __future__ import annotations

import argparse
import hashlib
import hmac
import json
import ntpath
import os
import shutil
import sys
from pathlib import Path
from typing import Mapping, Sequence

from .experiment import FROZEN_ROOT, load_manifest, verify_frozen_snapshot
from .fixture_backup import BackupIdentity, backup_archive, verify_backup
from .gate_p_archive import GatePArchiveError
from .gate_p_plan import build_plan
from .gate_p_preflight import runtime_checks, source_checks
from .gate_e_launch_binding import verify_launch_binding
from .preexecution_outcome_archive import FrozenOutcomeArchive
from .preexecution_producer import SuppliedLearner, draw_input_for_cell, save_supplied_checkpoint
from .production_checkpoint_backup import (
    backup_checkpoint, check_research_backup_staging, prepare_backup_completion,
    verify_backup_completion,
)
from .rng import RNG_VERSION, Streams, canonical_bytes


ROOT = Path(__file__).resolve().parents[1]
GATE_P_MANIFEST = ROOT / "research_audit/phase_02c_gate_p/13_PREEXECUTION_MANIFEST.json"
STEP_03_MANIFEST = ROOT / "research_audit/phase_02e_final_integration/STEP_03_EVIDENCE_MANIFEST.json"
STEP_02_MANIFEST = ROOT / "research_audit/phase_02e_final_integration/STEP_02_EVIDENCE_MANIFEST.json"
STEP_03_REVIEW = ROOT / "research_audit/phase_02e_final_integration/independent_step03/STEP03_INDEPENDENT_VERIFICATION.md"
EXPECTED_REVIEW_SHA = "0e043f04923879fd48b3845d2018aafc374b36399d078a9f8b02a38d957d6a24"
BACKUP_ROOT = Path("artifacts/SimulationV2/runs/2834b46361280021aa9aaa9d9827c752367b3d60cf4111b00b5d67c08eb3737e/backups")
MIN_FREE_BYTES = 24 * 1024**3
ESTIMATED_CHECKPOINT_BYTES_HIGH = 7_261_580_480
SAME_VOLUME_MIN_FREE_BYTES = 4 * ESTIMATED_CHECKPOINT_BYTES_HIGH + MIN_FREE_BYTES
SOURCE_MANIFEST_PATH = Path("artifacts/SimulationV2/run-bindings/2834b46361280021aa9aaa9d9827c752367b3d60cf4111b00b5d67c08eb3737e/GATE_E_APPROVED_SOURCE_MANIFEST.json")
SOURCE_MANIFEST_DIGEST_ENV = "GATE_E_OWNER_APPROVED_SOURCE_MANIFEST_SHA256"


class GateEPreparationError(RuntimeError):
    pass


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _verify_imported_guard_identity() -> None:
    """Bind the imported guard to an independently owner-approved manifest digest."""
    approved = os.environ.get(SOURCE_MANIFEST_DIGEST_ENV)
    if (not isinstance(approved, str) or len(approved) != 64
            or any(char not in "0123456789abcdef" for char in approved)):
        raise GateEPreparationError("owner-approved source manifest digest is missing")
    manifest_path = SOURCE_MANIFEST_PATH
    if not manifest_path.is_absolute() or not manifest_path.is_file():
        raise GateEPreparationError("owner-approved source manifest is missing")
    for component in (manifest_path, *manifest_path.parents):
        if component.exists() and (component.is_symlink()
                                   or getattr(component, "is_junction", lambda: False)()
                                   or getattr(component.lstat(), "st_file_attributes", 0) & 0x400):
            raise GateEPreparationError("source manifest path is redirected")
    data = manifest_path.read_bytes()
    if len(data) > 16 * 1024 or not hmac.compare_digest(hashlib.sha256(data).hexdigest(), approved):
        raise GateEPreparationError("owner-approved source manifest SHA256 differs")

    def unique_keys(pairs: list[tuple[str, object]]) -> dict[str, object]:
        result: dict[str, object] = {}
        for key, value in pairs:
            if key in result:
                raise GateEPreparationError("duplicate source manifest key")
            result[key] = value
        return result

    try:
        manifest = json.loads(data, object_pairs_hook=unique_keys)
    except (UnicodeDecodeError, ValueError, TypeError) as exc:
        raise GateEPreparationError("source manifest is invalid JSON") from exc
    fields = {"schema", "runner_path", "runner_sha256", "guard_module_path", "guard_sha256"}
    if (not isinstance(manifest, dict) or set(manifest) != fields
            or manifest["schema"] != "gate-e-source-identity-v1"
            or any(not isinstance(manifest[field], str) for field in fields)):
        raise GateEPreparationError("source manifest schema differs")

    runner = Path(__file__).absolute()
    expected_guard = runner.with_name("gate_e_launch_binding.py")
    module = sys.modules.get(getattr(verify_launch_binding, "__module__", ""))
    module_path = getattr(module, "__file__", None)
    if (module is None or getattr(module, "verify_launch_binding", None) is not verify_launch_binding
            or not isinstance(module_path, str)):
        raise GateEPreparationError("imported guard module identity is missing")
    guard = Path(module_path)
    if (not guard.is_absolute() or not guard.is_file()
            or ntpath.normcase(str(guard)) != ntpath.normcase(str(expected_guard))
            or ntpath.normcase(manifest["runner_path"]) != ntpath.normcase(str(runner))
            or ntpath.normcase(manifest["guard_module_path"]) != ntpath.normcase(str(expected_guard))):
        raise GateEPreparationError("imported guard module location differs")
    for path in (runner, guard):
        for component in (path, *path.parents):
            if component.exists() and (component.is_symlink()
                                       or getattr(component, "is_junction", lambda: False)()
                                       or getattr(component.lstat(), "st_file_attributes", 0) & 0x400):
                raise GateEPreparationError("Gate E source path is redirected")
    if (not hmac.compare_digest(_sha(runner), manifest["runner_sha256"])
            or not hmac.compare_digest(_sha(guard), manifest["guard_sha256"])):
        raise GateEPreparationError("runner or imported guard source SHA256 differs")


def frozen_schedule() -> dict[str, object]:
    """Rebuild only identities; no graph, learner or outcome is generated."""
    plan = build_plan()
    if (plan["planned_cells"] != 98 or plan["planned_replication_checkpoints"] != 7840
            or plan["learners_per_checkpoint"] != 20 or len(plan["expected_ids"]) != 7840
            or len(set(plan["expected_ids"])) != 7840 or plan["master_seed"] != 20261014):
        raise GateEPreparationError("frozen checkpoint schedule or seed differs")
    return plan


def verify_reviewed_sources() -> dict[str, object]:
    if not STEP_03_REVIEW.is_file() or _sha(STEP_03_REVIEW) != EXPECTED_REVIEW_SHA:
        raise GateEPreparationError("Step 03 independent review is missing or its SHA256 differs")
    if verify_frozen_snapshot() != 39:
        raise GateEPreparationError("Gate F source inventory differs")
    scientific = source_checks()
    gate_p = json.loads(GATE_P_MANIFEST.read_bytes())
    if (len(gate_p["gate_p_source_hashes"]) != 9 or len(gate_p["graph_draws"]) != 100
            or gate_p["scientific_execution"] != "SIMULATION_V2_NOT_EXECUTED"
            or gate_p["rng"]["master_seed"] != 20261014
            or gate_p["rng"]["implementation_version"] != RNG_VERSION):
        raise GateEPreparationError("Gate P catalogue, RNG or execution status differs")
    for entry in (*gate_p["gate_p_source_hashes"], *gate_p["graph_draws"]):
        path = (ROOT / entry["path"]).resolve()
        if not path.is_relative_to(ROOT) or not path.is_file() or _sha(path) != entry["sha256"]:
            raise GateEPreparationError("Gate P source or Graph record hash differs")
    evidence = json.loads(STEP_03_MANIFEST.read_bytes())
    for relative, expected in evidence["new_source_sha256"].items():
        path = (ROOT / relative).resolve()
        if not path.is_relative_to(ROOT) or _sha(path) != expected:
            raise GateEPreparationError("reviewed Step 03 producer source differs")
    plan = frozen_schedule()
    if (plan["experiment_manifest_sha256"] != _sha(FROZEN_ROOT / "EXPERIMENT_MANIFEST.json")
            or plan["frozen_protocol_sha256"] != _sha(FROZEN_ROOT / "PROTOCOL_V2_FROZEN.md")
            or len(load_manifest()["cells"]) != 98):
        raise GateEPreparationError("frozen protocol or manifest binding differs")
    return {"gate_f": 39, "scientific_sources": len(scientific), "gate_p_sources": 9,
            "graph_records": 100, "step03_review_sha256": EXPECTED_REVIEW_SHA,
            "schedule_sha256": hashlib.sha256(canonical_bytes(plan["expected_ids"])).hexdigest()}


def check_resources(archive_parent: Path, backup_root: Path = BACKUP_ROOT,
                    *, free_bytes: object = None) -> dict[str, int]:
    if not archive_parent.is_dir() or not backup_root.is_dir():
        raise GateEPreparationError("archive parent or approved backup destination is missing")
    usage = shutil.disk_usage if free_bytes is None else free_bytes
    archive_free = usage(archive_parent).free
    backup_free = usage(backup_root).free
    same_volume = archive_parent.stat().st_dev == backup_root.stat().st_dev
    required = SAME_VOLUME_MIN_FREE_BYTES if same_volume else MIN_FREE_BYTES
    if archive_free < required or backup_free < required:
        raise GateEPreparationError("insufficient archive or backup disk capacity")
    evidence = json.loads(STEP_02_MANIFEST.read_bytes())
    identity = BackupIdentity(evidence["binding_sha256"], evidence["protocol_sha256"],
                              evidence["original_graph_sha256"])
    versions = sorted(backup_root.glob("fixture-*/COMPLETE.json"))
    if len(versions) < 2:
        raise GateEPreparationError("fewer than two completed fixture backup versions")
    for marker in versions:
        verify_backup(marker.parent, identity)
    return {"archive_free_bytes": archive_free, "backup_free_bytes": backup_free,
            "required_free_bytes": required, "same_volume": same_volume}


def preflight(archive_parent: Path, backup_root: Path = BACKUP_ROOT) -> dict[str, object]:
    _verify_imported_guard_identity()
    launch = verify_launch_binding(Path(__file__), archive_parent, backup_root)
    reviewed = verify_reviewed_sources()
    runtime = runtime_checks()
    resources = check_resources(archive_parent, backup_root)
    return {"status": "LAUNCH_BINDING_PREFLIGHT_ONLY", "reviewed": reviewed, "runtime": runtime,
            "resources": resources, "cpu_logical": os.cpu_count(),
            "planned_checkpoints": 7840, "execution_authorized": False,
            "run_id_verified": False,
            "owner_run_id": launch["run_id"]}


def fixture_checkpoint(archive: FrozenOutcomeArchive, cell_id: str,
                       graph_draw_id: int, replication_id: int,
                       supplied: Sequence[SuppliedLearner]) -> str:
    """Test-only dispatch: input records are injected, never sampled here."""
    if type(archive) is not FrozenOutcomeArchive:
        raise GateEPreparationError("fixture dispatch requires the frozen archive")
    _, cell, _ = archive._identity(cell_id, graph_draw_id, replication_id)
    return save_supplied_checkpoint(
        archive, cell_id, graph_draw_id, replication_id, supplied,
        archive.decision_graph, archive._environment_graph(cell, graph_draw_id),
    )


def fixture_checkpoint_with_backup(
    archive: FrozenOutcomeArchive, cell_id: str, graph_draw_id: int,
    replication_id: int, supplied: Sequence[SuppliedLearner], backup_root: Path,
) -> tuple[str, Path]:
    """Exercise ordered checkpoint-then-backup behavior on injected fixtures."""
    checkpoint_sha = fixture_checkpoint(archive, cell_id, graph_draw_id, replication_id, supplied)
    identity = BackupIdentity(
        _sha(archive.store.root / "binding.json"),
        archive.binding["frozen_protocol_sha256"], archive.original_graph_sha256,
    )
    label = f"{cell_id}-g{graph_draw_id:02}-r{replication_id:02}"
    version = backup_archive(archive.store.root, backup_root, label, identity)
    verify_backup(version, identity)
    return checkpoint_sha, version


def restart_snapshot(archive: FrozenOutcomeArchive) -> dict[str, object]:
    records = archive.inspect()
    if any((archive.store.root / "failures").glob("*.json")):
        raise GatePArchiveError("failed checkpoint requires manual disposition before restart")
    pending = tuple(checkpoint for checkpoint in archive.store.expected if checkpoint not in records)
    return {"completed": len(records), "pending": len(pending),
            "next_checkpoint": pending[0] if pending else None,
            "analysis_ready": not pending and (archive.store.root / "complete.json").is_file()}


def analysis_handoff_sha256(archive: FrozenOutcomeArchive,
                            backup_root: Path | None = None) -> str:
    """Return the marker identity only after local and two-version backup checks."""
    if not restart_snapshot(archive)["analysis_ready"]:
        raise GatePArchiveError("statistical handoff requires all frozen checkpoints")
    if backup_root is None or not isinstance(backup_root, Path) or not backup_root.is_absolute() or not backup_root.is_dir():
        raise GatePArchiveError("statistical handoff requires an explicit existing backup root")
    return verify_backup_completion(archive, backup_root)


def _run_checkpoints(
    archive: FrozenOutcomeArchive, backup_root: Path,
    fixtures: Mapping[str, Sequence[SuppliedLearner]] | None,
) -> dict[str, object]:
    """One control flow for fixed fixture inputs and the reviewed frozen schedule."""
    if type(archive) is not FrozenOutcomeArchive:
        raise GateEPreparationError("frozen archive required")
    if fixtures is None:
        _verify_imported_guard_identity()
        verify_launch_binding(Path(__file__), archive.store.root.parent, backup_root,
                              archive_root=archive.store.root, run_id=archive.run_id)
        preflight(archive.store.root.parent, backup_root)
    plan = frozen_schedule()
    expected = tuple(plan["expected_ids"])
    if fixtures is not None and (not fixtures or set(fixtures) - set(expected)):
        raise GateEPreparationError("fixture checkpoint IDs must belong to frozen schedule")
    selected = expected if fixtures is None else tuple(item for item in expected if item in fixtures)
    restart_snapshot(archive)
    check_research_backup_staging(archive, backup_root)
    committed = archive.inspect()
    # A crash after archive commit but before backup is recovered from the verified
    # committed bytes. No learner is regenerated and no checkpoint is overwritten.
    for chunk_id in committed:
        backup_checkpoint(archive, backup_root, chunk_id)
    for chunk_id in selected:
        if chunk_id in committed:
            continue
        cell_id, graph_part, rep_part = chunk_id.split("--")
        draw = int(graph_part[1:])
        rep = int(rep_part[1:])
        archive._identity(cell_id, draw, rep)
        required = (SAME_VOLUME_MIN_FREE_BYTES if fixtures is None
                    and archive.store.root.stat().st_dev == backup_root.stat().st_dev
                    else MIN_FREE_BYTES)
        if (shutil.disk_usage(archive.store.root).free < required
                or shutil.disk_usage(backup_root).free < required):
            raise GateEPreparationError("insufficient live archive or research backup capacity")
        try:
            if fixtures is not None:
                supplied = fixtures[chunk_id]
            else:
                cell = archive.cells[cell_id]
                streams = Streams(archive.binding["master_seed"])
                supplied = tuple(draw_input_for_cell(
                    cell, archive.decision_graph.nodes, streams, draw, rep, learner
                ) for learner in range(1, 21))
            checkpoint_sha = fixture_checkpoint(archive, cell_id, draw, rep, supplied)
        except Exception as exc:
            if not (archive.store.root / "chunks" / f"{chunk_id}.json").exists():
                archive.fail(cell_id, draw, rep, f"producer/checkpoint failure: {type(exc).__name__}")
            raise
        # Backup errors do not turn a committed checkpoint into a failed one.
        # Restart reuses the immutable committed bytes and completes both copies.
        backup_checkpoint(archive, backup_root, chunk_id)
        committed[chunk_id] = checkpoint_sha
    completed = len(archive.inspect())
    if completed == len(expected):
        prepare_backup_completion(archive, backup_root)
        if not (archive.store.root / "complete.json").exists():
            archive.complete()
        return {"completed": completed, "analysis_handoff_sha256":
                analysis_handoff_sha256(archive, backup_root), "status": "COMPLETE"}
    return {"completed": completed, "pending": len(expected) - completed,
            "analysis_handoff_sha256": None, "status": "INCOMPLETE_FIXTURE"}


def run_fixture_orchestration(
    archive: FrozenOutcomeArchive, backup_root: Path,
    fixtures: Mapping[str, Sequence[SuppliedLearner]],
) -> dict[str, object]:
    """Exercise production control flow using preconstructed learners only."""
    backup_root.mkdir(parents=True, exist_ok=True)
    return _run_checkpoints(archive, backup_root, fixtures)


def run_production(archive_parent: Path | None = None,
                   backup_root: Path = BACKUP_ROOT) -> None:
    if archive_parent is None:
        raise GateEPreparationError("archive parent is required")
    preflight(archive_parent, backup_root)
    archive = FrozenOutcomeArchive(archive_parent / "research-study")
    _run_checkpoints(archive, backup_root, None)


def main() -> None:
    parser = argparse.ArgumentParser(description="Simulation V2 Gate E production orchestration")
    parser.add_argument("mode", choices=("schedule", "preflight", "run"))
    parser.add_argument("--archive-parent", type=Path)
    args = parser.parse_args()
    if args.mode == "run":
        run_production(args.archive_parent)
    elif args.mode == "schedule":
        plan = frozen_schedule()
        print(json.dumps({"status": plan["status"], "cells": plan["planned_cells"],
                          "checkpoints": plan["planned_replication_checkpoints"],
                          "master_seed": plan["master_seed"]}))
    else:
        if args.archive_parent is None:
            parser.error("preflight requires --archive-parent")
        print(json.dumps(preflight(args.archive_parent)))


if __name__ == "__main__":
    main()
