"""Apply the human-approved RQ2 adjudication to new candidate artifacts."""

from __future__ import annotations

import argparse
import copy
import csv
import hashlib
import json
from collections import Counter
from collections.abc import Mapping, Sequence
from pathlib import Path

from research_plan.final_experiments.rq2_methods import HardGraph


OFFICIAL_APPROVAL_SHA256 = (
    "5a8068bf44c8a16cbd5928f92e0248f33dbedda66f8a02b222f129da2d889702"
)

APPROVED_DECISIONS: dict[str, dict[str, str]] = {
    "Q005": {
        "human_decision": "ACCEPT_REVIEWER_2",
        "research_action": "CORRECT_MAPPING_BEFORE_FREEZE",
        "human_comment": "Remap C01 to C21; keep historical stem, options, and key unchanged.",
    },
    "Q017": {
        "human_decision": "REVISE",
        "research_action": "EXCLUDE_FROM_FINAL_SCORING",
        "human_comment": "Exclude from final scoring and evidence; preserve the historical item.",
    },
    "Q026": {
        "human_decision": "ACCEPT_REVIEWER_2",
        "research_action": "EXCLUDE_FROM_FINAL_SCORING",
        "human_comment": "Exclude from final scoring and evidence; preserve the historical item.",
    },
    "Q059": {
        "human_decision": "ACCEPT_REVIEWER_1",
        "research_action": "KEEP_HISTORICAL",
        "human_comment": "Keep the historical item and evidence unchanged.",
    },
    "Q061": {
        "human_decision": "ACCEPT_REVIEWER_1",
        "research_action": "KEEP_HISTORICAL",
        "human_comment": "Keep the historical item and evidence unchanged.",
    },
    "Q062": {
        "human_decision": "ACCEPT_REVIEWER_1",
        "research_action": "KEEP_HISTORICAL",
        "human_comment": "Keep the historical item and evidence unchanged.",
    },
    "Q125": {
        "human_decision": "ACCEPT_REVIEWER_2",
        "research_action": "CORRECT_MAPPING_BEFORE_FREEZE",
        "human_comment": "Remap C24 to C25; keep historical stem, options, and key unchanged.",
    },
    "P015": {
        "human_decision": "ACCEPT_REVIEWER_2",
        "research_action": "REVISE",
        "human_comment": "Convert the relation from prerequisite to supports.",
    },
    "P016": {
        "human_decision": "ACCEPT_REVIEWER_2",
        "research_action": "REMOVE",
        "human_comment": "Remove the hard prerequisite relation.",
    },
    "P027": {
        "human_decision": "ACCEPT_REVIEWER_2",
        "research_action": "REVISE",
        "human_comment": "Convert the relation from prerequisite to supports.",
    },
}

APPLIED_CHANGES = {
    "Q005": "Remapped final concept evidence from C01 to C21; historical content/key preserved.",
    "Q017": "Excluded from final scoring/evidence; historical item preserved.",
    "Q026": "Excluded from final scoring/evidence; historical item preserved.",
    "Q059": "No change; historical item and evidence retained.",
    "Q061": "No change; historical item and evidence retained.",
    "Q062": "No change; historical item and evidence retained.",
    "Q125": "Remapped final concept evidence from C24 to C25; historical content/key preserved.",
    "P015": "Converted prerequisite to supports and set hard_constraint=false.",
    "P016": "Removed the hard prerequisite edge from the candidate graph.",
    "P027": "Converted prerequisite to supports and set hard_constraint=false.",
}

QUESTION_SOURCE_MAPPINGS = {
    "Q005": ["C01"],
    "Q017": ["C04"],
    "Q026": ["C06"],
    "Q059": ["C12"],
    "Q061": ["C12"],
    "Q062": ["C12"],
    "Q125": ["C24"],
}

GRAPH_SOURCE_EDGES = {
    "P015": ("C12", "C08", "prerequisite", True),
    "P016": ("C14", "C15", "prerequisite", True),
    "P027": ("C14", "C21", "prerequisite", True),
}


