from __future__ import annotations

import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from research_plan.final_experiments.protocol_gate import (
    ProtocolGateError,
    assert_final_execution_allowed,
    assert_rq1_final_execution_allowed,
    assert_rq2_final_execution_allowed,
    begin_one_shot_final_run,
    finish_one_shot_final_run,
    sha256_file,
    validate_rq1_freeze_binding,
    validate_rq2_freeze_binding,
    verify_fingerprint,
)


class ProtocolGateTests(unittest.TestCase):
    @staticmethod
    def _write_bound_rq1_gate(root: Path) -> tuple[dict[str, object], dict[str, object], dict[str, str]]:
        lane_root = root / "final_research" / "rq1"
        lane_root.mkdir(parents=True)
        artifact_names = {
            "dataset": ("data.csv", "Dataset SHA"),
            "normativeProtocol": ("protocol.md", "Normative protocol SHA"),
            "orchestrator": ("orchestrator.py", "Orchestrator SHA"),
            "training": ("training.py", "Training SHA"),
            "methods": ("methods.py", "Methods SHA"),
            "evaluation": ("evaluation.py", "Evaluation SHA"),
            "gate": ("gate.py", "Gate SHA"),
            "requirements": ("requirements.txt", "Requirements SHA"),
            "splitManifest": ("split.json", "Split manifest SHA"),
            "dataValidation": ("validation.json", "Data validation SHA"),
            "pfaLeakageAudit": ("audit.json", "PFA leakage audit SHA"),
            "dryRunManifest": ("dry-run.json", "Dry-run manifest SHA"),
            "dryRunValidation": ("dry-run-validation.json", "Dry-run validation SHA"),
        }
        artifacts: dict[str, dict[str, str]] = {}
        freeze_lines = ["Lane: `RQ1`", "Protocol version: `1.0.0`", "Status: **FROZEN**"]
        for key, (name, field) in artifact_names.items():
            path = root / name
            path.write_text(f"{key}\n", encoding="utf-8")
            digest = sha256_file(path)
            artifacts[key] = {"path": name, "sha256": digest}
            freeze_lines.append(f"{field}: `{digest}`")
        configuration: dict[str, object] = {"pfa": {"selected_c": 1.0}}
        contract: dict[str, object] = {"bootstrap": {"replicates": 1000}}
        runtime = {"python": "3.12.10", "numpy": "2.3.5"}
        (lane_root / "RQ1_PROTOCOL_FREEZE.md").write_text(
            "\n".join(freeze_lines) + "\n",
            encoding="utf-8",
        )
        (lane_root / "rq1_experiment_registry.json").write_text(
            json.dumps(
                {
                    "lane": "RQ1",
                    "protocolVersion": "1.0.0",
                    "protocolStatus": "FROZEN",
                    "freezeBinding": {
                        "artifacts": artifacts,
                        "selectedConfiguration": configuration,
                        "executionContract": contract,
                        "runtime": runtime,
                    },
                }
            ),
            encoding="utf-8",
        )
        return configuration, contract, runtime

    @staticmethod
    def _write_lane_gate(
        root: Path,
        *,
        lane: str,
        status: str,
        version: str = "1.0.0",
    ) -> None:
        lane_root = root / lane.lower()
        lane_root.mkdir(parents=True)
        registry_name = (
            "rq2_protocol_manifest.json"
            if lane == "RQ2"
            else f"{lane.lower()}_experiment_registry.json"
        )
        registry = lane_root / registry_name
        registry.write_text(
            json.dumps(
                {
                    "lane": lane,
                    "protocolVersion": version,
                    "protocolStatus": status,
                    "freezeBinding": {
                        "requiredArtifactKeys": [],
                        "artifacts": {},
                    } if lane == "RQ2" else None,
                }
            ),
            encoding="utf-8",
        )
        manifest_line = (
            f"Protocol manifest SHA: `{sha256_file(registry)}`\n"
            if lane == "RQ2"
            else ""
        )
        (lane_root / f"{lane}_PROTOCOL_FREEZE.md").write_text(
            f"Lane: `{lane}`\nProtocol version: `{version}`\nStatus: **{status}**\n{manifest_line}",
            encoding="utf-8",
        )

    def test_rq1_gate_passes_when_rq2_is_blocked(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self._write_lane_gate(root, lane="RQ1", status="FROZEN")
            self._write_lane_gate(root, lane="RQ2", status="BLOCKED")
            self.assertEqual(assert_rq1_final_execution_allowed(root), "1.0.0")

    def test_rq2_gate_fails_when_only_rq1_is_frozen(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self._write_lane_gate(root, lane="RQ1", status="FROZEN")
            self._write_lane_gate(root, lane="RQ2", status="BLOCKED")
            with self.assertRaisesRegex(ProtocolGateError, "RQ2 protocol is not FROZEN"):
                assert_rq2_final_execution_allowed(root)

    def test_rq2_gate_consumes_protocol_manifest_and_rejects_bound_artifact_drift(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            lane_root = root / "rq2"
            lane_root.mkdir(parents=True)
            artifact = root / "state-transformer.py"
            artifact.write_text("frozen\n", encoding="utf-8")
            manifest = lane_root / "rq2_protocol_manifest.json"
            manifest.write_text(
                json.dumps(
                    {
                        "lane": "RQ2",
                        "protocolVersion": "2.0.0",
                        "protocolStatus": "FROZEN",
                        "freezeBinding": {
                            "requiredArtifactKeys": ["learnerStateTransformer"],
                            "artifacts": {
                                "learnerStateTransformer": {
                                    "path": str(artifact),
                                    "sha256": sha256_file(artifact),
                                }
                            }
                        },
                    }
                ),
                encoding="utf-8",
            )
            (lane_root / "RQ2_PROTOCOL_FREEZE.md").write_text(
                "Lane: `RQ2`\n"
                "Protocol version: `2.0.0`\n"
                "Status: **FROZEN**\n"
                f"Protocol manifest SHA: `{sha256_file(manifest)}`\n",
                encoding="utf-8",
            )
            manifest_sha = sha256_file(manifest)
            (lane_root / "STEP_05_AUTHORIZATION.json").write_text(
                json.dumps(
                    {
                        "status": "AUTHORIZED",
                        "protocolVersion": "2.0.0",
                        "protocolManifestSha256": manifest_sha,
                    }
                ),
                encoding="utf-8",
            )
            self.assertEqual(assert_rq2_final_execution_allowed(root), "2.0.0")
            artifact.write_text("drifted\n", encoding="utf-8")
            with self.assertRaisesRegex(ProtocolGateError, "fingerprint mismatch"):
                assert_rq2_final_execution_allowed(root)

    def test_rq2_frozen_binding_passes_but_final_execution_requires_step05_authorization(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self._write_lane_gate(root, lane="RQ2", status="FROZEN", version="2.0.0")
            self.assertEqual(validate_rq2_freeze_binding(root), "2.0.0")
            with self.assertRaisesRegex(ProtocolGateError, "STEP 05 authorization"):
                assert_rq2_final_execution_allowed(root)

    def test_lane_gate_rejects_wrong_lane_metadata(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self._write_lane_gate(root, lane="RQ1", status="FROZEN")
            registry = root / "rq1" / "rq1_experiment_registry.json"
            payload = json.loads(registry.read_text(encoding="utf-8"))
            payload["lane"] = "RQ2"
            registry.write_text(json.dumps(payload), encoding="utf-8")
            with self.assertRaisesRegex(ProtocolGateError, "lane mismatch"):
                assert_rq1_final_execution_allowed(root)

    def test_blocked_protocol_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "PROTOCOL_FREEZE.md").write_text(
                "Protocol version: `1.0.0-candidate.2`\nStatus: **BLOCKED**\n",
                encoding="utf-8",
            )
            (root / "experiment_registry.json").write_text(
                json.dumps(
                    {
                        "protocolVersion": "1.0.0-candidate.2",
                        "protocolStatus": "BLOCKED",
                    }
                ),
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ProtocolGateError, "not FROZEN"):
                assert_final_execution_allowed(root)

    def test_frozen_protocol_requires_matching_registry(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "PROTOCOL_FREEZE.md").write_text(
                "Protocol version: `1.0.0`\nStatus: **FROZEN**\n",
                encoding="utf-8",
            )
            (root / "experiment_registry.json").write_text(
                json.dumps({"protocolVersion": "1.0.1", "protocolStatus": "FROZEN"}),
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ProtocolGateError, "version mismatch"):
                assert_final_execution_allowed(root)

    def test_frozen_matching_protocol_passes(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "PROTOCOL_FREEZE.md").write_text(
                "Protocol version: `1.0.0`\nStatus: **FROZEN**\n",
                encoding="utf-8",
            )
            (root / "experiment_registry.json").write_text(
                json.dumps({"protocolVersion": "1.0.0", "protocolStatus": "FROZEN"}),
                encoding="utf-8",
            )
            self.assertEqual(assert_final_execution_allowed(root), "1.0.0")

    def test_frozen_label_with_open_checklist_still_fails(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "PROTOCOL_FREEZE.md").write_text(
                "Protocol version: `1.0.0`\nStatus: **FROZEN**\n- [ ] Expert review\n",
                encoding="utf-8",
            )
            (root / "experiment_registry.json").write_text(
                json.dumps({"protocolVersion": "1.0.0", "protocolStatus": "FROZEN"}),
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ProtocolGateError, "unresolved checklist"):
                assert_final_execution_allowed(root)

    def test_frozen_label_with_candidate_marker_still_fails(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "PROTOCOL_FREEZE.md").write_text(
                "Protocol version: `1.0.0`\nStatus: **FROZEN**\nGraph: CANDIDATE_NOT_FROZEN\n",
                encoding="utf-8",
            )
            (root / "experiment_registry.json").write_text(
                json.dumps({"protocolVersion": "1.0.0", "protocolStatus": "FROZEN"}),
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ProtocolGateError, "candidate marker"):
                assert_final_execution_allowed(root)

    def test_fingerprint_mismatch_fails(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            artifact = Path(directory) / "artifact.txt"
            artifact.write_text("evidence", encoding="utf-8")
            actual = hashlib.sha256(b"evidence").hexdigest()
            self.assertEqual(verify_fingerprint(artifact, actual), actual)
            with self.assertRaisesRegex(ProtocolGateError, "fingerprint mismatch"):
                verify_fingerprint(artifact, "0" * 64)

    def test_final_run_attempt_is_one_shot_even_after_failure(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            lock = begin_one_shot_final_run(
                output,
                protocol_version="1.0.0",
                freeze_sha256="a" * 64,
            )
            finish_one_shot_final_run(lock, status="FAILED", details={"reason": "test"})
            payload = json.loads(lock.read_text(encoding="utf-8"))
            self.assertEqual(payload["status"], "FAILED")
            with self.assertRaisesRegex(ProtocolGateError, "already exists"):
                begin_one_shot_final_run(
                    output,
                    protocol_version="1.0.0",
                    freeze_sha256="a" * 64,
                )

    def test_rq1_freeze_binding_rejects_artifact_tampering(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            configuration, contract, runtime = self._write_bound_rq1_gate(root)
            version, freeze_sha = validate_rq1_freeze_binding(
                root,
                configuration=configuration,
                execution_contract=contract,
                runtime=runtime,
            )
            self.assertEqual(version, "1.0.0")
            self.assertEqual(len(freeze_sha), 64)
            (root / "methods.py").write_text("tampered\n", encoding="utf-8")
            with self.assertRaisesRegex(ProtocolGateError, "fingerprint mismatch"):
                validate_rq1_freeze_binding(
                    root,
                    configuration=configuration,
                    execution_contract=contract,
                    runtime=runtime,
                )

    def test_rq1_freeze_binding_rejects_runtime_or_configuration_drift(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            configuration, contract, runtime = self._write_bound_rq1_gate(root)
            with self.assertRaisesRegex(ProtocolGateError, "configuration"):
                validate_rq1_freeze_binding(
                    root,
                    configuration={"pfa": {"selected_c": 10.0}},
                    execution_contract=contract,
                    runtime=runtime,
                )
            with self.assertRaisesRegex(ProtocolGateError, "runtime"):
                validate_rq1_freeze_binding(
                    root,
                    configuration=configuration,
                    execution_contract=contract,
                    runtime={**runtime, "numpy": "9.9.9"},
                )


if __name__ == "__main__":
    unittest.main()
