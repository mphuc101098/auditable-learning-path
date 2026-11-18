"""Fail-closed gate and fingerprint checks for final thesis experiments."""

from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path


class ProtocolGateError(RuntimeError):
    """Raised when a final experiment is not authorized by frozen artifacts."""


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def begin_one_shot_final_run(
    output_root: Path,
    *,
    protocol_version: str,
    freeze_sha256: str,
) -> Path:
    """Atomically consume the single authorized held-out-test execution."""

    output_root.mkdir(parents=True, exist_ok=True)
    lock_path = output_root / "FINAL_RUN_ATTEMPT.json"
    payload = {
        "lane": "RQ1",
        "protocolVersion": protocol_version,
        "freezeSha256": freeze_sha256,
        "status": "STARTED",
        "startedAt": _utc_now(),
        "policy": "one-shot; FAILED and COMPLETE attempts cannot be rerun",
    }
    try:
        with lock_path.open("x", encoding="utf-8") as handle:
            json.dump(payload, handle, indent=2, ensure_ascii=False)
            handle.write("\n")
    except FileExistsError as error:
        raise ProtocolGateError(
            f"RQ1 final-run attempt already exists and cannot be rerun: {lock_path}"
        ) from error
    return lock_path


def finish_one_shot_final_run(
    lock_path: Path,
    *,
    status: str,
    details: dict[str, object] | None = None,
) -> None:
    normalized = status.strip().upper()
    if normalized not in {"COMPLETE", "FAILED"}:
        raise ValueError("final-run status must be COMPLETE or FAILED")
    payload = json.loads(lock_path.read_text(encoding="utf-8"))
    if payload.get("status") != "STARTED":
        raise ProtocolGateError("final-run attempt is not in STARTED state")
    payload["status"] = normalized
    payload["finishedAt"] = _utc_now()
    payload["details"] = details or {}
    lock_path.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def verify_fingerprint(path: Path, expected_sha256: str) -> str:
    if not path.is_file():
        raise ProtocolGateError(f"required artifact is missing: {path}")
    actual = sha256_file(path)
    expected = expected_sha256.strip().lower()
    if actual != expected:
        raise ProtocolGateError(
            f"fingerprint mismatch for {path}: expected {expected}, got {actual}"
        )
    return actual


def _freeze_field(text: str, field: str) -> str:
    match = re.search(rf"^{re.escape(field)}:\s*(.+?)\s*$", text, flags=re.MULTILINE)
    if not match:
        raise ProtocolGateError(f"freeze record has no {field!r} field")
    return match.group(1).replace("`", "").replace("**", "").strip()


