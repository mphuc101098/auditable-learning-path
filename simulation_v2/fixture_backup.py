"""Write-once, checksum-verified backup of an existing archive; never runs a study."""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any

from .rng import canonical_bytes


class BackupError(RuntimeError):
    pass


SCHEMA = "simulation-v2-fixture-backup-v1"


@dataclass(frozen=True)
class BackupIdentity:
    binding_sha256: str
    protocol_sha256: str
    original_graph_sha256: str


def _hash(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _file_hash(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _new_file(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())


def _safe_relative(name: str) -> Path:
    if (not isinstance(name, str) or not name or "\\" in name or ":" in name
            or name.startswith("/") or any(part in ("", ".", "..") for part in name.split("/"))):
        raise BackupError("unsafe manifest path")
    return Path(*PurePosixPath(name).parts)


def _files(root: Path) -> list[dict[str, Any]]:
    if not root.is_dir() or root.is_symlink():
        raise BackupError("archive source is not a regular directory")
    files = []
    for path in sorted(root.rglob("*")):
        if path.is_symlink():
            raise BackupError("archive contains a symlink")
        if path.is_file():
            name = path.relative_to(root).as_posix()
            _safe_relative(name)
            files.append({"path": name, "size": path.stat().st_size, "sha256": _file_hash(path)})
    if not files:
        raise BackupError("archive source has no files")
    return files


def _binding_matches(archive: Path, identity: BackupIdentity) -> None:
    binding_path = archive / "binding.json"
    if not binding_path.is_file() or _file_hash(binding_path) != identity.binding_sha256:
        raise BackupError("archive source binding checksum mismatch")
    try:
        binding = json.loads(binding_path.read_bytes())
    except (ValueError, OSError) as exc:
        raise BackupError("archive source binding unreadable") from exc
    if (binding.get("frozen_protocol_sha256") != identity.protocol_sha256
            or binding.get("original_graph_sha256") != identity.original_graph_sha256):
        raise BackupError("archive protocol or Graph binding mismatch")


def _separate(source: Path, target: Path) -> None:
    a, b = source.resolve(), target.resolve()
    if a == b or a.is_relative_to(b) or b.is_relative_to(a) or target.is_symlink():
        raise BackupError("source and destination must be separate directories")


def _copy_checked(source: Path, target: Path, entries: list[dict[str, Any]]) -> None:
    for entry in entries:
        relative = _safe_relative(entry["path"])
        destination = target / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        temporary = destination.with_name(destination.name + ".partial")
        with (source / relative).open("rb") as input_stream, temporary.open("xb") as output_stream:
            shutil.copyfileobj(input_stream, output_stream, 1024 * 1024)
            output_stream.flush()
            os.fsync(output_stream.fileno())
        if temporary.stat().st_size != entry["size"] or _file_hash(temporary) != entry["sha256"]:
            raise BackupError("copied file checksum mismatch")
        temporary.rename(destination)


def _verify_files(root: Path, entries: Any) -> None:
    if not isinstance(entries, list) or not entries:
        raise BackupError("backup manifest is incomplete")
    expected: set[str] = set()
    for entry in entries:
        if (not isinstance(entry, dict) or set(entry) != {"path", "size", "sha256"}
                or type(entry["size"]) is not int or entry["size"] < 0
                or not isinstance(entry["sha256"], str) or not re.fullmatch(r"[0-9a-f]{64}", entry["sha256"])):
            raise BackupError("backup manifest file entry invalid")
        relative = _safe_relative(entry["path"])
        folded = entry["path"].casefold()
        if folded in expected:
            raise BackupError("duplicate manifest file path")
        expected.add(folded)
        path = root / relative
        if not path.is_file() or path.is_symlink() or path.stat().st_size != entry["size"]:
            raise BackupError("backup file missing or size changed")
        if _file_hash(path) != entry["sha256"]:
            raise BackupError("backup file checksum mismatch")
    actual = {path.relative_to(root).as_posix().casefold() for path in root.rglob("*") if path.is_file()}
    if actual != expected or any(path.is_symlink() for path in root.rglob("*")):
        raise BackupError("backup file set differs from manifest")


def _read_manifest(version: Path, identity: BackupIdentity, marker_name: str,
                   *, enforce_version_name: bool = True) -> dict[str, Any]:
    marker_path, manifest_path = version / marker_name, version / "manifest.json"
    if not marker_path.is_file() or not manifest_path.is_file():
        raise BackupError("completion marker or manifest missing")
    try:
        marker = json.loads(marker_path.read_bytes())
        manifest_bytes = manifest_path.read_bytes()
        manifest = json.loads(manifest_bytes)
    except (ValueError, OSError) as exc:
        raise BackupError("backup metadata unreadable") from exc
    if marker != {"manifest_sha256": _hash(manifest_bytes), "status": "COMPLETE"}:
        raise BackupError("completion marker checksum mismatch")
    if (not isinstance(manifest, dict) or set(manifest) != {"schema_version", "backup_id", "label",
            "binding_sha256", "protocol_sha256", "original_graph_sha256", "files"}
            or manifest["schema_version"] != SCHEMA
            or manifest["binding_sha256"] != identity.binding_sha256
            or manifest["protocol_sha256"] != identity.protocol_sha256
            or manifest["original_graph_sha256"] != identity.original_graph_sha256
            or not isinstance(manifest["backup_id"], str)
            or not re.fullmatch(r"[0-9a-f]{32}", manifest["backup_id"])
            or not isinstance(manifest["label"], str)
            or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", manifest["label"])):
        raise BackupError("backup manifest identity or schema mismatch")
    calculated = _hash(canonical_bytes({"label": manifest["label"], "files": manifest["files"],
        "binding_sha256": identity.binding_sha256}))[:32]
    if manifest["backup_id"] != calculated or (enforce_version_name and version.name != "fixture-" + calculated):
        raise BackupError("backup identifier mismatch")
    _verify_files(version / "archive", manifest["files"])
    _binding_matches(version / "archive", identity)
    extras = {p.name for p in version.iterdir()} - {"archive", "manifest.json", marker_name}
    if extras:
        raise BackupError("unexpected backup metadata files")
    return manifest


def verify_backup(version: Path, identity: BackupIdentity) -> dict[str, Any]:
    return _read_manifest(version, identity, "COMPLETE.json")


def backup_archive(source: Path, backup_root: Path, label: str, identity: BackupIdentity) -> Path:
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", label):
        raise BackupError("invalid backup label")
    _separate(source, backup_root)
    _binding_matches(source, identity)
    entries = _files(source)
    backup_id = _hash(canonical_bytes({"label": label, "files": entries,
        "binding_sha256": identity.binding_sha256}))[:32]
    name = "fixture-" + backup_id
    manifest = {"schema_version": SCHEMA, "backup_id": backup_id, "label": label,
                "binding_sha256": identity.binding_sha256,
                "protocol_sha256": identity.protocol_sha256,
                "original_graph_sha256": identity.original_graph_sha256, "files": entries}
    backup_root.mkdir(parents=True, exist_ok=True)
    stage, final = backup_root / ("." + name + ".partial"), backup_root / name
    if stage.exists() or final.exists():
        raise BackupError("duplicate backup identifier or existing version")
    stage.mkdir()
    try:
        _copy_checked(source, stage / "archive", entries)
        if _files(source) != entries:
            raise BackupError("source changed during backup")
        _new_file(stage / "manifest.json", canonical_bytes(manifest))
        _new_file(stage / "COMPLETE.json", canonical_bytes({
            "manifest_sha256": _file_hash(stage / "manifest.json"), "status": "COMPLETE"}))
        _read_manifest(stage, identity, "COMPLETE.json", enforce_version_name=False)
        if final.exists():
            raise BackupError("backup version appeared during commit")
        stage.rename(final)
        verify_backup(final, identity)
        return final
    except Exception as exc:
        if stage.exists() and not (stage / "FAILED.json").exists():
            _new_file(stage / "FAILED.json", canonical_bytes({"status": "FAILED", "type": type(exc).__name__}))
        raise


def verify_restore(version: Path, identity: BackupIdentity) -> dict[str, Any]:
    return _read_manifest(version, identity, "RESTORE_COMPLETE.json")


def restore_backup(version: Path, restore_root: Path, identity: BackupIdentity) -> Path:
    _separate(version, restore_root)
    manifest = verify_backup(version, identity)
    restore_root.mkdir(parents=True, exist_ok=True)
    name = "fixture-" + manifest["backup_id"]
    stage, final = restore_root / ("." + name + ".partial"), restore_root / name
    if stage.exists() or final.exists():
        raise BackupError("duplicate restore identifier or existing version")
    stage.mkdir()
    try:
        _copy_checked(version / "archive", stage / "archive", manifest["files"])
        _new_file(stage / "manifest.json", canonical_bytes(manifest))
        _new_file(stage / "RESTORE_COMPLETE.json", canonical_bytes({
            "manifest_sha256": _file_hash(stage / "manifest.json"), "status": "COMPLETE"}))
        _read_manifest(stage, identity, "RESTORE_COMPLETE.json", enforce_version_name=False)
        if verify_backup(version, identity) != manifest:
            raise BackupError("backup changed during restore")
        if final.exists():
            raise BackupError("restore version appeared during commit")
        stage.rename(final)
        verify_restore(final, identity)
        return final / "archive"
    except Exception as exc:
        if stage.exists() and not (stage / "FAILED.json").exists():
            _new_file(stage / "FAILED.json", canonical_bytes({"status": "FAILED", "type": type(exc).__name__}))
        raise
