"""Atomic fixture archival and hash verification interfaces."""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
from pathlib import Path
from typing import Any


class ArchiveError(RuntimeError):
    pass


def write_fixture_atomic(path: Path, payload: Any) -> str:
    if not path.resolve().is_relative_to(Path(tempfile.gettempdir()).resolve()):
        raise ArchiveError("fixture archive must stay in the OS temporary directory")
    path.parent.mkdir(parents=True, exist_ok=True)
    content = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode("utf-8")
    handle, temp_name = tempfile.mkstemp(prefix=".fixture-", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(handle, "wb") as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp_name, path)
    finally:
        if os.path.exists(temp_name):
            os.unlink(temp_name)
    return hashlib.sha256(content).hexdigest()


def verify_hash(path: Path, expected: str) -> None:
    if not path.exists() or hashlib.sha256(path.read_bytes()).hexdigest() != expected:
        raise ArchiveError("checksum mismatch")
