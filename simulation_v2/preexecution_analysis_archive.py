"""Write-once analysis artifact boundary; no analysis is computed here."""

from __future__ import annotations

import hashlib
import math
import re
from pathlib import Path
from typing import Any, Mapping

from .gate_p_archive import GatePArchiveError, _write_once
from .preexecution_outcome_archive import FrozenOutcomeArchive
from .rng import canonical_bytes


HYPOTHESIS_IDS = frozenset(f"H{i:02}" for i in range(1, 17))
HEX64 = re.compile(r"[0-9a-f]{64}")


def validate_analysis_artifact(value: Mapping[str, Any], run_id: str) -> None:
    if (set(value) != {"schema_version", "run_id", "status", "checkpoint_complete_sha256",
                       "analysis_source_sha256", "analysis_adapter_sha256", "hypotheses"}
            or value["schema_version"] != "frozen-analysis-artifact-v1"
            or value["run_id"] != run_id or value["status"] != "COMPLETE"):
        raise GatePArchiveError("analysis artifact schema/run/status mismatch")
    if any(not isinstance(value[key], str) or not HEX64.fullmatch(value[key])
           for key in ("checkpoint_complete_sha256", "analysis_source_sha256", "analysis_adapter_sha256")):
        raise GatePArchiveError("analysis source/checkpoint hash invalid")
    hypotheses = value["hypotheses"]
    if not isinstance(hypotheses, dict) or set(hypotheses) != HYPOTHESIS_IDS:
        raise GatePArchiveError("analysis artifact must contain H01-H16 exactly")
    for result in hypotheses.values():
        if not isinstance(result, dict) or set(result) != {"effect", "raw_p", "holm_p", "ci95", "bootstrap_plan_sha256"}:
            raise GatePArchiveError("incomplete hypothesis result")
        effect, raw, adjusted = (result[key] for key in ("effect", "raw_p", "holm_p"))
        ci = result["ci95"]
        if (any(type(number) not in (int, float) or not math.isfinite(number) for number in (effect, raw, adjusted))
                or not -2 <= effect <= 2 or not 0 <= raw <= adjusted <= 1
                or not isinstance(ci, (tuple, list)) or len(ci) != 2
                or any(type(number) not in (int, float) or not math.isfinite(number) or not -2 <= number <= 2 for number in ci)
                or ci[0] > ci[1] or not isinstance(result["bootstrap_plan_sha256"], str)
                or not HEX64.fullmatch(result["bootstrap_plan_sha256"])):
            raise GatePArchiveError("invalid hypothesis result value")


class AnalysisArtifactArchive:
    def __init__(self, outcomes: FrozenOutcomeArchive) -> None:
        self.outcomes = outcomes
        self.path = outcomes.store.root / "analysis.json"

    def save(self, value: Mapping[str, Any]) -> str:
        if self.outcomes.fixture_only:
            raise GatePArchiveError("fixture-only archive cannot produce final statistical analysis")
        validate_analysis_artifact(value, self.outcomes.run_id)
        self.outcomes.inspect()
        marker = self.outcomes.store.root / "complete.json"
        if not marker.is_file() or len(self.outcomes.store.expected) != len(self.outcomes.store.inspect()):
            raise GatePArchiveError("analysis requires all frozen checkpoints completed")
        if hashlib.sha256(marker.read_bytes()).hexdigest() != value["checkpoint_complete_sha256"]:
            raise GatePArchiveError("analysis checkpoint binding differs")
        source = Path(__file__).resolve().parent / "statistics.py"
        if hashlib.sha256(source.read_bytes()).hexdigest() != value["analysis_source_sha256"]:
            raise GatePArchiveError("analysis source identity differs")
        if hashlib.sha256(Path(__file__).read_bytes()).hexdigest() != value["analysis_adapter_sha256"]:
            raise GatePArchiveError("analysis adapter identity differs")
        return _write_once(self.path, value)

    def inspect(self) -> None:
        if not self.path.exists():
            return
        if self.outcomes.fixture_only:
            raise GatePArchiveError("fixture-only archive cannot contain final statistical analysis")
        import json
        self.outcomes.inspect()
        artifact = json.loads(self.path.read_bytes())
        validate_analysis_artifact(artifact, self.outcomes.run_id)
        marker = self.outcomes.store.root / "complete.json"
        if not marker.is_file() or artifact["checkpoint_complete_sha256"] != hashlib.sha256(marker.read_bytes()).hexdigest():
            raise GatePArchiveError("orphaned analysis artifact")
        if artifact["analysis_source_sha256"] != hashlib.sha256((Path(__file__).resolve().parent / "statistics.py").read_bytes()).hexdigest():
            raise GatePArchiveError("analysis source identity differs")
        if artifact["analysis_adapter_sha256"] != hashlib.sha256(Path(__file__).read_bytes()).hexdigest():
            raise GatePArchiveError("analysis adapter identity differs")
        canonical_bytes(artifact)