def materialize_approved_decisions(
    template_rows: Sequence[Mapping[str, str]],
    *,
    approval_sha256: str,
    approval_date: str,
) -> list[dict[str, str]]:
    """Bind the official request's approved table to the focused case rows."""

    if approval_sha256.lower() != OFFICIAL_APPROVAL_SHA256:
        raise ValueError("official approval request fingerprint does not match Step 02")
    indexed = _index_decisions(template_rows)
    if set(indexed) != set(APPROVED_DECISIONS):
        raise ValueError("decision template must contain exactly the approved case IDs")
    if not approval_date:
        raise ValueError("approval date is required")

    result: list[dict[str, str]] = []
    for row in template_rows:
        case_id = str(row["item_or_edge_id"])
        approved = APPROVED_DECISIONS[case_id]
        completed = dict(row)
        completed.update(approved)
        completed["adjudicator_id"] = "STEP_02_OFFICIAL_REQUEST"
        completed["adjudication_date"] = approval_date
        result.append(completed)
    _validate_completed_decisions(result)
    return result


def apply_instrument_adjudication(
    source: Mapping[str, object],
    decisions: Sequence[Mapping[str, str]],
) -> dict[str, object]:
    _validate_completed_decisions(decisions)
    raw_items = source.get("items")
    if not isinstance(raw_items, list) or len(raw_items) != 150:
        raise ValueError("source instrument must contain exactly 150 items")
    source_items = _index_objects(raw_items, "item_id", "instrument item")
    if len(source_items) != 150:
        raise ValueError("source instrument item IDs must be unique")
    _validate_question_sources(source_items)

    historical_version = str(source.get("instrumentVersion", ""))
    candidate_items: list[dict[str, object]] = []
    for raw_item in raw_items:
        item = copy.deepcopy(raw_item)
        item_id = str(item["item_id"])
        original_mapping = _concept_ids(item.get("concept_ids"))
        final_mapping = list(original_mapping)
        included = True
        action = "NO_CHANGE"
        reason = "No focused human adjudication change applies to this item."

        if item_id in APPROVED_DECISIONS:
            action = APPROVED_DECISIONS[item_id]["research_action"]
            reason = APPROVED_DECISIONS[item_id]["human_comment"]
        if item_id == "Q005":
            final_mapping = ["C21"]
        elif item_id == "Q125":
            final_mapping = ["C25"]
        elif item_id in {"Q017", "Q026"}:
            included = False

        item.update(
            {
                "historical_version": historical_version,
                "historical_answer_key": item.get("correct"),
                "historical_concept_mapping": original_mapping,
                "final_concept_mapping": final_mapping,
                "included_in_final_scoring": included,
                "adjudication_action": action,
                "adjudication_reason": reason,
            }
        )
        candidate_items.append(item)

    candidate: dict[str, object] = {
        "schemaVersion": "rq2-adjudicated-instrument/v1",
        "artifactVersion": f"{historical_version}-step02-candidate",
        "artifactRole": "adjudicated_historical_instrument_candidate",
        "status": "ADJUDICATED_CANDIDATE_NOT_FROZEN",
        "sourceInstrumentVersion": historical_version,
        "sourceInstrumentRole": source.get("instrumentRole"),
        "historicalSource": copy.deepcopy(source.get("source")),
        "itemCount": len(candidate_items),
        "usableScoringItemCount": sum(
            bool(item["included_in_final_scoring"]) for item in candidate_items
        ),
        "items": candidate_items,
    }
    validate_instrument_candidate(source, candidate)
    return candidate


