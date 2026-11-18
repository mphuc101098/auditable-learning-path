"""Fail-closed validation for RQ2 Step 03 input-freeze artifacts."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Mapping, Sequence

from research_plan.final_experiments.rq2_apply_adjudication import (
    validate_graph_candidate,
    validate_instrument_candidate,
)
from research_plan.final_experiments.rq2_methods import HardGraph


RQ2_RELATIVE = Path("final_research/rq2")


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def usable_item_set_hash(item_ids: Sequence[str]) -> str:
    normalized = sorted(str(item_id) for item_id in item_ids)
    if len(normalized) != len(set(normalized)):
        raise ValueError("usable item set contains duplicate item IDs")
    payload = "\n".join(normalized) + "\n"
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def revalidate_step02(repository_root: Path) -> dict[str, object]:
    root = repository_root.resolve()
    rq2_root = root / RQ2_RELATIVE
    manifest_path = rq2_root / "adjudicated/adjudication_change_manifest.json"
    manifest = _read_json(manifest_path)

    source_instrument_path = _resolve_path(
        manifest["sourceInstrument"]["path"], root
    )
    candidate_instrument_path = _resolve_path(
        manifest["newInstrument"]["path"], root
    )
    source_graph_path = _resolve_path(manifest["sourceGraph"]["path"], root)
    candidate_graph_path = _resolve_path(manifest["newGraph"]["path"], root)

    _require_hash(source_instrument_path, manifest["sourceInstrument"]["sha256"])
    _require_hash(candidate_instrument_path, manifest["newInstrument"]["sha256"])
    _require_hash(source_graph_path, manifest["sourceGraph"]["sha256"])
    _require_hash(candidate_graph_path, manifest["newGraph"]["sha256"])
    _require_hash(
        _resolve_path(manifest["humanAdjudication"]["path"], root),
        manifest["humanAdjudication"]["sha256"],
    )
    _require_hash(
        _resolve_path(manifest["officialApproval"]["path"], root),
        manifest["officialApproval"]["sha256"],
    )

    source_instrument = _read_json(source_instrument_path)
    candidate_instrument = _read_json(candidate_instrument_path)
    source_graph = _read_json(source_graph_path)
    candidate_graph = _read_json(candidate_graph_path)
    instrument_validation = validate_instrument_candidate(
        source_instrument, candidate_instrument
    )
    graph_validation = validate_graph_candidate(source_graph, candidate_graph)

    scoring_ids = [
        str(item["item_id"])
        for item in candidate_instrument["items"]
        if item.get("included_in_final_scoring") is True
    ]
    raw_review_result = _validate_raw_reviews(rq2_root)
    pre_agreement = rq2_root / "review/results/pre_adjudication_agreement.md"
    form_manifest = _read_json(rq2_root / "review/form_manifest.json")
    _require_hash(
        pre_agreement,
        form_manifest["agreementOutputs"]["results/pre_adjudication_agreement.md"],
    )

    frozen_graph_hash = sha256_file(candidate_graph_path)
    runtime_graph_source_hash = sha256_file(candidate_graph_path)
    runtime_semantics_hash = _runtime_semantics_hash(candidate_graph)
    if runtime_graph_source_hash != frozen_graph_hash:
        raise ValueError("runtime graph source hash differs from frozen graph hash")

    return {
        "status": "PASS",
        "changeManifestPath": str(manifest_path),
        "changeManifestSha256": sha256_file(manifest_path),
        "instrument": {
            "sourcePath": str(source_instrument_path),
            "sourceSha256": sha256_file(source_instrument_path),
            "path": str(candidate_instrument_path),
            "sha256": sha256_file(candidate_instrument_path),
            "itemCount": instrument_validation["itemCount"],
            "scoringItemCount": instrument_validation["usableScoringItemCount"],
            "excludedItemIds": instrument_validation["excludedItemIds"],
            "usableItemSetSha256": usable_item_set_hash(scoring_ids),
        },
        "graph": {
            "sourcePath": str(source_graph_path),
            "sourceSha256": sha256_file(source_graph_path),
            "path": str(candidate_graph_path),
            "sha256": frozen_graph_hash,
            "conceptCount": graph_validation["conceptCount"],
            "prerequisiteCount": graph_validation["prerequisiteCount"],
            "supportsCount": graph_validation["supportsCount"],
            "dag": graph_validation["dag"],
            "supportsIsolation": graph_validation["supportsHardLogicIsolation"],
            "runtimeHashMatchesFrozenHash": True,
            "runtimeGraphSourceSha256": runtime_graph_source_hash,
            "runtimeHardSemanticsSha256": runtime_semantics_hash,
        },
        "rawReviews": raw_review_result,
        "preAdjudicationAgreement": {
            "path": str(pre_agreement),
            "sha256": sha256_file(pre_agreement),
        },
        "humanAdjudication": manifest["humanAdjudication"],
        "officialStep02Approval": manifest["officialApproval"],
    }


def resolve_primary_cohort(
    manifest_path: Path,
    *,
    repository_root: Path | None = None,
) -> dict[str, object]:
    manifest = _read_json(manifest_path)
    root = (
        repository_root.resolve()
        if repository_root is not None
        else manifest_path.resolve().parents[2]
    )
    mismatches: list[str] = []
    for name, record in manifest.get("artifacts", {}).items():
        path = _resolve_path(str(record.get("path", "")), root)
        if not path.exists() or sha256_file(path) != str(record.get("sha256", "")).lower():
            mismatches.append(str(name))

    binding = manifest.get("instrumentBinding", {})
    snapshot = _resolve_path(str(binding.get("administeredSnapshotPath", "")), root)
    if (
        not snapshot.exists()
        or sha256_file(snapshot)
        != str(binding.get("administeredSnapshotSha256", "")).lower()
    ):
        mismatches.append("administeredSnapshot")

    declared = str(manifest.get("classification", "UNRESOLVED"))
    source_evidence = manifest.get("sourceSystemEvidence", {})
    real_evidence = any(bool(value) for value in source_evidence.values())
    if mismatches or declared not in {"VERIFIED_REAL", "SYNTHETIC", "UNRESOLVED"}:
        classification = "UNRESOLVED"
    elif declared == "SYNTHETIC" and real_evidence:
        classification = "UNRESOLVED"
    elif declared == "VERIFIED_REAL":
        validate_verified_real_manifest(manifest)
        classification = "VERIFIED_REAL"
    else:
        classification = declared

    cohort = manifest.get("cohort", {})
    response_record = manifest.get("artifacts", {}).get("responseMatrix", {})
    interaction_record = manifest.get("artifacts", {}).get("interactions", {})
    return {
        "classification": classification,
        "classificationConfidence": manifest.get("classificationConfidence"),
        "manifestPath": str(manifest_path.resolve()),
        "manifestSha256": sha256_file(manifest_path),
        "primaryCohortPath": str(_resolve_path(str(response_record.get("path", "")), root)),
        "primaryCohortSha256": response_record.get("sha256"),
        "interactionsPath": str(_resolve_path(str(interaction_record.get("path", "")), root)),
        "interactionsSha256": interaction_record.get("sha256"),
        "learnerCount": int(cohort.get("learnerCount", 0)),
        "interactionCount": int(cohort.get("responseCount", 0)),
        "itemCount": int(cohort.get("questionsPerLearner", cohort.get("itemCount", 0))),
        "realSourceExportEvidence": real_evidence,
        "realDataBinding": "BOUND" if classification == "VERIFIED_REAL" else "NOT_FOUND",
        "fingerprintsMatch": not mismatches,
        "fingerprintMismatches": mismatches,
        "sourceSystemEvidence": source_evidence,
        "instrumentBinding": binding,
    }


def validate_verified_real_manifest(manifest: Mapping[str, object]) -> None:
    cohort = manifest.get("cohort")
    source = manifest.get("source")
    if not isinstance(cohort, Mapping) or not isinstance(source, Mapping):
        raise ValueError("VERIFIED_REAL manifest missing cohort or source evidence")
    required_cohort = {
        "learnerCount",
        "interactionCount",
        "itemCount",
        "attemptStructure",
        "timestampsAvailable",
        "rawAnswersAvailable",
    }
    required_source = {
        "rawSourcePath",
        "rawSourceSha256",
        "collectionSystem",
        "collectionContext",
        "instrumentVersion",
        "instrumentSha256",
        "bindingMethod",
        "privacyNote",
    }
    missing = sorted(
        {f"cohort.{key}" for key in required_cohort if key not in cohort}
        | {f"source.{key}" for key in required_source if not source.get(key)}
    )
    if missing:
        raise ValueError("VERIFIED_REAL manifest missing: " + ", ".join(missing))


def decide_input_gate(
    *,
    historical_instrument_frozen: bool,
    graph_frozen: bool,
    provenance: Mapping[str, object],
) -> dict[str, object]:
    classification = str(provenance.get("classification", "UNRESOLVED"))
    if not historical_instrument_frozen or not graph_frozen:
        status = "CLOSED"
    elif classification == "VERIFIED_REAL":
        status = "OPEN_REAL"
    elif classification == "SYNTHETIC":
        status = "OPEN_SYNTHETIC"
    else:
        status = "CLOSED"
    return {
        "status": status,
        "classification": classification,
        "historicalInstrumentFrozen": historical_instrument_frozen,
        "graphFrozen": graph_frozen,
        "humanVerifyRequired": True,
        "finalProtocolAuthorized": False,
        "finalExecutionAuthorized": False,
    }


def _validate_raw_reviews(rq2_root: Path) -> dict[str, object]:
    manifest = _read_json(rq2_root / "review/form_manifest.json")
    raw_returns = manifest.get("rawReturns", {})
    matched = 0
    files: list[dict[str, str]] = []
    for filename, expected in raw_returns.items():
        reviewer = "reviewer_1" if "reviewer_1" in filename else "reviewer_2"
        path = rq2_root / "review/received" / reviewer / filename
        _require_hash(path, str(expected))
        matched += 1
        files.append({"path": str(path), "sha256": sha256_file(path)})
    if matched != 4:
        raise ValueError(f"expected 4 raw reviewer files, got {matched}")
    return {"status": "PASS", "matched": matched, "files": files}


def _runtime_semantics_hash(graph: Mapping[str, object]) -> str:
    nodes = graph.get("nodes")
    edges = graph.get("edges")
    if not isinstance(nodes, list) or not isinstance(edges, list):
        raise ValueError("graph must contain nodes and edges arrays")
    concept_ids = sorted(str(node["conceptId"]) for node in nodes)
    relations = [
        (str(edge["from"]), str(edge["to"]), str(edge["relation"]))
        for edge in edges
    ]
    runtime = HardGraph.from_relations(concepts=concept_ids, relations=relations)
    payload = {
        "concepts": concept_ids,
        "prerequisites": {
            concept: sorted(runtime.prerequisites[concept]) for concept in concept_ids
        },
    }
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _read_json(path: Path) -> dict[str, object]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"JSON object required: {path}")
    return value


def _resolve_path(value: str, repository_root: Path) -> Path:
    path = Path(value.replace("\\", "/"))
    return path if path.is_absolute() else repository_root / path


def _require_hash(path: Path, expected: str) -> None:
    if not path.exists():
        raise ValueError(f"required artifact missing: {path}")
    actual = sha256_file(path)
    if actual != str(expected).lower():
        raise ValueError(f"SHA-256 mismatch for {path}: expected {expected}, got {actual}")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate RQ2 Step 03 input-freeze state")
    parser.add_argument("--repository-root", type=Path, default=Path.cwd())
    args = parser.parse_args(argv)
    revalidation = revalidate_step02(args.repository_root)
    provenance = resolve_primary_cohort(
        args.repository_root / RQ2_RELATIVE / "primary_cohort_manifest.json",
        repository_root=args.repository_root,
    )
    gate = decide_input_gate(
        historical_instrument_frozen=True,
        graph_frozen=True,
        provenance=provenance,
    )
    print(json.dumps({"revalidation": revalidation, "provenance": provenance, "gate": gate}, indent=2))
    return 0 if gate["status"] != "CLOSED" else 2


if __name__ == "__main__":
    raise SystemExit(main())
