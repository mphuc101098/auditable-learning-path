"""Write-once, two-version backup of committed research checkpoints."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

from .gate_p_archive import GatePArchiveError, _write_once
from .preexecution_outcome_archive import FrozenOutcomeArchive
from .rng import canonical_bytes


VERSIONS = ("v1", "v2")


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _copy_once(source: Path, destination: Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists():
        if _sha(destination) != _sha(source):
            raise GatePArchiveError("research backup differs from committed archive")
        return
    pending = destination.with_name(f".{destination.name}.pending")
    if pending.exists():
        raise GatePArchiveError("interrupted research backup requires manual disposition")
    with pending.open("xb") as stream:
        stream.write(source.read_bytes())
        stream.flush()
        os.fsync(stream.fileno())
    try:
        os.link(pending, destination)
    except FileExistsError as exc:
        raise GatePArchiveError("research backup write-once collision") from exc
    pending.unlink()


def _version_root(archive: FrozenOutcomeArchive, backup_root: Path, version: str) -> Path:
    if version not in VERSIONS:
        raise GatePArchiveError("unknown research backup version")
    return backup_root / f"research-{archive.run_id}" / version


def _committed_chunk_sha(archive: FrozenOutcomeArchive, chunk_id: str) -> str:
    if chunk_id not in archive.store.expected:
        raise GatePArchiveError("checkpoint is outside the frozen schedule")
    path = archive.store.root / "chunks" / f"{chunk_id}.json"
    if not path.is_file():
        raise GatePArchiveError("checkpoint is not committed")
    data = path.read_bytes()
    wrapper = json.loads(data)
    payload = wrapper.get("payload")
    if (wrapper.get("chunk_id") != chunk_id
            or wrapper.get("binding_sha256") != archive.store.binding_sha256
            or not isinstance(payload, dict)
            or wrapper.get("payload_sha256") != hashlib.sha256(canonical_bytes(payload)).hexdigest()):
        raise GatePArchiveError("committed checkpoint wrapper differs")
    archive._validate_payload(payload)
    return hashlib.sha256(data).hexdigest()


def _receipt(archive: FrozenOutcomeArchive, chunk_id: str,
             version: str, chunk_sha: str) -> dict[str, str]:
    return {"schema": "research-checkpoint-backup-v1", "run_id": archive.run_id,
            "chunk_id": chunk_id, "binding_sha256": _sha(archive.store.root / "binding.json"),
            "chunk_sha256": chunk_sha, "version": version,
            "orchestration_sha256": _sha(Path(__file__).with_name("gate_e_runner.py")),
            "backup_code_sha256": _sha(Path(__file__))}


def _read_receipt(path: Path) -> object:
    try:
        return json.loads(path.read_bytes())
    except (OSError, ValueError) as exc:
        raise GatePArchiveError("research checkpoint receipt is unreadable") from exc


def check_research_backup_staging(archive: FrozenOutcomeArchive, backup_root: Path) -> None:
    for version in VERSIONS:
        root = _version_root(archive, backup_root, version)
        if root.exists() and list(root.rglob("*.pending")):
            raise GatePArchiveError("interrupted research backup requires manual disposition")


def verify_checkpoint_backup(archive: FrozenOutcomeArchive, backup_root: Path,
                             chunk_id: str) -> tuple[str, str]:
    chunk_sha = _committed_chunk_sha(archive, chunk_id)
    source_binding = archive.store.root / "binding.json"
    source_chunk = archive.store.root / "chunks" / f"{chunk_id}.json"
    result: dict[str, str] = {}
    for version in VERSIONS:
        root = _version_root(archive, backup_root, version)
        binding = root / "binding.json"
        chunk = root / "checkpoints" / f"{chunk_id}.json"
        receipt = root / "receipts" / f"{chunk_id}.json"
        if not binding.is_file() or not chunk.is_file() or not receipt.is_file():
            raise GatePArchiveError("research checkpoint backup is incomplete")
        if _sha(binding) != _sha(source_binding) or _sha(chunk) != chunk_sha:
            raise GatePArchiveError("research checkpoint backup checksum differs")
        expected = _receipt(archive, chunk_id, version, chunk_sha)
        if _read_receipt(receipt) != expected:
            raise GatePArchiveError("research checkpoint receipt differs")
        result[version] = _sha(receipt)
    return result["v1"], result["v2"]


def backup_checkpoint(archive: FrozenOutcomeArchive, backup_root: Path,
                      chunk_id: str) -> tuple[str, str]:
    chunk_sha = _committed_chunk_sha(archive, chunk_id)
    source_binding = archive.store.root / "binding.json"
    source_chunk = archive.store.root / "chunks" / f"{chunk_id}.json"
    for version in VERSIONS:
        root = _version_root(archive, backup_root, version)
        binding = root / "binding.json"
        chunk = root / "checkpoints" / f"{chunk_id}.json"
        receipt = root / "receipts" / f"{chunk_id}.json"
        _copy_once(source_binding, binding)
        _copy_once(source_chunk, chunk)
        expected = _receipt(archive, chunk_id, version, chunk_sha)
        if receipt.exists():
            if _read_receipt(receipt) != expected:
                raise GatePArchiveError("research checkpoint receipt differs")
        else:
            _write_once(receipt, expected)
    return verify_checkpoint_backup(archive, backup_root, chunk_id)


def verify_research_backups(archive: FrozenOutcomeArchive, backup_root: Path) -> int:
    records = archive.inspect()
    check_research_backup_staging(archive, backup_root)
    for version in VERSIONS:
        root = _version_root(archive, backup_root, version)
        if root.exists():
            receipts = {path.stem for path in (root / "receipts").glob("*.json")}
            chunks = {path.stem for path in (root / "checkpoints").glob("*.json")}
            if receipts != set(records) or chunks != set(records):
                raise GatePArchiveError("research backup inventory differs from committed checkpoints")
    for chunk_id in records:
        verify_checkpoint_backup(archive, backup_root, chunk_id)
    return len(records)


def _completion_value(archive: FrozenOutcomeArchive) -> dict[str, object]:
    records = archive.inspect()
    if set(records) != set(archive.store.expected):
        raise GatePArchiveError("cannot complete backup of incomplete study")
    return {"binding_sha256": archive.store.binding_sha256,
            "record_sha256": records, "status": "COMPLETE"}


def prepare_backup_completion(archive: FrozenOutcomeArchive, backup_root: Path) -> str:
    """Commit both backup markers before committing the local complete marker."""
    value = _completion_value(archive)
    verify_research_backups(archive, backup_root)
    expected_bytes = canonical_bytes(value)
    local_marker = archive.store.root / "complete.json"
    if local_marker.exists() and local_marker.read_bytes() != expected_bytes:
        raise GatePArchiveError("local completion marker differs from backup inventory")
    for version in VERSIONS:
        target = _version_root(archive, backup_root, version) / "complete.json"
        if target.exists():
            if target.read_bytes() != expected_bytes:
                raise GatePArchiveError("research completion backup differs")
        else:
            _write_once(target, value)
        if target.read_bytes() != expected_bytes:
            raise GatePArchiveError("research completion backup differs")
    return hashlib.sha256(expected_bytes).hexdigest()


def verify_backup_completion(archive: FrozenOutcomeArchive, backup_root: Path) -> str:
    """Read-only handoff check; missing completion evidence is never repaired here."""
    marker = archive.store.root / "complete.json"
    if not marker.is_file() or marker.read_bytes() != canonical_bytes(_completion_value(archive)):
        raise GatePArchiveError("statistical handoff requires a valid local completion marker")
    if verify_research_backups(archive, backup_root) != len(archive.store.expected):
        raise GatePArchiveError("statistical handoff requires every research backup")
    for version in VERSIONS:
        target = _version_root(archive, backup_root, version) / "complete.json"
        if not target.is_file() or target.read_bytes() != marker.read_bytes():
            raise GatePArchiveError("statistical handoff requires both complete research backups")
    return _sha(marker)
