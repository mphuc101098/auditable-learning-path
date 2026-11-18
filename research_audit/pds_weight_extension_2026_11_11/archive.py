"""Write-once extension checkpoints and two byte-verified backup copies."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Mapping

from simulation_v2.gate_p_archive import GatePArchiveError, _write_once
from simulation_v2.production_checkpoint_backup import _copy_once
from simulation_v2.rng import canonical_bytes


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class ExtensionArchive:
    def __init__(self, root: Path, backup_root: Path, binding: Mapping[str, object]) -> None:
        self.root = root
        self.backup_root = backup_root
        self.binding = dict(binding)
        self.expected = tuple(self.binding.get("expected_ids", ()))
        if (self.binding.get("schema") != "pds-extension-binding-v1"
                or not self.expected or len(set(self.expected)) != len(self.expected)
                or any(not isinstance(item, str) or not item.startswith("PDS-")
                       or "/" in item or "\\" in item or ".." in item for item in self.expected)):
            raise GatePArchiveError("invalid extension binding or checkpoint identities")
        self.binding_sha = hashlib.sha256(canonical_bytes(self.binding)).hexdigest()
        self.run_id = self.binding_sha
        self.root.mkdir(parents=True, exist_ok=True)
        self.backup_root.mkdir(parents=True, exist_ok=True)
        self.binding_path = self.root / "binding.json"
        if self.binding_path.exists():
            if self.binding_path.read_bytes() != canonical_bytes(self.binding):
                raise GatePArchiveError("extension binding differs from committed run")
        else:
            _write_once(self.binding_path, self.binding)
        (self.root / "chunks").mkdir(exist_ok=True)
        (self.root / "failures").mkdir(exist_ok=True)
        self.inspect()

    def _chunk_path(self, chunk_id: str) -> Path:
        if chunk_id not in self.expected:
            raise GatePArchiveError("unknown extension checkpoint")
        return self.root / "chunks" / f"{chunk_id}.json"

    def _check_chunk(self, chunk_id: str) -> str:
        path = self._chunk_path(chunk_id)
        raw = path.read_bytes()
        wrapper = json.loads(raw)
        payload = wrapper.get("payload")
        if (wrapper.get("chunk_id") != chunk_id
                or wrapper.get("binding_sha256") != self.binding_sha
                or not isinstance(payload, dict)
                or payload.get("chunk_id") != chunk_id
                or payload.get("schema") != "pds-extension-checkpoint-v1"
                or wrapper.get("payload_sha256") != hashlib.sha256(canonical_bytes(payload)).hexdigest()):
            raise GatePArchiveError("extension checkpoint content or binding differs")
        return hashlib.sha256(raw).hexdigest()

    def load_payload(self, chunk_id: str) -> dict[str, object]:
        self._check_chunk(chunk_id)
        return json.loads(self._chunk_path(chunk_id).read_bytes())["payload"]

    def inspect(self) -> dict[str, str]:
        if list((self.root / "failures").glob("*.json")):
            raise GatePArchiveError("failed extension checkpoint requires manual disposition")
        files = list((self.root / "chunks").glob("*.json"))
        if any(path.stem not in self.expected for path in files):
            raise GatePArchiveError("unexpected extension checkpoint")
        records = {path.stem: self._check_chunk(path.stem) for path in files}
        marker = self.root / "complete.json"
        if marker.exists():
            if set(records) != set(self.expected) or json.loads(marker.read_bytes()) != self._completion_value(records):
                raise GatePArchiveError("extension completion marker differs")
        return records

    def save(self, chunk_id: str, payload: Mapping[str, object]) -> str:
        path = self._chunk_path(chunk_id)
        if path.exists() or (self.root / "complete.json").exists():
            raise GatePArchiveError("extension checkpoint is immutable")
        if payload.get("chunk_id") != chunk_id or payload.get("schema") != "pds-extension-checkpoint-v1":
            raise GatePArchiveError("extension checkpoint payload identity differs")
        wrapper = {"chunk_id": chunk_id, "binding_sha256": self.binding_sha,
                   "payload_sha256": hashlib.sha256(canonical_bytes(payload)).hexdigest(),
                   "payload": dict(payload)}
        _write_once(path, wrapper)
        return self._check_chunk(chunk_id)

    def backup(self, chunk_id: str) -> None:
        digest = self._check_chunk(chunk_id)
        for version in ("v1", "v2"):
            target = self.backup_root / version
            if len(str(target / "chunks" / f".{chunk_id}.json.pending")) >= 240:
                raise GatePArchiveError("extension backup path exceeds conservative Windows length")
            _copy_once(self.binding_path, target / "binding.json")
            _copy_once(self._chunk_path(chunk_id), target / "chunks" / f"{chunk_id}.json")
            receipt = {"schema": "pds-extension-backup-v1", "version": version,
                       "run_id": self.run_id, "chunk_id": chunk_id,
                       "binding_sha256": sha(self.binding_path), "chunk_sha256": digest}
            receipt_path = target / "receipts" / f"{chunk_id}.json"
            if receipt_path.exists():
                if receipt_path.read_bytes() != canonical_bytes(receipt):
                    raise GatePArchiveError("extension backup receipt differs")
            else:
                _write_once(receipt_path, receipt)
            if (sha(target / "binding.json") != sha(self.binding_path)
                    or sha(target / "chunks" / f"{chunk_id}.json") != digest
                    or receipt_path.read_bytes() != canonical_bytes(receipt)):
                raise GatePArchiveError("extension backup verification failed")

    def verify_backups(self, records: Mapping[str, str] | None = None) -> None:
        records = self.inspect() if records is None else records
        for version in ("v1", "v2"):
            target = self.backup_root / version
            if (not (target / "binding.json").is_file()
                    or sha(target / "binding.json") != sha(self.binding_path)
                    or {path.stem for path in (target / "chunks").glob("*.json")} != set(records)
                    or {path.stem for path in (target / "receipts").glob("*.json")} != set(records)):
                raise GatePArchiveError("extension backup inventory differs")
            for chunk_id, digest in records.items():
                receipt = target / "receipts" / f"{chunk_id}.json"
                if (sha(target / "chunks" / f"{chunk_id}.json") != digest
                        or json.loads(receipt.read_bytes()) != {
                            "schema": "pds-extension-backup-v1", "version": version,
                            "run_id": self.run_id, "chunk_id": chunk_id,
                            "binding_sha256": sha(self.binding_path), "chunk_sha256": digest}):
                    raise GatePArchiveError("extension backup checksum or receipt differs")

    def _completion_value(self, records: Mapping[str, str]) -> dict[str, object]:
        return {"schema": "pds-extension-complete-v1", "run_id": self.run_id,
                "binding_sha256": self.binding_sha, "record_sha256": dict(records),
                "status": "COMPLETE"}

    def complete(self) -> str:
        records = self.inspect()
        if set(records) != set(self.expected):
            raise GatePArchiveError("extension archive is incomplete")
        self.verify_backups(records)
        marker = self._completion_value(records)
        for version in ("v1", "v2"):
            target = self.backup_root / version / "complete.json"
            if target.exists() and target.read_bytes() != canonical_bytes(marker):
                raise GatePArchiveError("extension backup completion marker differs")
            if not target.exists():
                _write_once(target, marker)
        local = self.root / "complete.json"
        if not local.exists():
            _write_once(local, marker)
        self.verify_completion()
        return sha(local)

    def verify_completion(self) -> None:
        records = self.inspect()
        if set(records) != set(self.expected):
            raise GatePArchiveError("extension archive incomplete")
        self.verify_backups(records)
        marker = canonical_bytes(self._completion_value(records))
        if (not (self.root / "complete.json").is_file()
                or (self.root / "complete.json").read_bytes() != marker):
            raise GatePArchiveError("local extension completion marker missing or changed")
        for version in ("v1", "v2"):
            target = self.backup_root / version / "complete.json"
            if not target.is_file() or target.read_bytes() != marker:
                raise GatePArchiveError("extension backup completion marker missing or changed")
