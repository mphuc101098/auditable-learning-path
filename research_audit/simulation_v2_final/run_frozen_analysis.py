"""Read verified Simulation V2 evidence and call only the frozen analysis functions."""

from __future__ import annotations

import hashlib
import json
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

from simulation_v2 import gate_e_launch_binding as guard
from simulation_v2 import gate_e_runner as runner
from simulation_v2.experiment import load_manifest
from simulation_v2.preexecution_analysis_archive import AnalysisArtifactArchive
from simulation_v2.preexecution_outcome_archive import FrozenOutcomeArchive, _row_from_json
from simulation_v2.rng import Streams
from simulation_v2.statistics import (
    HYPOTHESES,
    confirmatory_results,
    exploratory_results,
    pair_rows,
    serialize_bootstrap_plan,
)


RUN_ID = "2834b46361280021aa9aaa9d9827c752367b3d60cf4111b00b5d67c08eb3737e"
DEADLINE_UTC = datetime.fromisoformat("2026-10-23T02:34:50.1544557+00:00")
EXPECTED = {
    "preexecution_outcome_archive.py": "db3d7525cd36ec81385c324a2536a1f89b9e26107d6593aed1a083302c164fe2",
    "gate_e_runner.py": "a646b8346c34ea232da6d9d8e8a88db2e036fa5e0ba3a66c5e7eea92233e4268",
    "gate_e_launch_binding.py": "d1538a97b8e175488845ac5a8b13b70a38e7cd757f14bff15fd05fc19ef52bf5",
}


def require_window() -> None:
    if datetime.now(timezone.utc) >= DEADLINE_UTC:
        raise RuntimeError("owner-authorized finalization window expired")


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify_sources() -> None:
    if Path(guard.__file__).resolve() != Path(runner.__file__).resolve().with_name("gate_e_launch_binding.py"):
        raise RuntimeError("imported guard is not the reviewed module")
    for name, expected in EXPECTED.items():
        source = Path(runner.__file__).resolve().with_name(name)
        if sha256(source) != expected:
            raise RuntimeError(f"reviewed source drift: {name}")
    if sha256(runner.SOURCE_MANIFEST_PATH) != "9e79d3240fe65954d3b8e253cda54461eccec0ff41615007188bcb9018a3c6f7":
        raise RuntimeError("source manifest drift")
    if sha256(guard.OWNER_ATTESTATION_PATH) != "e7922cc46bc365fda50007ba12a0853380a360e1fcdee9873085aa01ad234b1c":
        raise RuntimeError("owner attestation drift")
    runner.verify_reviewed_sources()
    runner._verify_imported_guard_identity()
    guard.verify_launch_binding(
        Path(runner.__file__), guard.ARCHIVE_PARENT, guard.BACKUP_ROOT,
        archive_root=guard.ARCHIVE_ROOT, run_id=RUN_ID,
    )


def required_cells() -> dict[tuple[str, str, int], str]:
    wanted = {(h.environment, h.graph_mode, h.budget) for h in HYPOTHESES}
    wanted.update({("B_WEAK", "PARTIAL_HIGH9", budget) for budget in (5, 10)})
    cells = defaultdict(list)
    for cell in load_manifest()["cells"]:
        key = (cell["environment"], cell["graphMode"], cell["budget"])
        if key in wanted and cell["block"] == "core" and cell["sensitivity"] is None:
            cells[key].append(cell["cellId"])
    if set(cells) != wanted or any(len(ids) != 1 for ids in cells.values()):
        raise RuntimeError("frozen analysis cell set is not uniquely bound")
    return {key: ids[0] for key, ids in cells.items()}


def load_condition_rows(archive: FrozenOutcomeArchive, marker_records: dict[str, str], cell_id: str):
    rows = []
    for draw in range(1, 21):
        for rep in range(1, 5):
            chunk_id = f"{cell_id}--g{draw:02}--r{rep:02}"
            path = archive.store.root / "chunks" / f"{chunk_id}.json"
            data = path.read_bytes()
            if hashlib.sha256(data).hexdigest() != marker_records.get(chunk_id):
                raise RuntimeError(f"validated checkpoint bytes changed: {chunk_id}")
            payload = json.loads(data)["payload"]
            if payload["cell_id"] != cell_id or payload["chunk_id"] != chunk_id:
                raise RuntimeError(f"frozen condition identity changed: {chunk_id}")
            rows.extend(_row_from_json(value) for value in payload["rows"])
    if len(rows) != 80 * 20 * 7:
        raise RuntimeError(f"incomplete raw seven-policy condition: {cell_id}")
    return tuple(rows)