def validate_instrument_candidate(
    source: Mapping[str, object],
    candidate: Mapping[str, object],
) -> dict[str, object]:
    source_items_raw = source.get("items")
    candidate_items_raw = candidate.get("items")
    if not isinstance(source_items_raw, list) or not isinstance(candidate_items_raw, list):
        raise ValueError("source and candidate instruments must contain item arrays")
    source_items = _index_objects(source_items_raw, "item_id", "source item")
    candidate_items = _index_objects(candidate_items_raw, "item_id", "candidate item")
    if set(source_items) != set(candidate_items):
        raise ValueError("candidate instrument changed historical item IDs")

    for item_id, source_item in source_items.items():
        candidate_item = candidate_items[item_id]
        for field, value in source_item.items():
            if candidate_item.get(field) != value:
                raise ValueError(f"candidate changed historical field {field} for {item_id}")

    expected_mapping = {
        item_id: _concept_ids(item.get("concept_ids"))
        for item_id, item in source_items.items()
    }
    expected_mapping.update({"Q005": ["C21"], "Q125": ["C25"]})
    for item_id, item in candidate_items.items():
        if item.get("final_concept_mapping") != expected_mapping[item_id]:
            raise ValueError(f"unexpected final concept mapping for {item_id}")
        expected_included = item_id not in {"Q017", "Q026"}
        if item.get("included_in_final_scoring") is not expected_included:
            raise ValueError(f"unexpected scoring inclusion for {item_id}")
        expected_action = (
            APPROVED_DECISIONS[item_id]["research_action"]
            if item_id in APPROVED_DECISIONS
            else "NO_CHANGE"
        )
        if item.get("adjudication_action") != expected_action:
            raise ValueError(f"unexpected adjudication action for {item_id}")

    usable = sum(
        bool(item.get("included_in_final_scoring"))
        for item in candidate_items.values()
    )
    if usable != 148 or candidate.get("usableScoringItemCount") != 148:
        raise ValueError(f"usable scoring item count must be 148, got {usable}")
    return {
        "status": "PASS",
        "itemCount": len(candidate_items),
        "usableScoringItemCount": usable,
        "historicalFieldsPreserved": True,
        "excludedItemIds": ["Q017", "Q026"],
        "remappedItemIds": ["Q005", "Q125"],
        "unchangedAdjudicatedItemIds": ["Q059", "Q061", "Q062"],
    }


def apply_graph_adjudication(
    source: Mapping[str, object],
    decisions: Sequence[Mapping[str, str]],
) -> dict[str, object]:
    _validate_completed_decisions(decisions)
    raw_nodes = source.get("nodes")
    raw_edges = source.get("edges")
    if not isinstance(raw_nodes, list) or not isinstance(raw_edges, list):
        raise ValueError("source graph must contain nodes and edges arrays")
    source_edges = _index_objects(raw_edges, "edgeId", "graph edge")
    _validate_graph_sources(source_edges)

    candidate_edges: list[dict[str, object]] = []
    for raw_edge in raw_edges:
        edge_id = str(raw_edge["edgeId"])
        if edge_id == "P016":
            continue
        edge = copy.deepcopy(raw_edge)
        if edge_id in {"P015", "P027"}:
            edge["relation"] = "supports"
            edge["hard_constraint"] = False
        candidate_edges.append(edge)

    candidate = copy.deepcopy(dict(source))
    candidate.update(
        {
            "graphVersion": f"{source.get('graphVersion', '')}-step02-candidate",
            "status": "ADJUDICATED_CANDIDATE_NOT_FROZEN",
            "sourceGraphVersion": source.get("graphVersion"),
            "nodes": copy.deepcopy(raw_nodes),
            "edges": candidate_edges,
        }
    )
    validate_graph_candidate(source, candidate)
    return candidate