def _assert_lane_final_execution_allowed(
    research_root: Path,
    lane: str,
    *,
    require_rq2_authorization: bool = True,
) -> str:
    normalized_lane = lane.strip().upper()
    if normalized_lane not in {"RQ1", "RQ2"}:
        raise ValueError(f"unsupported research lane: {lane}")

    lane_root = research_root / normalized_lane.lower()
    freeze_path = lane_root / f"{normalized_lane}_PROTOCOL_FREEZE.md"
    registry_path = lane_root / (
        "rq2_protocol_manifest.json"
        if normalized_lane == "RQ2"
        else f"{normalized_lane.lower()}_experiment_registry.json"
    )
    if not freeze_path.is_file():
        raise ProtocolGateError(f"{normalized_lane} freeze record is missing: {freeze_path}")
    if not registry_path.is_file():
        raise ProtocolGateError(f"{normalized_lane} registry is missing: {registry_path}")

    freeze_text = freeze_path.read_text(encoding="utf-8")
    freeze_lane = _freeze_field(freeze_text, "Lane").upper()
    freeze_status = _freeze_field(freeze_text, "Status")
    freeze_version = _freeze_field(freeze_text, "Protocol version")
    if freeze_lane != normalized_lane:
        raise ProtocolGateError(
            f"lane mismatch: expected {normalized_lane}, freeze declares {freeze_lane}"
        )
    if freeze_status != "FROZEN":
        raise ProtocolGateError(
            f"{normalized_lane} protocol is not FROZEN "
            f"(status={freeze_status}, version={freeze_version})"
        )
    if re.search(r"^- \[ \]", freeze_text, flags=re.MULTILINE):
        raise ProtocolGateError(
            f"{normalized_lane} freeze record still has an unresolved checklist item"
        )
    if "CANDIDATE_NOT_FROZEN" in freeze_text or "REPRODUCIBLE_NOT_EXPERT_FROZEN" in freeze_text:
        raise ProtocolGateError(
            f"{normalized_lane} freeze record still contains a candidate marker"
        )

    registry = json.loads(registry_path.read_text(encoding="utf-8"))
    registry_lane = str(registry.get("lane", "")).upper()
    registry_status = str(registry.get("protocolStatus", ""))
    registry_version = str(registry.get("protocolVersion", ""))
    if registry_lane != normalized_lane:
        raise ProtocolGateError(
            f"lane mismatch: expected {normalized_lane}, registry declares {registry_lane or 'MISSING'}"
        )
    if registry_status != "FROZEN":
        raise ProtocolGateError(
            f"{normalized_lane} registry is not FROZEN (status={registry_status})"
        )
    if registry_version != freeze_version:
        raise ProtocolGateError(
            f"{normalized_lane} protocol version mismatch: "
            f"freeze={freeze_version}, registry={registry_version}"
        )
    if normalized_lane == "RQ2":
        manifest_sha = _freeze_field(freeze_text, "Protocol manifest SHA")
        verify_fingerprint(registry_path, manifest_sha)
        binding = registry.get("freezeBinding")
        if not isinstance(binding, dict):
            raise ProtocolGateError("RQ2 protocol manifest has no freezeBinding object")
        artifacts = binding.get("artifacts")
        required_keys = binding.get("requiredArtifactKeys")
        if not isinstance(artifacts, dict) or not isinstance(required_keys, list):
            raise ProtocolGateError("RQ2 freezeBinding artifacts are invalid")
        missing_keys = {str(key) for key in required_keys} - set(artifacts)
        if missing_keys:
            raise ProtocolGateError(
                f"RQ2 freezeBinding is missing required artifacts: {sorted(missing_keys)}"
            )
        repo_root = research_root.parent
        for name in required_keys:
            artifact = artifacts.get(str(name))
            if not isinstance(artifact, dict):
                raise ProtocolGateError(f"RQ2 artifact {name} has invalid metadata")
            raw_path = artifact.get("path")
            expected_sha = artifact.get("sha256")
            if not isinstance(raw_path, str) or not isinstance(expected_sha, str):
                raise ProtocolGateError(f"RQ2 artifact {name} has an invalid path or SHA")
            candidate = Path(raw_path)
            resolved = candidate if candidate.is_absolute() else repo_root / candidate
            verify_fingerprint(resolved, expected_sha)
        if require_rq2_authorization:
            authorization_path = lane_root / "STEP_05_AUTHORIZATION.json"
            if not authorization_path.is_file():
                raise ProtocolGateError(
                    f"RQ2 STEP 05 authorization is missing: {authorization_path}"
                )
            authorization = json.loads(authorization_path.read_text(encoding="utf-8"))
            if authorization.get("status") != "AUTHORIZED":
                raise ProtocolGateError("RQ2 STEP 05 authorization is not AUTHORIZED")
            if authorization.get("protocolVersion") != freeze_version:
                raise ProtocolGateError("RQ2 STEP 05 authorization protocol version mismatch")
            if authorization.get("protocolManifestSha256") != manifest_sha:
                raise ProtocolGateError("RQ2 STEP 05 authorization manifest SHA mismatch")
    return freeze_version


def assert_rq1_final_execution_allowed(research_root: Path) -> str:
    """Authorize RQ1 only from an independently frozen RQ1 record."""

    return _assert_lane_final_execution_allowed(research_root, "RQ1")


def _json_shape(value: object) -> object:
    """Normalize tuples and numeric containers to their JSON representation."""

    return json.loads(json.dumps(value, sort_keys=True))