def main() -> None:
    require_window()
    verify_sources()
    archive = FrozenOutcomeArchive(guard.ARCHIVE_ROOT)
    if archive.run_id != RUN_ID:
        raise RuntimeError("wrong research run ID")
    print("ARCHIVE_FULL_INSPECT_PASSED", flush=True)
    handoff = runner.analysis_handoff_sha256(archive, guard.BACKUP_ROOT)
    print("PO01_HANDOFF_PASSED", handoff, flush=True)
    require_window()

    marker_path = archive.store.root / "complete.json"
    marker_bytes = marker_path.read_bytes()
    marker_records = json.loads(marker_bytes)["record_sha256"]
    if len(marker_records) != 7840 or set(marker_records) != set(runner.frozen_schedule()["expected_ids"]):
        raise RuntimeError("completion marker does not bind the frozen schedule")

    cells = required_cells()
    by_condition = {}
    for key, cell_id in sorted(cells.items()):
        require_window()
        by_condition[key] = load_condition_rows(archive, marker_records, cell_id)
        print("CONDITION_ROWS_VERIFIED", cell_id, len(by_condition[key]), flush=True)

    streams = Streams(archive.binding["master_seed"])
    results, adjusted = confirmatory_results(by_condition, streams, draws=4000)
    exploratory = exploratory_results(by_condition, streams, draws=4000)
    require_window()

    plan_files = {}
    for unit in ("E80", "G20"):
        plan = next(results[h.id].bootstrap_plan for h in HYPOTHESES if h.unit == unit)
        payload = serialize_bootstrap_plan(plan)
        plan_files[unit] = {"sha256": hashlib.sha256(payload.encode("utf-8")).hexdigest(), "content": payload}

    hypotheses = {}
    details = {}
    for h in HYPOTHESES:
        result = results[h.id]
        paired = pair_rows(by_condition[(h.environment, h.graph_mode, h.budget)], h.first, h.second)
        plan_hash = plan_files[h.unit]["sha256"]
        hypotheses[h.id] = {
            "effect": result.effect,
            "raw_p": result.raw_p,
            "holm_p": adjusted[h.id],
            "ci95": list(result.ci95),
            "bootstrap_plan_sha256": plan_hash,
        }
        details[h.id] = {
            **hypotheses[h.id],
            "environment": h.environment,
            "graph_mode": h.graph_mode,
            "budget": h.budget,
            "contrast": f"{h.first}-{h.second}",
            "unit": h.unit,
            "eligible_pairs": len(paired),
            "upper_units": len(result.upper_units),
            "t_statistic": result.t_statistic,
            "df": result.df,
            "bonferroni_ci": list(result.bonferroni_ci),
        }

    artifact = {
        "schema_version": "frozen-analysis-artifact-v1",
        "run_id": RUN_ID,
        "status": "COMPLETE",
        "checkpoint_complete_sha256": hashlib.sha256(marker_bytes).hexdigest(),
        "analysis_source_sha256": sha256(Path(runner.__file__).resolve().with_name("statistics.py")),
        "analysis_adapter_sha256": sha256(Path(runner.__file__).resolve().with_name("preexecution_analysis_archive.py")),
        "hypotheses": hypotheses,
    }
    artifact_sha = AnalysisArtifactArchive(archive).save(artifact)
    print("FROZEN_ANALYSIS_ARTIFACT_COMMITTED", artifact_sha, flush=True)

    output = Path(__file__).resolve().parent
    for unit, data in plan_files.items():
        (output / f"BOOTSTRAP_PLAN_{unit}.json").write_text(data["content"], encoding="utf-8")
    exploratory_details = {
        name: {
            "effect": value.effect,
            "ci95_descriptive": list(value.ci95_descriptive),
            "upper_units": len(value.upper_units),
            "bootstrap_plan_sha256": hashlib.sha256(
                serialize_bootstrap_plan(value.bootstrap_plan).encode("utf-8")
            ).hexdigest(),
        }
        for name, value in exploratory.items()
    }
    evidence = {
        "run_id": RUN_ID,
        "po01_handoff_sha256": handoff,
        "analysis_artifact_sha256": artifact_sha,
        "checkpoint_complete_sha256": artifact["checkpoint_complete_sha256"],
        "analysis_source_sha256": artifact["analysis_source_sha256"],
        "hypotheses": details,
        "exploratory": exploratory_details,
        "condition_cell_ids": {"|".join(map(str, key)): value for key, value in cells.items()},
        "bootstrap_plans": {unit: data["sha256"] for unit, data in plan_files.items()},
    }
    (output / "FROZEN_ANALYSIS_EVIDENCE.json").write_text(
        json.dumps(evidence, indent=2, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8"
    )
    print("H01_H16_AND_EXPLORATORY_COMPLETED", flush=True)


if __name__ == "__main__":
    main()
