"""Build the source-and-derived-results reviewer ZIP without copying raw archives."""

from __future__ import annotations

import csv
import hashlib
import io
import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from research_audit.reviewer12_robustness_2026_11_12.hierarchical_bootstrap import (
    ANALYSIS_PATH, ANALYSIS_SHA, BACKUP_ROOT, COMPLETE_PATH, COMPLETE_SHA,
)


PROJECT = Path(__file__).resolve().parents[2]
FOLDER = Path(__file__).resolve().parent
PACKAGE = PROJECT / "REVIEWER12_ROBUSTNESS_EVIDENCE_2026_11_12_V2.zip"
SINGLES = (
    "research_audit/pds_weight_extension_2026_11_11/archive.py",
    "research_audit/pds_weight_extension_2026_11_11/RESULT_AND_12_REVIEW_ITEMS.md",
    "research_audit/phase_02_frozen/EXPERIMENT_MANIFEST.json",
    "research_audit/phase_02_frozen/PROTOCOL_V2_FROZEN.md",
    "research_audit/phase_02_frozen/PARAMETER_AND_SEED_MANIFEST.json",
    "research_audit/phase_02_frozen/STATISTICAL_ANALYSIS_FROZEN.md",
    "research_audit/phase_02_frozen/FREEZE_SHA256_MANIFEST.md",
    "final_research/rq2/adjudicated/knowledge_graph_adjudicated.json",
    "outputs/ijcs_scientific_response_2026_11_11/P_VS_GM_98_CELL_HIERARCHICAL_REPORT.md",
)


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def build() -> dict[str, object]:
    if PACKAGE.exists():
        raise FileExistsError(f"review package is write-once: {PACKAGE}")
    files = list(FOLDER.rglob("*"))
    files.extend((PROJECT / "simulation_v2").rglob("*.py"))
    files.append(PROJECT / "simulation_v2/requirements.txt")
    files.extend(PROJECT / name for name in SINGLES)
    files = sorted({p.resolve() for p in files if p.is_file() and "__pycache__" not in p.parts})
    bound = {"bound_input/factorial_analysis.json": (ANALYSIS_PATH, ANALYSIS_SHA),
             "bound_input/archive_complete.json": (COMPLETE_PATH, COMPLETE_SHA),
             "bound_input/backup_v1_complete.json": (BACKUP_ROOT / "v1/complete.json", COMPLETE_SHA),
             "bound_input/backup_v2_complete.json": (BACKUP_ROOT / "v2/complete.json", COMPLETE_SHA)}
    manifest = io.StringIO(newline="")
    writer = csv.writer(manifest)
    writer.writerow(("path", "sha256", "bytes"))
    with ZipFile(PACKAGE, "x", compression=ZIP_DEFLATED, compresslevel=6) as archive:
        for path in files:
            relative = path.relative_to(PROJECT).as_posix()
            data = path.read_bytes()
            archive.writestr(relative, data)
            writer.writerow((relative, sha(data), len(data)))
        for relative, (path, expected) in bound.items():
            data = path.read_bytes()
            if sha(data) != expected:
                raise ValueError(f"bound completed input differs: {relative}")
            archive.writestr(relative, data)
            writer.writerow((relative, expected, len(data)))
        archive.writestr("SHA256SUMS.csv", manifest.getvalue().encode("utf-8"))
    with ZipFile(PACKAGE) as archive:
        if archive.testzip() is not None or len(archive.namelist()) != len(files) + len(bound) + 1:
            raise ValueError("review ZIP integrity or inventory differs")
    return {"package": str(PACKAGE), "files": len(files),
            "size_bytes": PACKAGE.stat().st_size, "sha256": sha(PACKAGE.read_bytes())}


if __name__ == "__main__":
    print(json.dumps(build(), sort_keys=True))
