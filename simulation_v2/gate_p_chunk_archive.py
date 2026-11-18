"""Pre-execution write-once chunk storage contract, disconnected from study execution."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any, Mapping

from .gate_p_archive import GatePArchiveError, _write_once
from .rng import canonical_bytes


def _hash(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class StudyChunkArchive:
    def __init__(self, root: Path, binding: Mapping[str, Any]) -> None:
        self.root = root
        self.binding = {"schema_version": "gate-p-study-chunks-v1", **binding}
        self.expected = tuple(self.binding["expected_ids"])
        if not self.expected or len(set(self.expected)) != len(self.expected):
            raise GatePArchiveError("study chunk IDs must be unique and nonempty")
        if any(not isinstance(item, str) or not re.fullmatch(r"[A-Za-z0-9_-]+", item) for item in self.expected):
            raise GatePArchiveError("unsafe study chunk ID")
        self.binding_sha256 = _hash(canonical_bytes(self.binding))
        root.mkdir(parents=True, exist_ok=True)
        binding_path = root / "binding.json"
        if binding_path.exists():
            if json.loads(binding_path.read_bytes()) != self.binding:
                raise GatePArchiveError("study source, seed or chunk schedule binding changed")
        else:
            _write_once(binding_path, self.binding)
        (root / "chunks").mkdir(exist_ok=True)
        (root / "failures").mkdir(exist_ok=True)
        self.inspect()

    def _path(self, chunk_id: str, failure: bool = False) -> Path:
        if chunk_id not in self.expected:
            raise GatePArchiveError("unknown study chunk ID")
        return self.root / ("failures" if failure else "chunks") / f"{chunk_id}.json"

    def inspect(self) -> dict[str, str]:
        records: dict[str, str] = {}
        for path in sorted((self.root / "chunks").glob("*.json")):
            wrapper_bytes = path.read_bytes()
            wrapper = json.loads(wrapper_bytes)
            chunk_id = wrapper.get("chunk_id")
            if chunk_id not in self.expected or path.name != f"{chunk_id}.json" or chunk_id in records:
                raise GatePArchiveError("unknown or duplicate study chunk")
            if wrapper.get("binding_sha256") != self.binding_sha256:
                raise GatePArchiveError("study chunk binding changed")
            payload = wrapper.get("payload")
            if not isinstance(payload, dict) or payload.get("chunk_id") != chunk_id or wrapper.get("payload_sha256") != _hash(canonical_bytes(payload)):
                raise GatePArchiveError("study chunk checksum or ID mismatch")
            records[chunk_id] = _hash(wrapper_bytes)
        failures = set()
        for path in sorted((self.root / "failures").glob("*.json")):
            value = json.loads(path.read_bytes())
            chunk_id = value.get("chunk_id")
            failure = value.get("failure")
            if (chunk_id not in self.expected or path.name != f"{chunk_id}.json" or
                    chunk_id in records or chunk_id in failures or
                    value.get("binding_sha256") != self.binding_sha256 or
                    not isinstance(failure, dict) or value.get("failure_sha256") != _hash(canonical_bytes(failure))):
                raise GatePArchiveError("failure provenance missing or a failed chunk was replaced")
            failures.add(chunk_id)
        marker = self.root / "complete.json"
        if marker.exists():
            expected = {"binding_sha256": self.binding_sha256, "record_sha256": records, "status": "COMPLETE"}
            if failures or set(records) != set(self.expected) or json.loads(marker.read_bytes()) != expected:
                raise GatePArchiveError("study complete marker does not match checked chunks")
        return records

    def save(self, chunk_id: str, payload: Mapping[str, Any]) -> str:
        path = self._path(chunk_id)
        if (self.root / "complete.json").exists() or self._path(chunk_id, failure=True).exists():
            raise GatePArchiveError("completed or failed study chunk cannot be replaced")
        if payload.get("chunk_id") != chunk_id:
            raise GatePArchiveError("study chunk ID mismatch")
        self.inspect()
        wrapper = {"chunk_id": chunk_id, "binding_sha256": self.binding_sha256,
                   "payload": dict(payload), "payload_sha256": _hash(canonical_bytes(payload))}
        return _write_once(path, wrapper)

    def fail(self, chunk_id: str, cause: str) -> None:
        if not cause or self._path(chunk_id).exists() or (self.root / "complete.json").exists():
            raise GatePArchiveError("cannot replace existing chunk or completed archive")
        failure = {"cause": cause, "status": "FAILED"}
        _write_once(self._path(chunk_id, failure=True), {"chunk_id": chunk_id,
                    "binding_sha256": self.binding_sha256, "failure": failure,
                    "failure_sha256": _hash(canonical_bytes(failure))})

    def complete(self) -> str:
        records = self.inspect()
        if set(records) != set(self.expected) or any((self.root / "failures").glob("*.json")):
            raise GatePArchiveError("study chunk archive incomplete or failed")
        return _write_once(self.root / "complete.json",
                           {"binding_sha256": self.binding_sha256, "record_sha256": records, "status": "COMPLETE"})