def validate_graph_candidate(
    source: Mapping[str, object],
    candidate: Mapping[str, object],
) -> dict[str, object]:
    source_nodes_raw = source.get("nodes")
    source_edges_raw = source.get("edges")
    nodes_raw = candidate.get("nodes")
    edges_raw = candidate.get("edges")
    if not all(isinstance(value, list) for value in (source_nodes_raw, source_edges_raw, nodes_raw, edges_raw)):
        raise ValueError("source and candidate graphs must contain nodes and edges arrays")
    if len(nodes_raw) != 28:
        raise ValueError(f"candidate graph must contain 28 concepts, got {len(nodes_raw)}")
    if nodes_raw != source_nodes_raw:
        raise ValueError("candidate graph changed the concept catalog")

    node_ids = [str(node.get("conceptId", "")) for node in nodes_raw]
    if not all(node_ids) or len(node_ids) != len(set(node_ids)):
        raise ValueError("candidate graph concept IDs must be non-empty and unique")
    source_edges = _index_objects(source_edges_raw, "edgeId", "source edge")
    edges = _index_objects(edges_raw, "edgeId", "candidate edge")
    if set(edges) != set(source_edges) - {"P016"}:
        raise ValueError("candidate graph changed an unauthorized edge ID")
    for edge_id, edge in edges.items():
        if edge.get("from") not in node_ids or edge.get("to") not in node_ids:
            raise ValueError(f"candidate edge endpoint is invalid: {edge_id}")
        if edge_id not in {"P015", "P027"} and edge != source_edges[edge_id]:
            raise ValueError(f"candidate changed unrelated edge {edge_id}")
        if edge_id in {"P015", "P027"}:
            expected = copy.deepcopy(source_edges[edge_id])
            expected["relation"] = "supports"
            expected["hard_constraint"] = False
            if edge != expected:
                raise ValueError(f"candidate changed unauthorized fields on {edge_id}")

    prerequisite_count = sum(edge.get("relation") == "prerequisite" for edge in edges.values())
    supports_count = sum(edge.get("relation") == "supports" for edge in edges.values())
    if prerequisite_count != 29 or supports_count != 5:
        raise ValueError(
            f"candidate graph counts must be prerequisite=29/supports=5, got {prerequisite_count}/{supports_count}"
        )
    if any(
        edge.get("relation") == "supports" and edge.get("hard_constraint") is not False
        for edge in edges.values()
    ):
        raise ValueError("supports edge is marked as a hard constraint")

    relations = [
        (str(edge["from"]), str(edge["to"]), str(edge["relation"]))
        for edge in edges.values()
    ]
    graph_all = HardGraph.from_relations(concepts=node_ids, relations=relations)
    graph_hard_only = HardGraph.from_relations(
        concepts=node_ids,
        relations=[relation for relation in relations if relation[2] == "prerequisite"],
    )
    if graph_all.prerequisites != graph_hard_only.prerequisites:
        raise ValueError("supports leaked into hard prerequisite semantics")
    return {
        "status": "PASS",
        "conceptCount": len(node_ids),
        "edgeCount": len(edges),
        "prerequisiteCount": prerequisite_count,
        "supportsCount": supports_count,
        "dag": True,
        "supportsHardLogicIsolation": True,
        "runtimeSemanticsMatchSerializedGraph": True,
        "changedEdgeIds": ["P015", "P016", "P027"],
    }


def _validate_completed_decisions(decisions: Sequence[Mapping[str, str]]) -> None:
    indexed = _index_decisions(decisions)
    if set(indexed) != set(APPROVED_DECISIONS):
        raise ValueError("completed decisions must contain exactly the approved case IDs")
    for case_id, approved in APPROVED_DECISIONS.items():
        row = indexed[case_id]
        for field in ("human_decision", "research_action"):
            if str(row.get(field, "")) != approved[field]:
                raise ValueError(f"{case_id} {field} does not match official approval")
        for field in ("human_comment", "adjudicator_id", "adjudication_date"):
            if not str(row.get(field, "")).strip():
                raise ValueError(f"{case_id} is missing {field}")


def _validate_question_sources(items: Mapping[str, Mapping[str, object]]) -> None:
    for item_id, expected in QUESTION_SOURCE_MAPPINGS.items():
        if item_id not in items or _concept_ids(items[item_id].get("concept_ids")) != expected:
            raise ValueError(f"{item_id} source mapping does not match adjudication binding")


def _validate_graph_sources(edges: Mapping[str, Mapping[str, object]]) -> None:
    for edge_id, expected in GRAPH_SOURCE_EDGES.items():
        edge = edges.get(edge_id)
        actual = None if edge is None else (
            str(edge.get("from")),
            str(edge.get("to")),
            str(edge.get("relation")),
            edge.get("hard_constraint"),
        )
        if actual != expected:
            raise ValueError(f"{edge_id} source edge does not match adjudication binding")


def _concept_ids(value: object) -> list[str]:
    if not isinstance(value, list) or not value:
        raise ValueError("instrument concept_ids must be a non-empty array")
    result = []
    for raw in value:
        number = int(raw)
        result.append(f"C{number:02d}")
    return result


def _index_decisions(
    rows: Sequence[Mapping[str, str]],
) -> dict[str, Mapping[str, str]]:
    result: dict[str, Mapping[str, str]] = {}
    for row in rows:
        case_id = str(row.get("item_or_edge_id", "")).strip()
        if not case_id or case_id in result:
            raise ValueError("decision case IDs must be non-empty and unique")
        result[case_id] = row
    return result


def _index_objects(
    rows: Sequence[object],
    id_field: str,
    entity_name: str,
) -> dict[str, Mapping[str, object]]:
    result: dict[str, Mapping[str, object]] = {}
    for raw in rows:
        if not isinstance(raw, Mapping):
            raise ValueError(f"{entity_name} must be an object")
        entity_id = str(raw.get(id_field, "")).strip()
        if not entity_id or entity_id in result:
            raise ValueError(f"{entity_name} IDs must be non-empty and unique")
        result[entity_id] = raw
    return result


