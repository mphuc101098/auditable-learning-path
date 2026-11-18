"""Fail-closed operational binding for a future owner-approved Gate E launch."""

from __future__ import annotations

import hashlib
import hmac
import json
import ntpath
from pathlib import Path
from typing import Any


ARCHIVE_PARENT = Path("artifacts/SimulationV2/runs/2834b46361280021aa9aaa9d9827c752367b3d60cf4111b00b5d67c08eb3737e")
ARCHIVE_ROOT = ARCHIVE_PARENT / "research-study"
BACKUP_ROOT = ARCHIVE_PARENT / "backups"
OWNER_ATTESTATION_PATH = Path("artifacts/SimulationV2/run-bindings/2834b46361280021aa9aaa9d9827c752367b3d60cf4111b00b5d67c08eb3737e/GATE_E_OWNER_ATTESTATION.json")

# ISOLATED REVIEW CANDIDATE ONLY: the digest binds proposed, unissued bytes.
# This is not an owner approval; this module must not be installed.
APPROVED_ATTESTATION_SHA256: str | None = "e7922cc46bc365fda50007ba12a0853380a360e1fcdee9873085aa01ad234b1c"
_ATTESTATION_FIELDS = frozenset((
    "schema", "runner_sha256", "archive_parent", "archive_root", "backup_root", "run_id",
))
_REPARSE_POINT = 0x400


class LaunchBindingError(PermissionError):
    pass


def _hex_sha(value: object) -> bool:
    return isinstance(value, str) and len(value) == 64 and all(char in "0123456789abcdef" for char in value)


def _no_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    value: dict[str, Any] = {}
    for key, item in pairs:
        if key in value:
            raise LaunchBindingError("duplicate owner attestation key")
        value[key] = item
    return value


def _reject_redirection(path: Path) -> None:
    for component in (path, *path.parents):
        if not component.exists() and not component.is_symlink():
            continue
        if component.is_symlink():
            raise LaunchBindingError("redirected Gate E path")
        junction = getattr(component, "is_junction", None)
        if callable(junction) and junction():
            raise LaunchBindingError("redirected Gate E path")
        if getattr(component.lstat(), "st_file_attributes", 0) & _REPARSE_POINT:
            raise LaunchBindingError("redirected Gate E path")


def _check_directory(actual: Path, expected: Path, *, may_be_absent: bool = False) -> None:
    if not actual.is_absolute() or not expected.is_absolute():
        raise LaunchBindingError("Gate E path must be absolute")
    if ntpath.normcase(str(actual)) != ntpath.normcase(str(expected)):
        raise LaunchBindingError("Gate E path differs from owner-approved destination")
    _reject_redirection(actual)
    if actual.is_dir():
        resolved = actual.resolve(strict=True)
    elif may_be_absent and not actual.exists() and actual.parent.is_dir():
        resolved = actual.parent.resolve(strict=True) / actual.name
    else:
        raise LaunchBindingError("Gate E destination is missing or not a directory")
    if ntpath.normcase(str(resolved)) != ntpath.normcase(str(expected)):
        raise LaunchBindingError("Gate E destination resolves elsewhere")


def _owner_attestation() -> dict[str, str]:
    approved = APPROVED_ATTESTATION_SHA256
    if not _hex_sha(approved):
        raise LaunchBindingError("owner launch attestation is not approved")
    path = OWNER_ATTESTATION_PATH
    if not path.is_absolute() or not path.is_file():
        raise LaunchBindingError("owner launch attestation is missing")
    _reject_redirection(path)
    data = path.read_bytes()
    if len(data) > 16 * 1024 or not hmac.compare_digest(hashlib.sha256(data).hexdigest(), approved):
        raise LaunchBindingError("owner launch attestation SHA256 differs")
    try:
        value = json.loads(data, object_pairs_hook=_no_duplicate_keys)
    except (UnicodeDecodeError, ValueError, TypeError) as exc:
        raise LaunchBindingError("owner launch attestation is invalid JSON") from exc
    if (not isinstance(value, dict) or set(value) != _ATTESTATION_FIELDS
            or value["schema"] != "gate-e-owner-launch-v1"
            or not _hex_sha(value["runner_sha256"])
            or not _hex_sha(value["run_id"])):
        raise LaunchBindingError("owner launch attestation schema differs")
    expected_paths = {
        "archive_parent": ARCHIVE_PARENT,
        "archive_root": ARCHIVE_ROOT,
        "backup_root": BACKUP_ROOT,
    }
    for field, expected in expected_paths.items():
        if not isinstance(value[field], str) or ntpath.normcase(value[field]) != ntpath.normcase(str(expected)):
            raise LaunchBindingError("owner launch attestation path differs")
    return value


def verify_launch_binding(
    runner_file: Path,
    archive_parent: Path,
    backup_root: Path,
    *,
    archive_root: Path | None = None,
    run_id: str | None = None,
) -> dict[str, str]:
    """Verify approved bytes and destinations before any production sampling."""
    if (ARCHIVE_ROOT == BACKUP_ROOT or ARCHIVE_ROOT.is_relative_to(BACKUP_ROOT)
            or BACKUP_ROOT.is_relative_to(ARCHIVE_ROOT)):
        raise LaunchBindingError("research archive and backup roots overlap")
    attestation = _owner_attestation()
    if runner_file.name != "gate_e_runner.py" or not runner_file.is_file():
        raise LaunchBindingError("running Gate E source is missing")
    _reject_redirection(runner_file)
    actual_sha = hashlib.sha256(runner_file.read_bytes()).hexdigest()
    if not hmac.compare_digest(actual_sha, attestation["runner_sha256"]):
        raise LaunchBindingError("running Gate E source SHA256 differs")
    _check_directory(archive_parent, ARCHIVE_PARENT)
    _check_directory(backup_root, BACKUP_ROOT)
    _check_directory(archive_parent / "research-study", ARCHIVE_ROOT, may_be_absent=True)
    if archive_root is not None:
        _check_directory(archive_root, ARCHIVE_ROOT)
    if run_id is not None and not hmac.compare_digest(run_id, attestation["run_id"]):
        raise LaunchBindingError("Gate E run ID differs from owner attestation")
    return attestation
