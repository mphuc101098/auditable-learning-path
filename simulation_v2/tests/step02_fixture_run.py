"""Run the approved off-volume exercise using fixed artificial vectors only."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from simulation_v2.fixture_backup import (BackupIdentity, backup_archive, restore_backup,
                                           verify_backup, verify_restore)
from simulation_v2.preexecution_outcome_archive import FrozenOutcomeArchive
from simulation_v2.preexecution_vector_adapter import save_learner_vectors
from simulation_v2.rng import canonical_bytes
from simulation_v2.tests.test_preexecution_vector_adapter import DECISION_GRAPH, production_vectors


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--backup-root", type=Path, required=True)
    parser.add_argument("--restore-root", type=Path, required=True)
    parser.add_argument("--evidence", type=Path, required=True)
    args = parser.parse_args()
    if args.source.exists() or args.evidence.exists():
        raise FileExistsError("fixture source or evidence already exists; never overwrite")
    archive = FrozenOutcomeArchive(args.source)
    save_learner_vectors(archive, "V2-001", 1, 1, production_vectors(), DECISION_GRAPH, None)
    cell = archive.cells["V2-003"]
    environment = archive._environment_graph(cell, 1)
    save_learner_vectors(archive, "V2-003", 1, 1,
                         production_vectors(empty=True, family="B_WEAK"), DECISION_GRAPH, environment)
    archive.fail("V2-005", 1, 1, "fixed artificial failure for backup retention test")
    source_records = archive.inspect()
    identity = BackupIdentity(archive.store.binding_sha256,
                              archive.binding["frozen_protocol_sha256"],
                              archive.original_graph_sha256)
    first = backup_archive(args.source, args.backup_root, "step02-fixed-v1", identity)
    second = backup_archive(args.source, args.backup_root, "step02-fixed-v2", identity)
    first_manifest = verify_backup(first, identity)
    second_manifest = verify_backup(second, identity)
    restored = restore_backup(first, args.restore_root, identity)
    restored_manifest = verify_restore(restored.parent, identity)
    reopened = FrozenOutcomeArchive(restored)
    if reopened.inspect() != source_records or first_manifest["files"] != restored_manifest["files"]:
        raise RuntimeError("fixture archive changed during backup/restore")
    for cell_id in ("V2-001", "V2-003"):
        if archive.load_checkpoint(cell_id, 1, 1) != reopened.load_checkpoint(cell_id, 1, 1):
            raise RuntimeError("learner-policy rows changed during restore")
    if not (restored / "failures/V2-005--g01--r01.json").is_file():
        raise RuntimeError("failure evidence was not restored")
    empty_rows = reopened.load_checkpoint("V2-003", 1, 1)
    if len(empty_rows) != 140 or any(row.primary is not None for row in empty_rows):
        raise RuntimeError("empty true-weak missingness changed during restore")
    evidence = {
        "schema_version": "step02-fixture-evidence-v1",
        "scope": "fixed-artificial-fixture-only",
        "status": "BACKUP_AND_RESTORE_VERIFIED",
        "source_archive": str(args.source.resolve()),
        "backup_versions": [str(first.resolve()), str(second.resolve())],
        "restore_archive": str(restored.resolve()),
        "binding_sha256": identity.binding_sha256,
        "protocol_sha256": identity.protocol_sha256,
        "original_graph_sha256": identity.original_graph_sha256,
        "backup_ids": [first_manifest["backup_id"], second_manifest["backup_id"]],
        "backup_manifest_sha256": [sha(first / "manifest.json"), sha(second / "manifest.json")],
        "restore_manifest_sha256": sha(restored.parent / "manifest.json"),
        "file_count": len(first_manifest["files"]),
        "file_bytes": sum(entry["size"] for entry in first_manifest["files"]),
        "file_manifest": first_manifest["files"],
        "checkpoint_ids": sorted(source_records),
        "outcome_rows": sum(len(archive.load_checkpoint(cell_id, 1, 1)) for cell_id in ("V2-001", "V2-003")),
        "empty_baseline_rows": len(empty_rows),
        "failure_records": ["V2-005--g01--r01"],
        "simulation_v2_executed": False,
    }
    args.evidence.parent.mkdir(parents=True, exist_ok=True)
    with args.evidence.open("xb") as stream:
        stream.write(canonical_bytes(evidence))
    print(json.dumps({key: evidence[key] for key in (
        "status", "backup_ids", "file_count", "file_bytes", "checkpoint_ids",
        "outcome_rows", "empty_baseline_rows")}, sort_keys=True))


if __name__ == "__main__":
    main()
