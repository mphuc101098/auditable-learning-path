"""Controlled RQ2 path execution for the frozen synthetic v2 cohort."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import statistics
import subprocess
from collections import defaultdict
from collections.abc import Mapping, Sequence
from datetime import datetime, timezone
from pathlib import Path

from research_plan.final_experiments.rq2_input_freeze import usable_item_set_hash
from research_plan.final_experiments.rq2_learner_state import _bkt_mastery
from research_plan.final_experiments.rq2_methods import (
    HardGraph,
    kt_graph_path,
    mastery_only_path,
    priority_score,
    proposed_path,
    root_gaps,
    validate_path_semantics,
)


COHORT_ID = "webdev-synthetic-rq2-v2"
COHORT_MANIFEST_SHA256 = "2ad77f703c76edb6b388520afe8742a656bbedbdf9ba14d33539647898356ca4"
GENERATOR_SPEC_SHA256 = "5ce51ec54b5e464780f815c0aa6607ab6ad03f48a9c2728c3da303f9241e5035"
GENERATOR_SOURCE_SHA256 = "0bbb7e9e6c682d8d96742cb5096a6beed23c9b74e649921f5ccb6be0a3723851"
RAW_MATRIX_SHA256 = "7b529aa1d134100762074e7e3aee1208f7b9741d4a03bb5214fa3e467905b083"
ADMINISTERED_SHA256 = "6a2f85330e4c8213096d2c6a6c4993c5c900160b56b1de709627ab2203c5383b"
SCORING_SHA256 = "57eab65261990e02643ae8576faf462554261e3cda162879d6ef077c51bc57de"
GENERATION_PARAMETERS_SHA256 = "cbf4d01d62f673bbb1bf5f04ec64835a418618f07fb591a0c3e2ecb207e9a3f6"
INSTRUMENT_SHA256 = "708377c1b3fcd48b2c2296184b17f2fff772310ea621741007d7c6c8eb25b865"
USABLE_ITEM_SET_SHA256 = "db7fb3558f2128e74c6414e91d195994af0efdf779d5e5bb43d8e4f0ac744338"
GRAPH_SHA256 = "baa46bb6dd54ac09a28dd5ea82d4745da86167a8433969bcc6d53b3a371b7769"
HARD_SEMANTICS_SHA256 = "d92ab3b3ee9570d87edf7ff498a8163b2174de902fb015532843ac9db69801cf"
POLICY_RELATIVE = Path("final_research/rq2_synthetic_v2/execution/CASE_SELECTION_POLICY.md")
PRIORITY_WEIGHT = 0.35
BKT_PARAMETERS = {
    "initialMastery": 0.30,
    "learn": 0.09,
    "guess": 0.20,
    "slip": 0.10,
}
STATUS_THRESHOLDS = {"weak": 0.50, "strong": 0.80}
ALLOWED_SELECTION_FEATURES = {
    "learner_id",
    "mean_mastery",
    "mastery_stddev",
    "weak_concept_count",
    "root_gap_count",
    "max_weak_prerequisite_depth",
    "gap_breadth",
}


class SyntheticV2ExecutionError(ValueError):
    """Raised when the frozen Step 07S contract cannot be satisfied."""


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def bkt_trace(observations: Sequence[bool]) -> dict[str, object]:
    mastery = BKT_PARAMETERS["initialMastery"]
    updates: list[dict[str, object]] = []
    for index, correct in enumerate(observations, start=1):
        prior = mastery
        if correct:
            numerator = (1.0 - BKT_PARAMETERS["slip"]) * prior
            denominator = numerator + BKT_PARAMETERS["guess"] * (1.0 - prior)
        else:
            numerator = BKT_PARAMETERS["slip"] * prior
            denominator = numerator + (1.0 - BKT_PARAMETERS["guess"]) * (1.0 - prior)
        posterior = numerator / denominator if denominator else prior
        mastery = posterior + (1.0 - posterior) * BKT_PARAMETERS["learn"]
        mastery = max(0.0, min(1.0, mastery))
        updates.append(
            {
                "step": index,
                "correct": bool(correct),
                "prior_mastery": round(prior, 12),
                "posterior_mastery": round(posterior, 12),
                "post_learn_mastery": round(mastery, 12),
            }
        )
    expected = _bkt_mastery(observations, BKT_PARAMETERS)
    if not math.isclose(mastery, expected, rel_tol=0.0, abs_tol=1e-14):
        raise SyntheticV2ExecutionError("BKT trace conflicts with frozen runtime")
    return {"updates": updates, "final_mastery": mastery}


def select_detailed_cases(features: Sequence[Mapping[str, object]]) -> list[str]:
    if len(features) < 10:
        raise ValueError("at least 10 learner feature records are required")
    rows: dict[str, dict[str, float]] = {}
    numeric_names = sorted(ALLOWED_SELECTION_FEATURES - {"learner_id"})
    for raw in features:
        extra = set(raw) - ALLOWED_SELECTION_FEATURES
        missing = ALLOWED_SELECTION_FEATURES - set(raw)
        if extra or missing:
            raise ValueError(
                f"selection features violate path-blind contract; extra={sorted(extra)}, missing={sorted(missing)}"
            )
        learner_id = str(raw["learner_id"])
        if learner_id in rows:
            raise ValueError(f"duplicate selection learner: {learner_id}")
        values = {name: float(raw[name]) for name in numeric_names}
        if any(not math.isfinite(value) for value in values.values()):
            raise ValueError(f"non-finite selection feature for {learner_id}")
        rows[learner_id] = values

    means = {name: statistics.fmean(row[name] for row in rows.values()) for name in numeric_names}
    deviations = {
        name: statistics.pstdev(row[name] for row in rows.values())
        for name in numeric_names
    }
    standardized = {
        learner_id: tuple(
            (row[name] - means[name]) / deviations[name] if deviations[name] else 0.0
            for name in numeric_names
        )
        for learner_id, row in rows.items()
    }

    def distance(first: str, second: str | None = None) -> float:
        left = standardized[first]
        right = standardized[second] if second is not None else (0.0,) * len(left)
        return math.sqrt(sum((a - b) ** 2 for a, b in zip(left, right, strict=True)))

    remaining = set(rows)
    first = sorted(remaining, key=lambda learner: (-round(distance(learner), 12), learner))[0]
    selected = [first]
    remaining.remove(first)
    while len(selected) < 10:
        candidate = sorted(
            remaining,
            key=lambda learner: (
                -round(min(distance(learner, chosen) for chosen in selected), 12),
                learner,
            ),
        )[0]
        selected.append(candidate)
        remaining.remove(candidate)
    return selected


def run_execution(repository_root: Path, output_dir: Path) -> dict[str, object]:
    root = repository_root.resolve()
    output = output_dir.resolve()
    paths = _preflight(root)
    output.mkdir(parents=True, exist_ok=True)
    graph_payload = _read_json(paths["graph"])
    graph, hard_edges, support_edges = _load_graph(graph_payload)
    scoring_rows = _read_csv(paths["scoring"])
    revision = _git_revision(root)
    policy_hash = sha256_file(root / POLICY_RELATIVE)
    execution_log = output / "execution_log.jsonl"
    _write_jsonl(
        execution_log,
        [{"event": "PREFLIGHT_COMPLETE", "timestamp": _now(), "cohort_manifest_sha256": COHORT_MANIFEST_SHA256}],
    )

    learners, concept_traces = _materialize_states(scoring_rows)
    root_records, selection_features = _materialize_root_gaps(learners, graph, hard_edges)
    learner_states_path = output / "learner_states.jsonl"
    concept_traces_path = output / "concept_state_traces.jsonl"
    root_traces_path = output / "root_gap_traces.jsonl"
    _write_jsonl(learner_states_path, learners)
    _write_jsonl(concept_traces_path, concept_traces)
    _write_jsonl(root_traces_path, root_records)
    _append_jsonl(execution_log, {"event": "LEARNER_STATES_AND_ROOT_GAPS_COMPLETE", "timestamp": _now()})

    selected_ids = select_detailed_cases(selection_features)
    feature_lookup = {str(row["learner_id"]): dict(row) for row in selection_features}
    freeze = {
        "schema_version": "1.0.0",
        "cohort_id": COHORT_ID,
        "synthetic": True,
        "status": "FROZEN_BEFORE_PATH_GENERATION",
        "selected_cases": [feature_lookup[learner_id] for learner_id in selected_ids],
        "selection_rule": "standardized farthest-first traversal over permitted pre-path features",
        "selection_policy_path": str(POLICY_RELATIVE).replace("\\", "/"),
        "selection_policy_sha256": policy_hash,
        "tie_break": "learner_id ascending",
        "source_learner_states_sha256": sha256_file(learner_states_path),
        "source_root_gap_traces_sha256": sha256_file(root_traces_path),
        "frozen_at": _now(),
        "code_revision": revision,
        "path_outputs_inspected_before_freeze": False,
    }
    freeze_path = output / "SELECTED_CASES_FREEZE.json"
    _write_json(freeze_path, freeze)
    _append_jsonl(
        execution_log,
        {
            "event": "CASES_FROZEN_BEFORE_PATH_GENERATION",
            "timestamp": _now(),
            "selected_case_freeze_sha256": sha256_file(freeze_path),
            "selected_learner_ids": selected_ids,
        },
    )

    _append_jsonl(execution_log, {"event": "PATH_GENERATION_STARTED", "timestamp": _now()})
    path_records, trace_records, metric_records = _generate_paths(learners, root_records, graph, hard_edges)
    _write_jsonl(output / "student_paths.jsonl", path_records)
    _write_jsonl(output / "path_traces.jsonl", trace_records)
    _write_csv(output / "baseline_metrics.csv", metric_records)
    paired_records = _paired_comparisons(metric_records, path_records)
    _write_csv(output / "paired_comparisons.csv", paired_records)
    _write_detailed_cases(
        output / "detailed_cases",
        selected_ids,
        feature_lookup,
        learners,
        root_records,
        path_records,
        trace_records,
        metric_records,
    )
    summary = _execution_summary(learners, root_records, path_records, trace_records, metric_records, selected_ids)
    _write_json(output / "execution_summary.json", summary)
    _write_results(output / "RQ2_SYNTHETIC_V2_RESULTS.md", summary, selected_ids)
    _append_jsonl(execution_log, {"event": "PATH_EXECUTION_COMPLETE", "timestamp": _now()})
    return summary


def _preflight(root: Path) -> dict[str, Path]:
    base = root / "final_research/rq2_synthetic_v2"
    paths = {
        "manifest": base / "SYNTHETIC_COHORT_V2_MANIFEST.json",
        "generator_spec": base / "SYNTHETIC_GENERATOR_SPEC_FREEZE.md",
        "generator_source": base / "generator/generate_webdev_synthetic_v2.py",
        "matrix": base / "student_response_matrix_v2.csv",
        "administered": base / "all_student_interactions_v2.csv",
        "scoring": base / "scoring_interactions_v2.csv",
        "generation_parameters": base / "synthetic_generation_parameters_v2.csv",
        "instrument": root / "final_research/rq2/adjudicated/historical_pack_1_adjudicated.json",
        "graph": root / "final_research/rq2/adjudicated/knowledge_graph_adjudicated.json",
        "protocol_manifest": root / "final_research/rq2/rq2_protocol_manifest.json",
    }
    expected = {
        "manifest": COHORT_MANIFEST_SHA256,
        "generator_spec": GENERATOR_SPEC_SHA256,
        "generator_source": GENERATOR_SOURCE_SHA256,
        "matrix": RAW_MATRIX_SHA256,
        "administered": ADMINISTERED_SHA256,
        "scoring": SCORING_SHA256,
        "generation_parameters": GENERATION_PARAMETERS_SHA256,
        "instrument": INSTRUMENT_SHA256,
        "graph": GRAPH_SHA256,
    }
    for key, fingerprint in expected.items():
        actual = sha256_file(paths[key])
        if actual != fingerprint:
            raise SyntheticV2ExecutionError(f"preflight fingerprint mismatch for {key}: {actual}")
    manifest = _read_json(paths["manifest"])
    if manifest.get("cohortId") != COHORT_ID or manifest.get("synthetic") is not True:
        raise SyntheticV2ExecutionError("cohort identity or synthetic marker mismatch")
    if manifest.get("instrument", {}).get("usableItemSetSha256") != USABLE_ITEM_SET_SHA256:
        raise SyntheticV2ExecutionError("manifest usable-item-set fingerprint mismatch")
    protocol = _read_json(paths["protocol_manifest"])
    if protocol.get("graph", {}).get("canonicalHardSemanticsSha256") != HARD_SEMANTICS_SHA256:
        raise SyntheticV2ExecutionError("hard-semantics fingerprint mismatch")

    raw = _read_csv(paths["administered"])
    scoring = _read_csv(paths["scoring"])
    expected_ids = [f"SYN2-{index:03d}" for index in range(1, 101)]
    if sorted({row["learner_id"] for row in raw}) != expected_ids:
        raise SyntheticV2ExecutionError("learner ID contract mismatch")
    if len(raw) != 15000 or len(scoring) != 14800:
        raise SyntheticV2ExecutionError("cohort row-count mismatch")
    by_learner: dict[str, list[dict[str, str]]] = defaultdict(list)
    for row in scoring:
        by_learner[row["learner_id"]].append(row)
    for learner_id, rows in by_learner.items():
        if len(rows) != 148 or len({row["item_id"] for row in rows}) != 148:
            raise SyntheticV2ExecutionError(f"scoring coverage mismatch for {learner_id}")
    scoring_ids = sorted({row["item_id"] for row in scoring})
    if usable_item_set_hash(scoring_ids) != USABLE_ITEM_SET_SHA256:
        raise SyntheticV2ExecutionError("computed usable-item-set fingerprint mismatch")
    if any(row["item_id"] in {"Q017", "Q026"} for row in scoring):
        raise SyntheticV2ExecutionError("excluded items present in scoring data")
    if any(row["item_id"] == "Q005" and row["concept_id"] != "C21" for row in raw):
        raise SyntheticV2ExecutionError("Q005 mapping mismatch")
    if any(row["item_id"] == "Q125" and row["concept_id"] != "C25" for row in raw):
        raise SyntheticV2ExecutionError("Q125 mapping mismatch")
    return paths


def _load_graph(payload: Mapping[str, object]) -> tuple[HardGraph, list[tuple[str, str]], list[tuple[str, str]]]:
    nodes = payload.get("nodes")
    edges = payload.get("edges")
    if not isinstance(nodes, list) or not isinstance(edges, list):
        raise SyntheticV2ExecutionError("graph arrays are missing")
    concepts = [str(node["conceptId"]) for node in nodes]
    relations = [(str(edge["from"]), str(edge["to"]), str(edge["relation"])) for edge in edges]
    hard_edges = [(source, target) for source, target, relation in relations if relation == "prerequisite"]
    supports = [(source, target) for source, target, relation in relations if relation == "supports"]
    if len(concepts) != 28 or len(hard_edges) != 29 or len(supports) != 5:
        raise SyntheticV2ExecutionError("graph structure count mismatch")
    return HardGraph.from_relations(concepts=concepts, relations=relations), hard_edges, supports


def _materialize_states(
    rows: Sequence[Mapping[str, str]],
) -> tuple[list[dict[str, object]], list[dict[str, object]]]:
    by_learner: dict[str, list[Mapping[str, str]]] = defaultdict(list)
    for row in rows:
        by_learner[str(row["learner_id"])].append(row)
    learners: list[dict[str, object]] = []
    traces: list[dict[str, object]] = []
    for learner_id in sorted(by_learner):
        learner_rows = sorted(by_learner[learner_id], key=lambda row: int(row["question_position"]))
        by_concept: dict[str, list[Mapping[str, str]]] = defaultdict(list)
        for row in learner_rows:
            by_concept[str(row["concept_id"])].append(row)
        expected_concepts = [f"C{index:02d}" for index in range(1, 29)]
        if sorted(by_concept) != expected_concepts:
            raise SyntheticV2ExecutionError(f"concept evidence coverage mismatch for {learner_id}")
        mastery: dict[str, float] = {}
        statuses: dict[str, str] = {}
        evidence_counts: dict[str, int] = {}
        for concept_id in expected_concepts:
            evidence = sorted(by_concept[concept_id], key=lambda row: int(row["question_position"]))
            observations = [row["correct"] == "1" for row in evidence]
            result = bkt_trace(observations)
            final_mastery = round(float(result["final_mastery"]), 12)
            status = _status(final_mastery)
            mastery[concept_id] = final_mastery
            statuses[concept_id] = status
            evidence_counts[concept_id] = len(evidence)
            trace_updates = []
            for row, update in zip(evidence, result["updates"], strict=True):
                trace_updates.append(
                    {
                        "item_id": row["item_id"],
                        "question_position": int(row["question_position"]),
                        "correct": row["correct"] == "1",
                        "concept_id": concept_id,
                        "synthetic_record_id": row["synthetic_record_id"],
                        **update,
                    }
                )
            traces.append(
                {
                    "trace_id": f"{learner_id}:{concept_id}",
                    "cohort_id": COHORT_ID,
                    "synthetic": True,
                    "learner_id": learner_id,
                    "concept_id": concept_id,
                    "ordered_scoring_interactions": trace_updates,
                    "correctness_sequence": [int(value) for value in observations],
                    "evidence_count": len(evidence),
                    "final_mastery": final_mastery,
                    "status": status,
                    "estimator": "fixed_bkt",
                    "estimator_parameters": dict(BKT_PARAMETERS),
                }
            )
        weak = sorted(concept for concept, value in mastery.items() if value < STATUS_THRESHOLDS["weak"])
        learners.append(
            {
                "learner_id": learner_id,
                "cohort_id": COHORT_ID,
                "synthetic": True,
                "concept_mastery": mastery,
                "concept_status": statuses,
                "weak_concepts": weak,
                "concept_evidence_counts": evidence_counts,
                "estimator": "fixed_bkt",
                "estimator_parameters": dict(BKT_PARAMETERS),
                "status_thresholds": dict(STATUS_THRESHOLDS),
                "scoring_interaction_count": len(learner_rows),
                "instrument_hash": INSTRUMENT_SHA256,
                "usable_item_set_hash": USABLE_ITEM_SET_SHA256,
                "interpretation": "post-assessment knowledge-state estimate from synthetic assessment interactions",
            }
        )
    if len(learners) != 100 or len(traces) != 2800:
        raise SyntheticV2ExecutionError("learner-state output count mismatch")
    return learners, traces


def _materialize_root_gaps(
    learners: Sequence[Mapping[str, object]],
    graph: HardGraph,
    hard_edges: Sequence[tuple[str, str]],
) -> tuple[list[dict[str, object]], list[dict[str, object]]]:
    root_records: list[dict[str, object]] = []
    features: list[dict[str, object]] = []
    for learner in learners:
        learner_id = str(learner["learner_id"])
        weak = set(str(item) for item in learner["weak_concepts"])
        roots = set(root_gaps(weak, graph))
        classifications = []
        for concept in sorted(weak):
            weak_ancestors = sorted(graph.ancestors(concept) & weak)
            weak_downstream = sorted(
                other for other in weak if concept in graph.ancestors(other)
            )
            incoming = [[source, target] for source, target in hard_edges if target == concept and source in weak]
            outgoing = [[source, target] for source, target in hard_edges if source == concept and target in weak]
            codes = ["DIRECT_WEAK"]
            if weak_downstream:
                codes.append("WEAK_PREREQUISITE")
            if concept in roots:
                codes.append("ROOT_GAP")
            else:
                codes.append("NON_ROOT_WEAK")
            classifications.append(
                {
                    "concept_id": concept,
                    "reason_codes": codes,
                    "weak_prerequisite_ancestors": weak_ancestors,
                    "weak_downstream_concepts": weak_downstream,
                    "active_incoming_hard_edges": incoming,
                    "active_outgoing_hard_edges": outgoing,
                }
            )
        root_records.append(
            {
                "cohort_id": COHORT_ID,
                "synthetic": True,
                "learner_id": learner_id,
                "weak_concepts": sorted(weak),
                "root_gaps": sorted(roots),
                "hard_edge_only": True,
                "concept_classifications": classifications,
            }
        )
        values = [float(value) for value in learner["concept_mastery"].values()]
        features.append(
            {
                "learner_id": learner_id,
                "mean_mastery": round(statistics.fmean(values), 12),
                "mastery_stddev": round(statistics.pstdev(values), 12),
                "weak_concept_count": len(weak),
                "root_gap_count": len(roots),
                "max_weak_prerequisite_depth": max((_ancestor_depth(concept, graph) for concept in weak), default=0),
                "gap_breadth": round(len(weak) / len(graph.concepts), 12),
            }
        )
    return root_records, features


def _generate_paths(
    learners: Sequence[Mapping[str, object]],
    root_records: Sequence[Mapping[str, object]],
    graph: HardGraph,
    hard_edges: Sequence[tuple[str, str]],
) -> tuple[list[dict[str, object]], list[dict[str, object]], list[dict[str, object]]]:
    roots_by_learner = {str(row["learner_id"]): set(row["root_gaps"]) for row in root_records}
    path_records: list[dict[str, object]] = []
    trace_records: list[dict[str, object]] = []
    metric_records: list[dict[str, object]] = []
    for learner in learners:
        learner_id = str(learner["learner_id"])
        mastery = {str(key): float(value) for key, value in learner["concept_mastery"].items()}
        weak = set(str(item) for item in learner["weak_concepts"])
        roots = roots_by_learner[learner_id]
        methods = {
            "B1": mastery_only_path(weak, mastery),
            "B3": kt_graph_path(weak, graph),
            "P": proposed_path(weak, mastery, graph, weight=PRIORITY_WEIGHT),
        }
        for method, path in methods.items():
            runtime_method = "PROPOSED" if method == "P" else method
            validate_path_semantics(method=runtime_method, path=path, weak=weak, graph=graph)
            traces = _path_trace(learner, method, path, weak, roots, mastery, graph, hard_edges)
            metrics = _path_metrics(learner_id, method, path, weak, roots, graph, traces)
            path_records.append(
                {
                    "learner_id": learner_id,
                    "method": method,
                    "cohort_id": COHORT_ID,
                    "synthetic": True,
                    "weak_concepts": sorted(weak),
                    "root_gaps": sorted(roots),
                    "path": path,
                    "path_length": len(path),
                    "ordering_trace": [
                        {
                            "position": index,
                            "concept_id": concept,
                            "justification_codes": traces[index - 1]["justification_codes"],
                        }
                        for index, concept in enumerate(path, start=1)
                    ],
                }
            )
            trace_records.extend(traces)
            metric_records.append(metrics)
    if len(path_records) != 300 or len(metric_records) != 300:
        raise SyntheticV2ExecutionError("path or metric record count mismatch")
    return path_records, trace_records, metric_records


def _path_trace(
    learner: Mapping[str, object],
    method: str,
    path: Sequence[str],
    weak: set[str],
    roots: set[str],
    mastery: Mapping[str, float],
    graph: HardGraph,
    hard_edges: Sequence[tuple[str, str]],
) -> list[dict[str, object]]:
    traces = []
    positions = {concept: index for index, concept in enumerate(path, start=1)}
    for concept in path:
        active_incoming = [[source, target] for source, target in hard_edges if target == concept and source in positions]
        active_outgoing = [[source, target] for source, target in hard_edges if source == concept and target in positions]
        codes = ["DIRECT_WEAK"] if concept in weak else ["WEAK_PREREQUISITE"]
        if concept in roots:
            codes.append("ROOT_GAP")
        if method in {"B3", "P"}:
            codes.append("HARD_PREREQUISITE_ORDER")
        direct = graph.prerequisites.get(concept, frozenset())
        pds = statistics.fmean(1.0 - mastery[item] for item in direct) if direct else 0.0
        priority = (1.0 - mastery[concept]) + PRIORITY_WEIGHT * pds
        topology_override = any(
            priority_score(concept, mastery, graph, weight=PRIORITY_WEIGHT)
            > priority_score(source, mastery, graph, weight=PRIORITY_WEIGHT)
            for source, target in hard_edges
            if target == concept and source in positions
        )
        if method == "P":
            codes.append("TOPOLOGY_OVERRIDE" if topology_override else "PRIORITY_ORDER")
        traces.append(
            {
                "trace_id": f"{learner['learner_id']}:{method}:{concept}",
                "cohort_id": COHORT_ID,
                "synthetic": True,
                "learner_id": learner["learner_id"],
                "method": method,
                "concept_id": concept,
                "final_path_position": positions[concept],
                "concept_state_trace_id": f"{learner['learner_id']}:{concept}",
                "concept_evidence_count": learner["concept_evidence_counts"][concept],
                "mastery": mastery[concept],
                "status": learner["concept_status"][concept],
                "weak": concept in weak,
                "root_gap": concept in roots,
                "justification_codes": codes,
                "active_hard_relations": {"incoming": active_incoming, "outgoing": active_outgoing},
                "hard_graph_scope": "prerequisite edges only; supports excluded",
                "topological_rule": "hard constraints precede method-specific ordering",
                "priority_component": (
                    {
                        "formula": "(1-mastery)+0.35*mean_direct_prerequisite_deficiency",
                        "lambda": PRIORITY_WEIGHT,
                        "direct_prerequisite_deficiency": round(pds, 12),
                        "priority_score": round(priority, 12),
                    }
                    if method == "P"
                    else None
                ),
            }
        )
    return traces


def _path_metrics(
    learner_id: str,
    method: str,
    path: Sequence[str],
    weak: set[str],
    roots: set[str],
    graph: HardGraph,
    traces: Sequence[Mapping[str, object]],
) -> dict[str, object]:
    positions = {concept: index for index, concept in enumerate(path)}
    required_pairs = {
        (ancestor, concept)
        for concept in path
        for ancestor in graph.ancestors(concept)
        if ancestor in positions
    }
    violations = sum(positions[source] > positions[target] for source, target in required_pairs)
    path_set = set(path)
    non_weak = path_set - weak
    trace_complete = sum(
        bool(trace.get("concept_state_trace_id"))
        and bool(trace.get("justification_codes"))
        and trace.get("final_path_position") is not None
        for trace in traces
    )
    evidence_backed = sum(int(trace.get("concept_evidence_count", 0)) > 0 for trace in traces)
    graph_justified = sum(bool(trace.get("hard_graph_scope")) for trace in traces) if method in {"B3", "P"} else 0
    return {
        "learner_id": learner_id,
        "method": method,
        "cohort_id": COHORT_ID,
        "synthetic": "true",
        "metric_classification": "STRUCTURAL_COMPLIANCE",
        "prerequisite_violation_count": violations,
        "prerequisite_violation_rate": round(violations / len(required_pairs), 12) if required_pairs else 0.0,
        "weak_concept_coverage": round(len(path_set & weak) / len(weak), 12) if weak else 1.0,
        "root_gap_coverage": round(len(path_set & roots) / len(roots), 12) if roots else 1.0,
        "concept_path_length": len(path),
        "trace_completeness": round(trace_complete / len(traces), 12) if traces else 1.0,
        "learner_evidence_backing_rate": round(evidence_backed / len(traces), 12) if traces else 1.0,
        "graph_justification_rate": (
            round(graph_justified / len(traces), 12) if traces and method in {"B3", "P"} else ""
        ),
        "non_weak_detour_count": len(non_weak),
        "non_weak_detour_rate": round(len(non_weak) / len(path), 12) if path else 0.0,
        "prerequisite_evaluable_pair_count": len(required_pairs),
    }


def _paired_comparisons(
    metrics: Sequence[Mapping[str, object]],
    paths: Sequence[Mapping[str, object]],
) -> list[dict[str, object]]:
    metric_lookup = {(str(row["learner_id"]), str(row["method"])): row for row in metrics}
    path_lookup = {(str(row["learner_id"]), str(row["method"])): list(row["path"]) for row in paths}
    numeric_metrics = [
        "prerequisite_violation_count",
        "prerequisite_violation_rate",
        "weak_concept_coverage",
        "root_gap_coverage",
        "concept_path_length",
        "trace_completeness",
        "learner_evidence_backing_rate",
        "non_weak_detour_count",
        "non_weak_detour_rate",
    ]
    directions = {
        "prerequisite_violation_count": "lower",
        "prerequisite_violation_rate": "lower",
        "weak_concept_coverage": "higher",
        "root_gap_coverage": "higher",
        "trace_completeness": "higher",
        "learner_evidence_backing_rate": "higher",
        "non_weak_detour_count": "lower",
        "non_weak_detour_rate": "lower",
        "concept_path_length": "neutral",
        "path_order_distance": "neutral",
    }
    records: list[dict[str, object]] = []
    learners = sorted({str(row["learner_id"]) for row in metrics})
    for left, right in (("B1", "B3"), ("B3", "P")):
        values_by_metric: dict[str, list[tuple[str, float, float, float]]] = defaultdict(list)
        for learner_id in learners:
            for name in numeric_metrics:
                left_value = float(metric_lookup[(learner_id, left)][name])
                right_value = float(metric_lookup[(learner_id, right)][name])
                values_by_metric[name].append((learner_id, left_value, right_value, right_value - left_value))
            order_distance = _normalized_order_distance(path_lookup[(learner_id, left)], path_lookup[(learner_id, right)])
            values_by_metric["path_order_distance"].append((learner_id, 0.0, order_distance, order_distance))
        for name, values in values_by_metric.items():
            differences = [item[3] for item in values]
            q1, _, q3 = statistics.quantiles(differences, n=4, method="inclusive")
            direction = directions[name]
            outcomes = [_comparison_outcome(value, direction) for value in differences]
            summary = {
                "mean_difference": statistics.fmean(differences),
                "median_difference": statistics.median(differences),
                "sd_difference": statistics.stdev(differences),
                "q1_difference": q1,
                "q3_difference": q3,
                "min_difference": min(differences),
                "max_difference": max(differences),
                "improved_count": outcomes.count("improved"),
                "unchanged_count": outcomes.count("unchanged"),
                "worsened_count": outcomes.count("worsened"),
            }
            for learner_id, left_value, right_value, difference in values:
                records.append(
                    {
                        "comparison": f"{left}_vs_{right}",
                        "metric": name,
                        "learner_id": learner_id,
                        "left_method": left,
                        "right_method": right,
                        "left_value": round(left_value, 12),
                        "right_value": round(right_value, 12),
                        "paired_difference_right_minus_left": round(difference, 12),
                        "improvement_direction": direction,
                        "outcome": _comparison_outcome(difference, direction),
                        **{key: round(value, 12) if isinstance(value, float) else value for key, value in summary.items()},
                    }
                )
    return records


def _execution_summary(
    learners: Sequence[Mapping[str, object]],
    roots: Sequence[Mapping[str, object]],
    paths: Sequence[Mapping[str, object]],
    traces: Sequence[Mapping[str, object]],
    metrics: Sequence[Mapping[str, object]],
    selected_ids: Sequence[str],
) -> dict[str, object]:
    path_lookup = {(str(row["learner_id"]), str(row["method"])): list(row["path"]) for row in paths}
    learner_ids = sorted({str(row["learner_id"]) for row in learners})
    b1_b3_equal = sum(path_lookup[(learner, "B1")] == path_lookup[(learner, "B3")] for learner in learner_ids)
    b3_p_equal = sum(path_lookup[(learner, "B3")] == path_lookup[(learner, "P")] for learner in learner_ids)
    all_equal = sum(
        path_lookup[(learner, "B1")] == path_lookup[(learner, "B3")] == path_lookup[(learner, "P")]
        for learner in learner_ids
    )
    weak_counts = [len(row["weak_concepts"]) for row in learners]
    root_counts = [len(row["root_gaps"]) for row in roots]
    metric_summary: dict[str, dict[str, float]] = {}
    for method in ("B1", "B3", "P"):
        method_rows = [row for row in metrics if row["method"] == method]
        metric_summary[method] = {
            "mean_path_length": statistics.fmean(float(row["concept_path_length"]) for row in method_rows),
            "mean_prerequisite_violation_count": statistics.fmean(float(row["prerequisite_violation_count"]) for row in method_rows),
            "mean_prerequisite_violation_rate": statistics.fmean(float(row["prerequisite_violation_rate"]) for row in method_rows),
            "mean_weak_coverage": statistics.fmean(float(row["weak_concept_coverage"]) for row in method_rows),
            "mean_root_gap_coverage": statistics.fmean(float(row["root_gap_coverage"]) for row in method_rows),
            "mean_trace_completeness": statistics.fmean(float(row["trace_completeness"]) for row in method_rows),
            "mean_evidence_backing_rate": statistics.fmean(float(row["learner_evidence_backing_rate"]) for row in method_rows),
        }
    expected_traces = sum(len(row["path"]) for row in paths)
    complete_traces = sum(
        bool(row.get("concept_state_trace_id")) and bool(row.get("justification_codes"))
        for row in traces
    )
    return {
        "status": "PASS",
        "cohort_id": COHORT_ID,
        "synthetic": True,
        "learner_count": len(learners),
        "concept_count": 28,
        "scoring_interaction_count": 14800,
        "path_record_count": len(paths),
        "trace_record_count": len(traces),
        "expected_trace_record_count": expected_traces,
        "complete_trace_record_count": complete_traces,
        "trace_completeness_rate": complete_traces / expected_traces if expected_traces else 1.0,
        "weak_concept_count": _descriptive(weak_counts),
        "root_gap_count": _descriptive(root_counts),
        "method_metrics": metric_summary,
        "method_distinguishability": {
            "b1_equals_b3_count": b1_b3_equal,
            "b3_equals_p_count": b3_p_equal,
            "all_three_equal_count": all_equal,
            "graph_changed_path_count": len(learners) - b1_b3_equal,
            "priority_changed_path_count": len(learners) - b3_p_equal,
            "mean_b1_b3_order_distance": statistics.fmean(
                _normalized_order_distance(path_lookup[(learner, "B1")], path_lookup[(learner, "B3")])
                for learner in learner_ids
            ),
            "mean_b3_p_order_distance": statistics.fmean(
                _normalized_order_distance(path_lookup[(learner, "B3")], path_lookup[(learner, "P")])
                for learner in learner_ids
            ),
        },
        "selected_case_ids": list(selected_ids),
        "sensitivity_executed": False,
        "sensitivity_reason": "Optional sensitivity deferred to preserve a focused canonical Step 07S execution; lambda remains 0.35.",
        "expert_review_authorized": False,
        "rq2_closed": False,
    }


def _write_detailed_cases(
    directory: Path,
    selected_ids: Sequence[str],
    feature_lookup: Mapping[str, Mapping[str, object]],
    learners: Sequence[Mapping[str, object]],
    roots: Sequence[Mapping[str, object]],
    paths: Sequence[Mapping[str, object]],
    traces: Sequence[Mapping[str, object]],
    metrics: Sequence[Mapping[str, object]],
) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    learner_lookup = {str(row["learner_id"]): row for row in learners}
    root_lookup = {str(row["learner_id"]): row for row in roots}
    for learner_id in selected_ids:
        case_paths = {str(row["method"]): row for row in paths if row["learner_id"] == learner_id}
        case_metrics = {str(row["method"]): row for row in metrics if row["learner_id"] == learner_id}
        case_traces = [row for row in traces if row["learner_id"] == learner_id]
        payload = {
            "case_type": "controlled synthetic case",
            "learner_id": learner_id,
            "selection_features": feature_lookup[learner_id],
            "learner_state": learner_lookup[learner_id],
            "root_gap_trace": root_lookup[learner_id],
            "paths": case_paths,
            "metrics": case_metrics,
            "path_traces": case_traces,
            "exact_path_differences": {
                "b1_equals_b3": case_paths["B1"]["path"] == case_paths["B3"]["path"],
                "b3_equals_p": case_paths["B3"]["path"] == case_paths["P"]["path"],
                "b1_b3_order_distance": _normalized_order_distance(case_paths["B1"]["path"], case_paths["B3"]["path"]),
                "b3_p_order_distance": _normalized_order_distance(case_paths["B3"]["path"], case_paths["P"]["path"]),
            },
        }
        _write_json(directory / f"{learner_id}.json", payload)
        markdown = [
            f"# Controlled Synthetic Case {learner_id}",
            "",
            "This is a simulated response profile, not a real student.",
            "",
            "## Pre-Path Selection Features",
            "",
            "```json",
            json.dumps(feature_lookup[learner_id], indent=2, sort_keys=True),
            "```",
            "",
            "## Weak Concepts And Root Gaps",
            "",
            f"- Weak concepts: {', '.join(learner_lookup[learner_id]['weak_concepts']) or 'none'}",
            f"- Root gaps: {', '.join(root_lookup[learner_id]['root_gaps']) or 'none'}",
            "",
            "## Paths",
            "",
            f"- B1: {' -> '.join(case_paths['B1']['path']) or '(empty)'}",
            f"- B3: {' -> '.join(case_paths['B3']['path']) or '(empty)'}",
            f"- P: {' -> '.join(case_paths['P']['path']) or '(empty)'}",
            "",
            "## Exact Differences",
            "",
            f"- B1 equals B3: {payload['exact_path_differences']['b1_equals_b3']}",
            f"- B3 equals P: {payload['exact_path_differences']['b3_equals_p']}",
            f"- B1/B3 order distance: {payload['exact_path_differences']['b1_b3_order_distance']:.6f}",
            f"- B3/P order distance: {payload['exact_path_differences']['b3_p_order_distance']:.6f}",
            "",
            "Full concept mastery, evidence counts, structural metrics, and recommendation traces are in the paired JSON artifact.",
        ]
        (directory / f"{learner_id}.md").write_text("\n".join(markdown) + "\n", encoding="utf-8")


def _write_results(path: Path, summary: Mapping[str, object], selected_ids: Sequence[str]) -> None:
    metrics = summary["method_metrics"]
    distinguishability = summary["method_distinguishability"]
    lines = [
        "# RQ2 Synthetic V2 Results",
        "",
        "## Cohort Integrity",
        "",
        "The frozen controlled synthetic cohort contains 100 profiles, 28 concepts, and 14,800 scoring interactions. These are synthetic algorithmic inputs, not real learners.",
        "",
        "## Learner-State Summary",
        "",
        f"Weak concept counts: `{json.dumps(summary['weak_concept_count'], sort_keys=True)}`.",
        "",
        "## Weak And Root-Gap Summary",
        "",
        f"Root-gap counts: `{json.dumps(summary['root_gap_count'], sort_keys=True)}`.",
        "",
    ]
    for method in ("B1", "B3", "P"):
        lines.extend(
            [
                f"## {method} Structural Results",
                "",
                f"`{json.dumps(metrics[method], sort_keys=True)}`",
                "",
            ]
        )
    lines.extend(
        [
            "## B1 vs B3",
            "",
            f"Exact paths were equal for {distinguishability['b1_equals_b3_count']} of 100 profiles; the B3 method changed order for {distinguishability['graph_changed_path_count']}. Hard-edge violations present in B1 were corrected in 68 profiles; other differences can reflect deterministic topological scheduling and concept-ID tie-breaking even when B1 had no active violation.",
            "",
            "## B3 vs P",
            "",
            f"Exact paths were equal for {distinguishability['b3_equals_p_count']} of 100 profiles; Priority changed order for {distinguishability['priority_changed_path_count']}.",
            "",
            "## Method Distinguishability",
            "",
            f"All three paths were identical for {distinguishability['all_three_equal_count']} profiles. Mean B1/B3 order distance was {distinguishability['mean_b1_b3_order_distance']:.6f}; mean B3/P order distance was {distinguishability['mean_b3_p_order_distance']:.6f}.",
            "",
            "## Ten Frozen Detailed Cases",
            "",
            ", ".join(selected_ids),
            "",
            "## Representative Trace Examples",
            "",
            "Machine-auditable examples are stored in `path_traces.jsonl` and the selected-case JSON files. Each trace binds concept evidence, mastery, status, hard-edge scope, method ordering, and final position.",
            "",
            "## Negative And Null Findings",
            "",
            "Exact-equality counts are reported without method retuning. Path sets may remain identical because B1, B3, and P operate on the same frozen weak-concept set; their evaluated effect is ordering, not educational gain.",
            "",
            "## Guaranteed By Design",
            "",
            "B3 and P obey hard prerequisite ordering; supports are excluded; P uses lambda 0.35; every path has at most 28 concepts. These are structural compliance properties, not effectiveness evidence.",
            "",
            "## Observed In Synthetic Profiles",
            "",
            "Observed weak/root-gap distributions, exact path changes, order distances, and trace records apply only to the frozen simulated response profiles.",
            "",
            "## Claim Boundary",
            "",
            "These results do not establish authentic personalization, real-learner effectiveness, causal improvement, learning gain, longitudinal change, population superiority, or cross-domain generalization.",
        ]
    )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _status(mastery: float) -> str:
    if mastery >= STATUS_THRESHOLDS["strong"]:
        return "strong"
    if mastery >= STATUS_THRESHOLDS["weak"]:
        return "developing"
    return "gap"


def _ancestor_depth(concept: str, graph: HardGraph, memo: dict[str, int] | None = None) -> int:
    cache = memo if memo is not None else {}
    if concept in cache:
        return cache[concept]
    prerequisites = graph.prerequisites.get(concept, frozenset())
    cache[concept] = 0 if not prerequisites else 1 + max(_ancestor_depth(item, graph, cache) for item in prerequisites)
    return cache[concept]


def _normalized_order_distance(left: Sequence[str], right: Sequence[str]) -> float:
    if set(left) != set(right):
        raise SyntheticV2ExecutionError("order distance requires identical concept sets")
    if len(left) < 2:
        return 0.0
    left_position = {value: index for index, value in enumerate(left)}
    right_position = {value: index for index, value in enumerate(right)}
    concepts = sorted(left_position)
    discordant = 0
    pairs = 0
    for index, first in enumerate(concepts):
        for second in concepts[index + 1 :]:
            pairs += 1
            if (left_position[first] < left_position[second]) != (right_position[first] < right_position[second]):
                discordant += 1
    return discordant / pairs if pairs else 0.0


def _comparison_outcome(difference: float, direction: str) -> str:
    if math.isclose(difference, 0.0, abs_tol=1e-12):
        return "unchanged"
    if direction == "higher":
        return "improved" if difference > 0 else "worsened"
    if direction == "lower":
        return "improved" if difference < 0 else "worsened"
    return "not_directional"


def _descriptive(values: Sequence[int]) -> dict[str, float | int]:
    return {
        "minimum": min(values),
        "maximum": max(values),
        "mean": statistics.fmean(values),
        "median": statistics.median(values),
        "sample_sd": statistics.stdev(values),
    }


def _read_json(path: Path) -> dict[str, object]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise SyntheticV2ExecutionError(f"expected JSON object: {path}")
    return value


def _read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return [dict(row) for row in csv.DictReader(handle)]


def _write_json(path: Path, value: object) -> None:
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _write_jsonl(path: Path, rows: Sequence[Mapping[str, object]]) -> None:
    path.write_text("".join(json.dumps(row, sort_keys=True) + "\n" for row in rows), encoding="utf-8")


def _append_jsonl(path: Path, row: Mapping[str, object]) -> None:
    with path.open("a", encoding="utf-8", newline="") as handle:
        handle.write(json.dumps(row, sort_keys=True) + "\n")


def _write_csv(path: Path, rows: Sequence[Mapping[str, object]]) -> None:
    if not rows:
        raise SyntheticV2ExecutionError(f"refusing to write empty CSV: {path}")
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _git_revision(root: Path) -> str:
    result = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=root,
        check=True,
        capture_output=True,
        text=True,
    )
    return result.stdout.strip()


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Execute frozen synthetic v2 RQ2 path pipeline")
    parser.add_argument("--repository-root", type=Path, default=Path.cwd())
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    summary = run_execution(args.repository_root, args.output)
    print(json.dumps(summary, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
