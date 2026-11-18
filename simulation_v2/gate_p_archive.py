"""Write-once Gate P graph archive; no learner or outcome data is accepted."""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
from pathlib import Path
from typing import Any, Mapping

from .rng import canonical_bytes


class GatePArchiveError(RuntimeError):
    pass


SCHEMA_VERSION = "gate-p-graph-archive-v1"


def _digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _read_json(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_bytes())
    except (OSError, ValueError) as exc:
        raise GatePArchiveError(f"unreadable archive file: {path.name}") from exc
    if not isinstance(value, dict):
        raise GatePArchiveError(f"invalid archive object: {path.name}")
    return value


def _write_once(path: Path, value: Mapping[str, Any]) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    content = canonical_bytes(value)
    handle, temporary = tempfile.mkstemp(prefix=".gate-p-", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(handle, "wb") as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        try:
            os.link(temporary, path)
        except FileExistsError as exc:
            raise GatePArchiveError(f"write-once archive path already exists: {path.name}") from exc
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)
    return _digest(content)


class GraphArchive:
    def __init__(self, root: Path, binding: Mapping[str, Any]) -> None:
        self.root = root
        self.expected = tuple(binding["expected_ids"])
        if len(self.expected) != len(set(self.expected)) or not self.expected:
            raise GatePArchiveError("expected graph IDs must be unique and nonempty")
        self.binding = {"schema_version": SCHEMA_VERSION, **binding}
        self.binding_sha256 = _digest(canonical_bytes(self.binding))
        path = root / "binding.json"
        if path.exists():
            if _read_json(path) != self.binding:
                raise GatePArchiveError("frozen seed or archive binding changed")
        else:
            _write_once(path, self.binding)
        (root / "graph_variants").mkdir(exist_ok=True)
        (root / "failures").mkdir(exist_ok=True)
        self.inspect()

    def _record_path(self, record_id: str) -> Path:
        if record_id not in self.expected or "/" in record_id or "\\" in record_id:
            raise GatePArchiveError("unknown or unsafe graph record ID")
        return self.root / "graph_variants" / f"{record_id}.json"

    def _failure_path(self, record_id: str) -> Path:
        self._record_path(record_id)
        return self.root / "failures" / f"{record_id}.json"

    def _read_record(self, path: Path) -> tuple[str, dict[str, Any], str]:
        wrapper = _read_json(path)
        if set(wrapper) != {"record_id", "binding_sha256", "payload_sha256", "payload"}:
            raise GatePArchiveError("invalid graph record wrapper")
        record_id = wrapper["record_id"]
        if record_id not in self.expected or path.name != f"{record_id}.json":
            raise GatePArchiveError("unknown or duplicate graph record identifier")
        if wrapper["binding_sha256"] != self.binding_sha256:
            raise GatePArchiveError("graph record belongs to another frozen binding")
        payload = wrapper["payload"]
        if not isinstance(payload, dict) or payload.get("record_id") != record_id:
            raise GatePArchiveError("graph record payload ID mismatch")
        if wrapper["payload_sha256"] != _digest(canonical_bytes(payload)):
            raise GatePArchiveError("graph record payload checksum mismatch")
        return record_id, payload, _digest(path.read_bytes())

    def inspect(self) -> dict[str, str]:
        record_paths = sorted((self.root / "graph_variants").glob("*.json"))
        failure_paths = sorted((self.root / "failures").glob("*.json"))
        records: dict[str, str] = {}
        failures: set[str] = set()
        for path in record_paths:
            record_id, _payload, checksum = self._read_record(path)
            if record_id in records:
                raise GatePArchiveError("duplicate graph record identifier")
            records[record_id] = checksum
        for path in failure_paths:
            value = _read_json(path)
            record_id = value.get("record_id")
            if record_id not in self.expected or path.name != f"{record_id}.json" or value.get("binding_sha256") != self.binding_sha256:
                raise GatePArchiveError("invalid failure provenance")
            failure = value.get("failure")
            if not isinstance(failure, dict) or value.get("failure_sha256") != _digest(canonical_bytes(failure)):
                raise GatePArchiveError("failure provenance checksum mismatch")
            if record_id in failures or record_id in records:
                raise GatePArchiveError("failed graph draw replaced or duplicated")
            failures.add(record_id)
        marker = self.root / "complete.json"
        if marker.exists():
            expected_marker = {"schema_version": SCHEMA_VERSION, "binding_sha256": self.binding_sha256,
                               "record_sha256": records, "status": "COMPLETE"}
            if failures or set(records) != set(self.expected) or _read_json(marker) != expected_marker:
                raise GatePArchiveError("complete marker does not match verified graph records")
        return records

    def load(self, record_id: str) -> dict[str, Any]:
        _id, payload, _checksum = self._read_record(self._record_path(record_id))
        return payload

    def save(self, record_id: str, payload: Mapping[str, Any]) -> str:
        path = self._record_path(record_id)
        if (self.root / "complete.json").exists() or self._failure_path(record_id).exists():
            raise GatePArchiveError("completed or failed graph draw cannot be replaced")
        if payload.get("record_id") != record_id:
            raise GatePArchiveError("graph record ID mismatch")
        self.inspect()
        wrapper = {"record_id": record_id, "binding_sha256": self.binding_sha256,
                   "payload_sha256": _digest(canonical_bytes(payload)), "payload": dict(payload)}
        return _write_once(path, wrapper)

    def fail(self, record_id: str, cause: str) -> None:
        if not cause or self._record_path(record_id).exists() or (self.root / "complete.json").exists():
            raise GatePArchiveError("cannot replace a graph record or complete archive with failure")
        failure = {"cause": cause, "status": "FAILED"}
        _write_once(self._failure_path(record_id), {"record_id": record_id,
                    "binding_sha256": self.binding_sha256, "failure": failure,
                    "failure_sha256": _digest(canonical_bytes(failure))})

    def complete(self) -> str:
        records = self.inspect()
        if set(records) != set(self.expected) or any((self.root / "failures").glob("*.json")):
            raise GatePArchiveError("graph archive is incomplete or contains failed draws")
        marker = {"schema_version": SCHEMA_VERSION, "binding_sha256": self.binding_sha256,
                  "record_sha256": records, "status": "COMPLETE"}
        return _write_once(self.root / "complete.json", marker)