def compute_evidence_impact(
    interactions: Sequence[Mapping[str, str]],
    source_instrument: Mapping[str, object],
    candidate_instrument: Mapping[str, object],
) -> dict[str, object]:
    """Compute the exact response-to-concept count changes without running RQ2."""

    source_items_raw = source_instrument.get("items")
    candidate_items_raw = candidate_instrument.get("items")
    if not isinstance(source_items_raw, list) or not isinstance(candidate_items_raw, list):
        raise ValueError("instrument artifacts must contain item arrays")
    source_items = _index_objects(source_items_raw, "item_id", "source item")
    candidate_items = _index_objects(candidate_items_raw, "item_id", "candidate item")
    before: Counter[str] = Counter()
    after: Counter[str] = Counter()
    item_counts: Counter[str] = Counter()

    for row in interactions:
        item_id = str(row.get("item_id", "")).strip()
        if item_id not in source_items or item_id not in candidate_items:
            raise ValueError(f"interaction references unknown item {item_id}")
        item_counts[item_id] += 1
        for concept in _concept_ids(source_items[item_id].get("concept_ids")):
            before[concept] += 1
        candidate = candidate_items[item_id]
        if bool(candidate.get("included_in_final_scoring")):
            mapping = candidate.get("final_concept_mapping")
            if not isinstance(mapping, list) or not mapping:
                raise ValueError(f"candidate item {item_id} has no final concept mapping")
            after.update(str(concept) for concept in mapping)

    changed_counts = [
        {
            "conceptId": concept,
            "before": before[concept],
            "after": after[concept],
            "delta": after[concept] - before[concept],
        }
        for concept in sorted(set(before) | set(after))
        if before[concept] != after[concept]
    ]
    affected_counts = {
        item_id: item_counts[item_id]
        for item_id in ("Q005", "Q017", "Q026", "Q125")
    }
    if any(count != 100 for count in affected_counts.values()):
        raise ValueError(f"expected 100 responses for each affected item, got {affected_counts}")
    final_count = sum(after.values())
    if len(interactions) != 15000 or final_count != 14800:
        raise ValueError(
            f"expected 15000 source and 14800 final scoring interactions, got {len(interactions)}/{final_count}"
        )
    return {
        "sourceInteractionCount": len(interactions),
        "finalScoringInteractionCount": final_count,
        "excludedInteractionCount": len(interactions) - final_count,
        "affectedItemResponseCounts": affected_counts,
        "changedConceptEvidenceCounts": changed_counts,
    }