def validate_rq1_freeze_binding(
    repo_root: Path,
    *,
    configuration: dict[str, object],
    execution_contract: dict[str, object],
    runtime: dict[str, str],
) -> tuple[str, str]:
    """Validate every executable RQ1 decision against immutable fingerprints."""

    lane_root = repo_root / "final_research" / "rq1"
    freeze_path = lane_root / "RQ1_PROTOCOL_FREEZE.md"
    registry_path = lane_root / "rq1_experiment_registry.json"
    version = assert_rq1_final_execution_allowed(repo_root / "final_research")
    freeze_text = freeze_path.read_text(encoding="utf-8")
    registry = json.loads(registry_path.read_text(encoding="utf-8"))
    binding = registry.get("freezeBinding")
    if not isinstance(binding, dict):
        raise ProtocolGateError("RQ1 registry has no freezeBinding object")

    artifacts = binding.get("artifacts")
    if not isinstance(artifacts, dict):
        raise ProtocolGateError("RQ1 freeze binding has no artifacts object")
    required_artifacts = {
        "dataset": "Dataset SHA",
        "normativeProtocol": "Normative protocol SHA",
        "orchestrator": "Orchestrator SHA",
        "training": "Training SHA",
        "methods": "Methods SHA",
        "evaluation": "Evaluation SHA",
        "gate": "Gate SHA",
        "requirements": "Requirements SHA",
        "splitManifest": "Split manifest SHA",
        "dataValidation": "Data validation SHA",
        "pfaLeakageAudit": "PFA leakage audit SHA",
        "dryRunManifest": "Dry-run manifest SHA",
        "dryRunValidation": "Dry-run validation SHA",
    }
    for name, freeze_field in required_artifacts.items():
        artifact = artifacts.get(name)
        if not isinstance(artifact, dict):
            raise ProtocolGateError(f"RQ1 freeze binding is missing artifact {name}")
        relative_path = artifact.get("path")
        expected_sha256 = artifact.get("sha256")
        if not isinstance(relative_path, str) or not isinstance(expected_sha256, str):
            raise ProtocolGateError(f"RQ1 artifact {name} has an invalid path or SHA")
        markdown_sha = _freeze_field(freeze_text, freeze_field)
        if markdown_sha != expected_sha256:
            raise ProtocolGateError(
                f"RQ1 {name} SHA differs between freeze and registry"
            )
        verify_fingerprint(repo_root / relative_path, expected_sha256)

    expected_configuration = binding.get("selectedConfiguration")
    if _json_shape(configuration) != _json_shape(expected_configuration):
        raise ProtocolGateError("RQ1 final configuration differs from frozen selection")
    expected_contract = binding.get("executionContract")
    if _json_shape(execution_contract) != _json_shape(expected_contract):
        raise ProtocolGateError("RQ1 execution contract differs from frozen protocol")
    expected_runtime = binding.get("runtime")
    if _json_shape(runtime) != _json_shape(expected_runtime):
        raise ProtocolGateError(
            f"RQ1 runtime differs from freeze: expected {expected_runtime}, got {runtime}"
        )
    return version, sha256_file(freeze_path)


def assert_rq2_final_execution_allowed(research_root: Path) -> str:
    """Authorize RQ2 only from an independently frozen RQ2 record."""

    return _assert_lane_final_execution_allowed(research_root, "RQ2")


def validate_rq2_freeze_binding(research_root: Path) -> str:
    """Validate the frozen RQ2 protocol without granting Step 05 execution."""

    return _assert_lane_final_execution_allowed(
        research_root,
        "RQ2",
        require_rq2_authorization=False,
    )


def assert_final_execution_allowed(protocol_dir: Path) -> str:
    """Legacy global gate retained for preliminary tooling compatibility.

    New final RQ1/RQ2 orchestrators must call their lane-specific gate.
    """
    freeze_path = protocol_dir / "PROTOCOL_FREEZE.md"
    registry_path = protocol_dir / "experiment_registry.json"
    if not freeze_path.is_file() or not registry_path.is_file():
        raise ProtocolGateError("protocol freeze record or registry is missing")

    freeze_text = freeze_path.read_text(encoding="utf-8")
    freeze_status = _freeze_field(freeze_text, "Status")
    freeze_version = _freeze_field(freeze_text, "Protocol version")
    if freeze_status != "FROZEN":
        raise ProtocolGateError(
            f"protocol is not FROZEN (status={freeze_status}, version={freeze_version})"
        )
    if re.search(r"^- \[ \]", freeze_text, flags=re.MULTILINE):
        raise ProtocolGateError("freeze record still has an unresolved checklist item")
    if "CANDIDATE_NOT_FROZEN" in freeze_text or "REPRODUCIBLE_NOT_EXPERT_FROZEN" in freeze_text:
        raise ProtocolGateError("freeze record still contains a candidate marker")

    registry = json.loads(registry_path.read_text(encoding="utf-8"))
    registry_status = str(registry.get("protocolStatus", ""))
    registry_version = str(registry.get("protocolVersion", ""))
    if registry_status != "FROZEN":
        raise ProtocolGateError(f"registry is not FROZEN (status={registry_status})")
    if registry_version != freeze_version:
        raise ProtocolGateError(
            f"protocol version mismatch: freeze={freeze_version}, registry={registry_version}"
        )
    return freeze_version
