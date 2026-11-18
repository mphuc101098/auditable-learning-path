"""Fail-closed RQ2 baseline orchestrator over normalized learner states."""

from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable, Mapping, Sequence

from research_plan.final_experiments.protocol_gate import assert_rq2_final_execution_allowed
from research_plan.final_experiments.rq2_methods import (
    HardGraph,
    concept_path_metrics,
    graph_only_path,
    kt_graph_path,
    mastery_only_path,
    priority_score,
    proposed_path,
    random_weak_path,
    root_gaps,
    validate_path_semantics,
)
from research_plan.final_experiments.rq2_expert_review import generate_blinded_review_package
from research_plan.final_experiments.rq2_sensitivity import run_priority_sensitivity
from research_plan.final_experiments.rq2_statistics import run_paired_comparisons

RANDOM_SEEDS = (20260824, 20260825, 20260826, 20260827, 20260828)
METHODS = ("B0", "B1", "B2", "B3", "PROPOSED")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run protocol-gated RQ2 path analysis")
    parser.add_argument("--learners", type=Path, required=True)
    parser.add_argument("--graph", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--mode", choices=("dry-run", "final"), default="dry-run")
    parser.add_argument("--research-root", type=Path)
    parser.add_argument("--bootstrap-replicates", type=int, default=1000)
    args = parser.parse_args(argv)
    learner_payload = json.loads(args.learners.read_text(encoding="utf-8"))
    learners = learner_payload.get("learners") if isinstance(learner_payload, dict) else learner_payload
    if not isinstance(learners, list):
        raise ValueError("learner input must be a JSON array or an object with learners")
    graph = _load_hard_graph(args.graph)
    result = run_rq2_analysis(
        learners=learners,
        graph=graph,
        output_dir=args.output,
        mode=args.mode,
        research_root=args.research_root,
        bootstrap_replicates=args.bootstrap_replicates,
    )
    print(json.dumps({"status": result["status"], "output": str(args.output)}, sort_keys=True))
    return 0


def run_rq2_analysis(
    *,
    learners: Sequence[Mapping[str, object]],
    graph: HardGraph,
    output_dir: Path,
    mode: str,
    research_root: Path | None = None,
    bootstrap_replicates: int = 1000,
) -> dict[str, object]:
    """Run the full automated RQ2 path-analysis surface and review packaging."""

    baseline = run_rq2_baselines(
        learners=learners,
        graph=graph,
        output_dir=output_dir,
        mode=mode,
        research_root=research_root,
    )
    comparisons = run_paired_comparisons(
        baseline["metricRecords"],
        bootstrap_replicates=bootstrap_replicates,
        seed=20260824,
    )
    sensitivity = run_priority_sensitivity(learners, graph)
    review_learners, review_paths = _review_inputs(baseline["pathRecords"])
    review_package, review_key = generate_blinded_review_package(
        review_learners,
        review_paths,
        seed=20260824,
    )
    _write_json(output_dir / "rq2_paired_comparisons.json", comparisons)
    _write_jsonl(output_dir / "rq2_sensitivity.jsonl", sensitivity)
    _write_json(output_dir / "rq2_expert_review_blinded.json", review_package)
    _write_json(output_dir / "rq2_expert_review_key.restricted.json", review_key)
    return {
        **baseline,
        "pairedComparisons": comparisons,
        "sensitivity": sensitivity,
        "expertReviewPackage": review_package,
    }


def run_rq2_baselines(
    *,
    learners: Sequence[Mapping[str, object]],
    graph: HardGraph,
    output_dir: Path,
    mode: str,
    research_root: Path | None = None,
) -> dict[str, object]:
    if mode not in {"dry-run", "final"}:
        raise ValueError("mode must be dry-run or final")
    protocol_version: str | None = None
    if mode == "final":
        root = research_root or Path(__file__).resolve().parents[2] / "final_research"
        protocol_version = assert_rq2_final_execution_allowed(root)

    output_dir.mkdir(parents=True, exist_ok=True)
    metric_records: list[dict[str, object]] = []
    random_metric_records: list[dict[str, object]] = []
    path_records: list[dict[str, object]] = []

    seen: set[str] = set()
    for raw in learners:
        learner = _validate_learner(raw, graph)
        learner_id = learner["learnerId"]
        if learner_id in seen:
            raise ValueError(f"duplicate learnerId: {learner_id}")
        seen.add(learner_id)
        mastery = learner["mastery"]
        weak = learner["weakConcepts"]
        roots = root_gaps(weak, graph)

        random_rows: list[dict[str, object]] = []
        for seed in RANDOM_SEEDS:
            path = random_weak_path(weak, seed=seed)
            row = _path_record(learner, "B0", path, weak, roots, mastery, graph, seed=seed)
            row["metrics"]["prerequisite_violation_rate"] = None
            row["metrics"]["prerequisite_coverage"] = None
            random_rows.append(row)
            random_metric_records.append(_metric_record(row))
            path_records.append(row)
        metric_records.append(_average_random_metrics(learner_id, random_rows))

        method_paths = {
            "B1": mastery_only_path(weak, mastery),
            "B2": graph_only_path(weak, graph),
            "B3": kt_graph_path(weak, graph),
            "PROPOSED": proposed_path(weak, mastery, graph),
        }
        for method, path in method_paths.items():
            row = _path_record(learner, method, path, weak, roots, mastery, graph)
            path_records.append(row)
            metric_records.append(_metric_record(row))

    manifest = {
        "lane": "RQ2",
        "mode": mode,
        "status": "FINAL_COMPLETE" if mode == "final" else "DRY_RUN_COMPLETE",
        "finalGateOpened": mode == "final",
        "protocolVersion": protocol_version,
        "createdAt": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "learnerCount": len(seen),
        "methods": list(METHODS),
        "randomSeeds": list(RANDOM_SEEDS),
        "graphFingerprint": _graph_fingerprint(graph),
        "claimBoundary": (
            "Final RQ2 evidence" if mode == "final" else "Dry-run validation only; no final RQ2 claims"
        ),
    }
    _write_jsonl(output_dir / "rq2_path_records.jsonl", path_records)
    _write_jsonl(output_dir / "rq2_metric_records.jsonl", metric_records)
    _write_jsonl(output_dir / "rq2_random_seed_metrics.jsonl", random_metric_records)
    _write_json(output_dir / "rq2_run_manifest.json", manifest)
    return {
        "status": manifest["status"],
        "manifest": manifest,
        "pathRecords": path_records,
        "metricRecords": metric_records,
        "randomMetricRecords": random_metric_records,
    }


def _validate_learner(raw: Mapping[str, object], graph: HardGraph) -> dict[str, object]:
    learner_id = raw.get("learnerId")
    mapping_version = raw.get("mappingVersion", "unspecified")
    mastery_raw = raw.get("mastery")
    states_raw = raw.get("states")
    evidence_raw = raw.get("evidenceByConcept")
    if not isinstance(learner_id, str) or not learner_id.strip():
        raise ValueError("learnerId is required")
    if not isinstance(mapping_version, str) or not mapping_version.strip():
        raise ValueError("mappingVersion is required")
    if not isinstance(mastery_raw, Mapping) or not isinstance(states_raw, Mapping):
        raise ValueError("mastery and states mappings are required")
    if not isinstance(evidence_raw, Mapping):
        raise ValueError("evidenceByConcept mapping is required")
    mastery = {str(key): float(value) for key, value in mastery_raw.items()}
    unknown = set(mastery) - graph.concepts
    if unknown:
        raise ValueError(f"learner mastery contains unknown concepts: {sorted(unknown)}")
    weak = {
        str(concept)
        for concept, state in states_raw.items()
        if str(state).lower() in {"gap", "developing"}
    }
    if weak - set(mastery):
        raise ValueError("weak concepts must have mastery values")
    return {
        "learnerId": learner_id.strip(),
        "totalScore": float(raw.get("totalScore", 0.0)),
        "mappingVersion": mapping_version.strip(),
        "mastery": mastery,
        "states": {str(key): str(value) for key, value in states_raw.items()},
        "evidenceByConcept": {
            str(key): [str(item) for item in value]
            for key, value in evidence_raw.items()
            if isinstance(value, Sequence) and not isinstance(value, str)
        },
        "weakConcepts": weak,
    }


def _path_record(
    learner: Mapping[str, object],
    method: str,
    path: Sequence[str],
    weak: Iterable[str],
    roots: Iterable[str],
    mastery: Mapping[str, float],
    graph: HardGraph,
    *,
    seed: int | None = None,
) -> dict[str, object]:
    weak_set = set(weak)
    states = learner["states"]
    evidence = learner["evidenceByConcept"]
    trace = []
    actions = 0
    for concept in path:
        state = str(states.get(concept, "prerequisite_added"))
        action = "study_and_practice" if state == "gap" else "review"
        actions += 2 if state == "gap" else 1
        item: dict[str, object] = {
            "conceptId": concept,
            "sourceInteractions": evidence.get(concept, [f"no_direct_response:{concept}"]),
            "mappingVersion": learner["mappingVersion"],
            "mastery": mastery[concept],
            "state": state,
            "action": action,
        }
        if method in {"B2", "B3", "PROPOSED"}:
            item["graphRationale"] = "hard-prerequisite topological eligibility"
        if method == "PROPOSED":
            item["priorityRationale"] = {
                "formula": "(1-mastery)+0.35*direct_prerequisite_deficiency",
                "score": priority_score(concept, mastery, graph),
            }
        trace.append(item)
    semantics = validate_path_semantics(
        method=method,
        path=path,
        weak=weak_set,
        graph=graph,
    )
    metrics = concept_path_metrics(
        path=path,
        weak=weak_set,
        root_gaps=roots,
        mastery=mastery,
        graph=graph,
        instructional_action_count=actions,
        method=method,
        traceability_records=trace,
    )
    return {
        "learnerId": learner["learnerId"],
        "totalScore": learner["totalScore"],
        "method": method,
        "randomSeed": seed,
        "weakConcepts": sorted(weak_set),
        "rootGaps": sorted(roots),
        "path": list(path),
        "prerequisiteConceptsAdded": sorted(set(path) - weak_set),
        "traceability": trace,
        "semanticsValidation": semantics,
        "metrics": metrics,
    }


def _metric_record(path_record: Mapping[str, object]) -> dict[str, object]:
    return {
        "learnerId": path_record["learnerId"],
        "method": path_record["method"],
        "randomSeed": path_record["randomSeed"],
        "metrics": path_record["metrics"],
    }


def _average_random_metrics(learner_id: str, rows: Sequence[Mapping[str, object]]) -> dict[str, object]:
    names = rows[0]["metrics"].keys()
    averaged: dict[str, float | int | None] = {}
    for name in names:
        values = [row["metrics"][name] for row in rows if row["metrics"][name] is not None]
        averaged[name] = sum(float(value) for value in values) / len(values) if values else None
    return {"learnerId": learner_id, "method": "B0", "randomSeed": None, "metrics": averaged}


def _review_inputs(
    path_records: Sequence[Mapping[str, object]],
) -> tuple[list[dict[str, object]], dict[str, dict[str, list[str]]]]:
    learners: dict[str, dict[str, object]] = {}
    paths: dict[str, dict[str, list[str]]] = {}
    for record in path_records:
        method = str(record["method"])
        if method == "B0" and record["randomSeed"] != RANDOM_SEEDS[0]:
            continue
        learner_id = str(record["learnerId"])
        paths.setdefault(learner_id, {})[method] = list(record["path"])
        if method == "PROPOSED":
            learners[learner_id] = {
                "learnerId": learner_id,
                "totalScore": record["totalScore"],
                "rootGaps": list(record["rootGaps"]),
                "evidence": {
                    "weakConcepts": list(record["weakConcepts"]),
                    "rootGaps": list(record["rootGaps"]),
                    "traceability": list(record["traceability"]),
                },
            }
    return list(learners.values()), paths


def _graph_fingerprint(graph: HardGraph) -> str:
    payload = {
        "concepts": sorted(graph.concepts),
        "prerequisites": {key: sorted(value) for key, value in sorted(graph.prerequisites.items())},
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode("utf-8")).hexdigest()


def _load_hard_graph(path: Path) -> HardGraph:
    payload = json.loads(path.read_text(encoding="utf-8"))
    nodes = payload.get("nodes") if isinstance(payload, dict) else None
    edges = payload.get("edges") if isinstance(payload, dict) else None
    if not isinstance(nodes, list) or not isinstance(edges, list):
        raise ValueError("graph must contain nodes and edges arrays")
    return HardGraph.from_relations(
        concepts=[str(node["conceptId"]) for node in nodes],
        relations=[
            (str(edge["from"]), str(edge["to"]), str(edge.get("relation", "prerequisite")))
            for edge in edges
        ],
    )


def _write_json(path: Path, value: object) -> None:
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _write_jsonl(path: Path, rows: Sequence[Mapping[str, object]]) -> None:
    text = "".join(json.dumps(row, sort_keys=True) + "\n" for row in rows)
    path.write_text(text, encoding="utf-8")


if __name__ == "__main__":
    raise SystemExit(main())