def assess_provenance(manifest_path: Path) -> dict[str, object]:
    """Revalidate the canonical cohort manifest and return a fail-closed status."""

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    repository_root = manifest_path.resolve().parents[2]
    mismatches: list[str] = []
    for name, record in manifest.get("artifacts", {}).items():
        path = _resolve_manifest_path(str(record.get("path", "")), repository_root)
        expected = str(record.get("sha256", "")).lower()
        if not path.exists() or _sha256(path) != expected:
            mismatches.append(str(name))

    binding = manifest.get("instrumentBinding", {})
    snapshot = _resolve_manifest_path(
        str(binding.get("administeredSnapshotPath", "")), repository_root
    )
    if not snapshot.exists() or _sha256(snapshot) != str(
        binding.get("administeredSnapshotSha256", "")
    ).lower():
        mismatches.append("administeredSnapshot")

    classification = str(manifest.get("classification", "UNRESOLVED"))
    if mismatches:
        status = "CONFLICT"
    elif classification in {"VERIFIED_REAL", "SYNTHETIC", "UNRESOLVED"}:
        status = classification
    else:
        status = "UNRESOLVED"
    response_record = manifest.get("artifacts", {}).get("responseMatrix", {})
    return {
        "status": status,
        "sourceOfTruthFile": str(manifest_path),
        "fingerprintsMatch": not mismatches,
        "fingerprintMismatches": mismatches,
        "sourceExportEvidence": manifest.get("sourceSystemEvidence", {}),
        "datasetFingerprint": response_record.get("sha256"),
        "instrumentBinding": binding,
        "classificationConfidence": manifest.get("classificationConfidence"),
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Apply approved RQ2 Step 02 adjudication")
    parser.add_argument("--instrument", type=Path, required=True)
    parser.add_argument("--graph", type=Path, required=True)
    parser.add_argument("--decision-template", type=Path, required=True)
    parser.add_argument("--approval-request", type=Path, required=True)
    parser.add_argument("--interactions", type=Path, required=True)
    parser.add_argument("--provenance-manifest", type=Path, required=True)
    parser.add_argument("--review-manifest", type=Path, required=True)
    parser.add_argument("--adjudicated-dir", type=Path, required=True)
    parser.add_argument("--review-dir", type=Path, required=True)
    parser.add_argument("--evidence-dir", type=Path, required=True)
    args = parser.parse_args(argv)

    approval_sha = _sha256(args.approval_request)
    with args.decision_template.open(encoding="utf-8-sig", newline="") as handle:
        template_rows = list(csv.DictReader(handle))
        decision_fields = list(handle.seek(0) or csv.DictReader(handle).fieldnames or [])
    decisions = materialize_approved_decisions(
        template_rows,
        approval_sha256=approval_sha,
        approval_date="2026-08-29",
    )
    source_instrument = json.loads(args.instrument.read_text(encoding="utf-8"))
    source_graph = json.loads(args.graph.read_text(encoding="utf-8"))
    candidate_instrument = apply_instrument_adjudication(source_instrument, decisions)
    candidate_graph = apply_graph_adjudication(source_graph, decisions)
    instrument_validation = validate_instrument_candidate(
        source_instrument, candidate_instrument
    )
    graph_validation = validate_graph_candidate(source_graph, candidate_graph)
    with args.interactions.open(encoding="utf-8-sig", newline="") as handle:
        interactions = list(csv.DictReader(handle))
    evidence_impact = compute_evidence_impact(
        interactions, source_instrument, candidate_instrument
    )
    provenance = assess_provenance(args.provenance_manifest)
    raw_review_validation = _verify_raw_reviews(args.review_manifest)
    if raw_review_validation["status"] != "PASS":
        raise ValueError("registered raw reviewer evidence changed")

    args.adjudicated_dir.mkdir(parents=True, exist_ok=True)
    args.review_dir.mkdir(parents=True, exist_ok=True)
    args.evidence_dir.mkdir(parents=True, exist_ok=True)
    instrument_output = args.adjudicated_dir / "historical_pack_1_adjudicated.json"
    graph_output = args.adjudicated_dir / "knowledge_graph_adjudicated.json"
    impact_output = args.adjudicated_dir / "downstream_impact_audit.md"
    manifest_output = args.adjudicated_dir / "adjudication_change_manifest.json"
    report_output = args.review_dir / "ADJUDICATION_REPORT.md"
    completed_output = args.evidence_dir / "adjudication_decisions_completed.csv"
    approval_evidence = args.evidence_dir / "STEP_02_OFFICIAL_REQUEST.md"
    template_evidence = args.evidence_dir / "step_01_adjudication_template.csv"

    _write_json(instrument_output, candidate_instrument)
    _write_json(graph_output, candidate_graph)
    _write_csv(completed_output, decision_fields, decisions)
    approval_evidence.write_bytes(args.approval_request.read_bytes())
    template_evidence.write_bytes(args.decision_template.read_bytes())

    from research_plan.final_experiments.rq2_orchestrator import _load_hard_graph

    runtime_graph = _load_hard_graph(graph_output)
    expected_graph = HardGraph.from_relations(
        concepts=[str(node["conceptId"]) for node in candidate_graph["nodes"]],
        relations=[
            (str(edge["from"]), str(edge["to"]), str(edge["relation"]))
            for edge in candidate_graph["edges"]
        ],
    )
    if runtime_graph.prerequisites != expected_graph.prerequisites:
        raise ValueError("runtime graph semantics do not match serialized graph")

    impact_output.write_text(
        _downstream_impact_markdown(evidence_impact, graph_validation),
        encoding="utf-8",
    )
    report_output.write_text(
        _adjudication_report_markdown(
            decisions,
            instrument_validation,
            graph_validation,
            raw_review_validation,
            provenance,
            evidence_impact,
        ),
        encoding="utf-8",
    )

    change_manifest = {
        "manifestVersion": "1.0.0",
        "status": "STEP_02_COMPLETE_PENDING_HUMAN_VERIFY",
        "sourceInstrument": {"path": str(args.instrument), "sha256": _sha256(args.instrument)},
        "sourceGraph": {"path": str(args.graph), "sha256": _sha256(args.graph)},
        "officialApproval": {"path": str(approval_evidence), "sha256": _sha256(approval_evidence)},
        "humanAdjudication": {"path": str(completed_output), "sha256": _sha256(completed_output)},
        "newInstrument": {"path": str(instrument_output), "sha256": _sha256(instrument_output)},
        "newGraph": {"path": str(graph_output), "sha256": _sha256(graph_output)},
        "questionChanges": [
            {
                "itemId": case_id,
                "humanDecision": APPROVED_DECISIONS[case_id]["human_decision"],
                "researchAction": APPROVED_DECISIONS[case_id]["research_action"],
                "appliedChange": APPLIED_CHANGES[case_id],
            }
            for case_id in ("Q005", "Q017", "Q026", "Q059", "Q061", "Q062", "Q125")
        ],
        "graphChanges": [
            {
                "edgeId": case_id,
                "humanDecision": APPROVED_DECISIONS[case_id]["human_decision"],
                "researchAction": APPROVED_DECISIONS[case_id]["research_action"],
                "appliedChange": APPLIED_CHANGES[case_id],
            }
            for case_id in ("P015", "P016", "P027")
        ],
        "excludedItemIds": ["Q017", "Q026"],
        "remappedItemIds": ["Q005", "Q125"],
        "unchangedAdjudicatedItemIds": ["Q059", "Q061", "Q062"],
        "validationStatus": "PASS",
        "instrumentValidation": instrument_validation,
        "graphValidation": graph_validation,
        "rawReviewImmutability": raw_review_validation,
        "provenanceConsistencyStatus": provenance["status"],
        "provenance": provenance,
        "downstreamEvidenceImpact": evidence_impact,
        "inputFreezeAuthorized": False,
        "finalRq2Authorized": False,
    }
    _write_json(manifest_output, change_manifest)
    print(
        json.dumps(
            {
                "status": "STEP_02_COMPLETE_PENDING_HUMAN_VERIFY",
                "usableScoringItems": instrument_validation["usableScoringItemCount"],
                "prerequisiteEdges": graph_validation["prerequisiteCount"],
                "supportsEdges": graph_validation["supportsCount"],
                "provenance": provenance["status"],
                "manifest": str(manifest_output.resolve()),
            },
            indent=2,
            sort_keys=True,
        )
    )
    return 0


def _verify_raw_reviews(manifest_path: Path) -> dict[str, object]:
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    review_root = manifest_path.parent
    paths = {
        "historical_pack_reviewer_1.csv": review_root / "received" / "reviewer_1" / "historical_pack_reviewer_1.csv",
        "graph_reviewer_1.csv": review_root / "received" / "reviewer_1" / "graph_reviewer_1.csv",
        "historical_pack_reviewer_2.csv": review_root / "received" / "reviewer_2" / "historical_pack_reviewer_2.csv",
        "graph_reviewer_2.csv": review_root / "received" / "reviewer_2" / "graph_reviewer_2.csv",
    }
    checks = {
        name: path.exists() and _sha256(path) == str(manifest["rawReturns"][name]).lower()
        for name, path in paths.items()
    }
    return {"status": "PASS" if all(checks.values()) else "FAIL", "checks": checks}


def _downstream_impact_markdown(
    impact: Mapping[str, object],
    graph_validation: Mapping[str, object],
) -> str:
    lines = [
        "# RQ2 Step 02 Downstream Impact Audit",
        "",
        "Status: **ADJUDICATION APPLIED; FINAL RQ2 NOT RUN**",
        "",
        "## Response-To-Concept Evidence",
        "",
        f"- Source interactions: {impact['sourceInteractionCount']}.",
        f"- Final scoring/evidence interactions: {impact['finalScoringInteractionCount']}.",
        f"- Excluded interactions: {impact['excludedInteractionCount']} (Q017 and Q026, 100 each).",
        "- Q005 moves 100 historical responses from C01 evidence to C21 evidence.",
        "- Q125 moves 100 historical responses from C24 evidence to C25 evidence.",
        "- Historical response choices and answer keys remain unchanged.",
        "",
        "| Concept | Before | After | Delta |",
        "| --- | ---: | ---: | ---: |",
    ]
    for row in impact["changedConceptEvidenceCounts"]:
        lines.append(
            f"| {row['conceptId']} | {row['before']} | {row['after']} | {row['delta']:+d} |"
        )
    lines.extend(
        [
            "",
            "## Pipeline Surfaces Requiring Regeneration After Freeze",
            "",
            "- Concept evidence counts and mastery inputs must be rebuilt from the 148-item scoring set.",
            "- Weak concepts may change for C01, C04, C06, C21, C24, and C25.",
            "- Root gaps, Priority values, paths, baseline inputs, and metrics may change transitively.",
            "- P015 and P027 no longer contribute to hard ancestor closure or topological ordering.",
            "- P016 no longer contributes any graph relation.",
            f"- Candidate hard graph contains {graph_validation['prerequisiteCount']} prerequisites and {graph_validation['supportsCount']} supports.",
            "- Supports remain excluded from hard closure, hard root-gap dependency, and hard topological ordering.",
            "",
            "No final baseline, paired comparison, sensitivity run, or comparative RQ2 claim was produced in Step 02.",
            "",
        ]
    )
    return "\n".join(lines)


def _adjudication_report_markdown(
    decisions: Sequence[Mapping[str, str]],
    instrument_validation: Mapping[str, object],
    graph_validation: Mapping[str, object],
    raw_validation: Mapping[str, object],
    provenance: Mapping[str, object],
    impact: Mapping[str, object],
) -> str:
    lines = [
        "# RQ2 Human Adjudication Application Report",
        "",
        "Status: **STEP 02 COMPLETE - HUMAN IMPLEMENTATION VERIFY REQUIRED**",
        "",
        "| Case | Reviewer 1 | Reviewer 2 | Human decision | Research action | Applied change | Reason | Affected artifact | Downstream impact |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for row in decisions:
        case_id = str(row["item_or_edge_id"])
        artifact = (
            "historical_pack_1_adjudicated.json"
            if case_id.startswith("Q")
            else "knowledge_graph_adjudicated.json"
        )
        downstream = (
            "Response-to-concept evidence and derived mastery/path inputs."
            if case_id in {"Q005", "Q017", "Q026", "Q125"}
            else "No computational change."
            if case_id.startswith("Q")
            else "Hard closure, root gaps, topology, Priority, paths, and graph metrics."
        )
        values = [
            case_id,
            str(row["reviewer_1_value"]),
            str(row["reviewer_2_value"]),
            str(row["human_decision"]),
            str(row["research_action"]),
            APPLIED_CHANGES[case_id],
            str(row["human_comment"]),
            artifact,
            downstream,
        ]
        lines.append("| " + " | ".join(_markdown_cell(value) for value in values) + " |")
    lines.extend(
        [
            "",
            "## Resolution Summary",
            "",
            "- Question cases resolved: 7.",
            "- Graph cases resolved: 3.",
            "- Third expert required: NO.",
            "- Unresolved critical cases: 0.",
            f"- Final scoring item count: {instrument_validation['usableScoringItemCount']}.",
            f"- Final prerequisite count: {graph_validation['prerequisiteCount']}.",
            f"- Final supports count: {graph_validation['supportsCount']}.",
            f"- DAG status: {'PASS' if graph_validation['dag'] else 'FAIL'}.",
            f"- Supports hard-logic isolation: {'PASS' if graph_validation['supportsHardLogicIsolation'] else 'FAIL'}.",
            f"- Raw review immutability: {raw_validation['status']}.",
            f"- Provenance consistency: {provenance['status']}.",
            f"- Final scoring interactions: {impact['finalScoringInteractionCount']}.",
            "",
            "Original administered items, raw reviews, and pre-adjudication agreement remain unchanged. These outputs are candidates pending Step 02 human implementation verification; they are not frozen inputs.",
            "",
        ]
    )
    return "\n".join(lines)


def _markdown_cell(value: str) -> str:
    return value.replace("|", "\\|").replace("\n", "<br>")


def _resolve_manifest_path(value: str, repository_root: Path) -> Path:
    path = Path(value)
    return path if path.is_absolute() else repository_root / path


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _write_json(path: Path, value: object) -> None:
    path.write_text(
        json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def _write_csv(
    path: Path,
    fields: Sequence[str],
    rows: Sequence[Mapping[str, str]],
) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    raise SystemExit(main())
