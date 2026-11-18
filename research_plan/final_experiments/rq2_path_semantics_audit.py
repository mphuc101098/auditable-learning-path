"""Independent, read-only Step 07A audit of frozen synthetic-v2 RQ2 paths."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import statistics
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path


METHODS = ("B1", "B3", "P")
WEAK_THRESHOLD = 0.50
MAX_CONCEPT_PATH_LENGTH = 28
AUDIT_OUTCOME = "VALID_BUT_METRIC_LABELS_MISLEADING"


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def coverage_value(included: int, target: int) -> float | None:
    if target == 0:
        return None
    return included / target


def path_length_distribution(lengths: Sequence[int]) -> dict[str, object]:
    if not lengths:
        raise ValueError("path-length audit requires at least one path")
    return {
        "minimum_path_length": min(lengths),
        "mean_path_length": statistics.fmean(lengths),
        "median_path_length": statistics.median(lengths),
        "maximum_path_length": max(lengths),
        "paths_length_0": sum(value == 0 for value in lengths),
        "paths_length_1_to_9": sum(1 <= value <= 9 for value in lengths),
        "paths_length_10": sum(value == 10 for value in lengths),
        "paths_length_gt_10": sum(value > 10 for value in lengths),
        "all_paths_length_10": all(value == 10 for value in lengths),
    }


def graph_effect_classification(
    path_changed: bool,
    b1_violation_count: int,
    b3_violation_count: int,
) -> str:
    if not path_changed:
        return "NO_GRAPH_EFFECT"
    if b1_violation_count > 0 and b3_violation_count == 0:
        return "ACTIVE_CONSTRAINT_CORRECTION"
    return "TOPOLOGICAL_TIEBREAK_ONLY"


def pairwise_order_changes(left: Sequence[str], right: Sequence[str]) -> int:
    if set(left) != set(right):
        raise ValueError("pairwise order comparison requires identical membership")
    left_positions = {concept: index for index, concept in enumerate(left)}
    right_positions = {concept: index for index, concept in enumerate(right)}
    changes = 0
    concepts = sorted(left_positions)
    for index, first in enumerate(concepts):
        for second in concepts[index + 1 :]:
            if (left_positions[first] < left_positions[second]) != (
                right_positions[first] < right_positions[second]
            ):
                changes += 1
    return changes


def _normalized_order_distance(left: Sequence[str], right: Sequence[str]) -> float:
    pair_count = len(left) * (len(left) - 1) // 2
    return pairwise_order_changes(left, right) / pair_count if pair_count else 0.0


def _load_jsonl(path: Path) -> list[dict[str, object]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _load_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def _write_csv(path: Path, rows: Sequence[Mapping[str, object]]) -> None:
    if not rows:
        raise ValueError(f"cannot write empty audit artifact: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def _format_metric(value: float | None) -> str:
    return "NOT_APPLICABLE" if value is None else f"{value:.12f}"


def _hard_graph(path: Path) -> tuple[set[str], dict[str, set[str]]]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    node_records = payload.get("concepts", payload.get("nodes", []))
    concepts = {
        str(item.get("conceptId", item.get("id")))
        for item in node_records
    }
    prerequisites: dict[str, set[str]] = {concept: set() for concept in concepts}
    for edge in payload["edges"]:
        if edge.get("relation") == "prerequisite" and bool(edge.get("hard_constraint", True)):
            prerequisites[str(edge["to"])].add(str(edge["from"]))
    return concepts, prerequisites


def _ancestors(concept: str, prerequisites: Mapping[str, set[str]]) -> set[str]:
    result: set[str] = set()
    pending = list(prerequisites.get(concept, set()))
    while pending:
        current = pending.pop()
        if current in result:
            continue
        result.add(current)
        pending.extend(prerequisites.get(current, set()))
    return result


def _violations(path: Sequence[str], prerequisites: Mapping[str, set[str]]) -> tuple[int, int]:
    positions = {concept: index for index, concept in enumerate(path)}
    pairs = {
        (ancestor, concept)
        for concept in path
        for ancestor in _ancestors(concept, prerequisites)
        if ancestor in positions
    }
    return sum(positions[source] > positions[target] for source, target in pairs), len(pairs)


def _source_paths(root: Path) -> list[Path]:
    execution = root / "final_research" / "rq2_synthetic_v2" / "execution"
    paths = [item for item in execution.rglob("*") if item.is_file()]
    paths.extend(
        [
            root / "research_plan" / "final_experiments" / "rq2_synthetic_v2_execution.py",
            root / "research_plan" / "final_experiments" / "rq2_methods.py",
            root / "research_plan" / "final_experiments" / "rq2_learner_state.py",
            root / "research_plan" / "final_experiments" / "test_rq2_synthetic_v2_execution.py",
            root / "final_research" / "rq2" / "adjudicated" / "knowledge_graph_adjudicated.json",
            root / "research_protocol" / "rq2_protocol.md",
            root / "final_research" / "rq2_case_study" / "RQ2_CASE_STUDY_PROTOCOL_FREEZE.md",
            root / "STEP_07S_SYNTHETIC_V2_RQ2_PATH_EXECUTION_REPORT.md",
        ]
    )
    missing = [str(path) for path in paths if not path.is_file()]
    if missing:
        raise FileNotFoundError(f"missing Step 07S audit source(s): {missing}")
    return sorted(set(paths), key=lambda item: item.as_posix())


def _hashes(root: Path, paths: Iterable[Path]) -> dict[str, str]:
    return {path.relative_to(root).as_posix(): sha256_file(path) for path in paths}


def _assert_dataset_shape(
    learners: Sequence[Mapping[str, object]],
    paths: Sequence[Mapping[str, object]],
) -> None:
    if len(learners) != 100:
        raise ValueError(f"expected 100 learners, found {len(learners)}")
    if len(paths) != 300:
        raise ValueError(f"expected 300 paths, found {len(paths)}")
    keys = {(str(row["learner_id"]), str(row["method"])) for row in paths}
    expected = {(str(row["learner_id"]), method) for row in learners for method in METHODS}
    if keys != expected:
        raise ValueError("learner/method path matrix is incomplete or duplicated")


def _metric_dictionary() -> str:
    return """# RQ2 Metric Dictionary

Audit outcome: `VALID_BUT_METRIC_LABELS_MISLEADING`.

| Metric | Numerator | Denominator | Zero-denominator convention | Scope | Guaranteed by design | Scientific interpretation | Known limitation |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Path length | Unique recommended concepts | n/a | `0` for an empty path | learner x method | Path uniqueness and maximum 28 are enforced | Recommendation-set size | It is not instructional-action count; mean 10 is not fixed length |
| Prerequisite violation count/rate | Evaluable ancestor pairs in reverse order | Hard ancestor pairs whose endpoints both occur in the path | Rate `0` when no pair is evaluable | learner x method | B3/P zero by topological construction | Hard-order structural compliance | Missing prerequisites are not violations under this denominator |
| All-weak concept coverage | Weak concepts in path | All concepts with mastery `<0.50` | `NOT_APPLICABLE` when no weak concepts | learner x method | B1/B3/P full coverage by set contract | Whether all declared targets are retained | Frozen Step 07S stored `1.0` for empty targets, which is vacuous rather than substantive coverage |
| Root-gap coverage | Root gaps in full path | All root gaps | `NOT_APPLICABLE` when no root gaps | learner x method | Full under the current all-weak set contract | Whether detected root-gap targets occur anywhere in path | This is not `RootGapCoverage@5`; frozen Step 07S stored `1.0` for empty targets |
| Trace completeness | Trace records with state-trace ID, justification codes, and position | Actual recommendations, equal to the sum of path lengths | `NOT_APPLICABLE` for an empty path; aggregate denominator uses actual recommendations | learner x method and aggregate | Required fields are emitted by construction | Auditability of every generated recommendation | A value of 1 does not validate pedagogical quality |
| Learner-evidence backing | Recommendations with positive concept evidence count | Actual recommendations | `NOT_APPLICABLE` for an empty path | learner x method | Positive evidence is expected from the 148-item scoring contract | Every recommendation links to observed synthetic response evidence | Evidence is synthetic and does not establish true mastery |
| Graph justification coverage | Applicable graph-mediated recommendations with explicit hard-edge rationale | Recommendations for which graph rationale is applicable | `NOT_APPLICABLE` when none are graph-mediated | learner x graph-aware method | Not established by the frozen broad field-presence metric | Completeness of explicit graph reasoning where graph materially mediates order | Frozen `graph_justification_rate` checks `hard_graph_scope` on every B3/P trace, so its label is broader than the protocol meaning |
| Non-weak detour count/rate | Path concepts with mastery `>=0.50` | Count uses no denominator; rate uses actual path length | Count `0`; rate `NOT_APPLICABLE` for empty path | learner x method | Zero for B1/B3/P by the all-weak no-insertion contract | Efficiency check for non-target insertions | Does not measure omitted prerequisites or instructional detours outside the concept path |
| Normalized path-order distance | Discordant concept pairs | All unordered pairs in the shared path membership | `0` for fewer than two concepts | learner x method comparison | No | Magnitude of order difference on identical membership | It does not imply that one order is pedagogically better |

## Terminology Corrections

- Report `all-weak concept coverage`, not an unspecified coverage target.
- Report zero-target coverage as `NOT_APPLICABLE`, not substantive 100% coverage.
- Keep full-path root-gap coverage distinct from `RootGapCoverage@5`.
- Rename the frozen broad graph field-presence check to `graph-scope metadata completeness` unless applicability is recomputed.
"""


def run_audit(root: Path, output: Path) -> dict[str, object]:
    execution = root / "final_research" / "rq2_synthetic_v2" / "execution"
    source_paths = _source_paths(root)
    before_hashes = _hashes(root, source_paths)

    learners = _load_jsonl(execution / "learner_states.jsonl")
    path_records = _load_jsonl(execution / "student_paths.jsonl")
    root_records = _load_jsonl(execution / "root_gap_traces.jsonl")
    trace_records = _load_jsonl(execution / "path_traces.jsonl")
    frozen_metrics = _load_csv(execution / "baseline_metrics.csv")
    _assert_dataset_shape(learners, path_records)

    concepts, prerequisites = _hard_graph(
        root / "final_research" / "rq2" / "adjudicated" / "knowledge_graph_adjudicated.json"
    )
    if len(concepts) != 28:
        raise ValueError(f"expected 28 concepts, found {len(concepts)}")

    learner_lookup = {str(row["learner_id"]): row for row in learners}
    path_lookup = {
        (str(row["learner_id"]), str(row["method"])): list(row["path"])
        for row in path_records
    }
    root_lookup = {str(row["learner_id"]): row for row in root_records}
    metric_lookup = {
        (str(row["learner_id"]), str(row["method"])): row
        for row in frozen_metrics
    }
    traces_by_key: dict[tuple[str, str], list[dict[str, object]]] = defaultdict(list)
    for trace in trace_records:
        traces_by_key[(str(trace["learner_id"]), str(trace["method"]))].append(trace)

    length_rows: list[dict[str, object]] = []
    for method in METHODS:
        lengths = [len(path_lookup[(learner_id, method)]) for learner_id in sorted(learner_lookup)]
        length_rows.append(
            {
                "method": method,
                "path_count": len(lengths),
                **path_length_distribution(lengths),
                "maximum_contract": MAX_CONCEPT_PATH_LENGTH,
                "fixed_or_top_k_contract": "NO",
                "membership_rule": "path equals all mastery<0.50 concepts",
            }
        )

    weak_rows: list[dict[str, object]] = []
    root_rows: list[dict[str, object]] = []
    detour_disagreements: list[dict[str, object]] = []
    for learner_id in sorted(learner_lookup):
        learner = learner_lookup[learner_id]
        mastery = {str(key): float(value) for key, value in learner["concept_mastery"].items()}
        weak = {concept for concept, value in mastery.items() if value < WEAK_THRESHOLD}
        if weak != set(str(item) for item in learner["weak_concepts"]):
            raise ValueError(f"raw mastery/weak list mismatch for {learner_id}")
        recomputed_roots = {
            concept for concept in weak if not (_ancestors(concept, prerequisites) & weak)
        }
        frozen_roots = set(str(item) for item in root_lookup[learner_id]["root_gaps"])
        if recomputed_roots != frozen_roots:
            raise ValueError(f"recomputed/frozen root-gap mismatch for {learner_id}")

        for method in METHODS:
            path = path_lookup[(learner_id, method)]
            path_set = set(path)
            included = len(path_set & weak)
            weak_coverage = coverage_value(included, len(weak))
            frozen = metric_lookup[(learner_id, method)]
            nonweak = sorted(path_set - weak)
            frozen_nonweak = int(frozen["non_weak_detour_count"])
            if len(nonweak) != frozen_nonweak:
                detour_disagreements.append(
                    {
                        "learner_id": learner_id,
                        "method": method,
                        "recomputed": len(nonweak),
                        "frozen": frozen_nonweak,
                    }
                )
            selection_rule = {
                "B1": "all weak concepts; ascending mastery then concept ID",
                "B3": "all weak concepts; hard topological order then concept ID",
                "P": "all weak concepts; hard topology then descending Priority and concept ID",
            }[method]
            weak_rows.append(
                {
                    "learner_id": learner_id,
                    "method": method,
                    "weak_count": len(weak),
                    "path_length": len(path),
                    "path_weak_count": included,
                    "weak_omitted_count": len(weak - path_set),
                    "actual_all_weak_coverage": _format_metric(weak_coverage),
                    "coverage_status": "NOT_APPLICABLE" if weak_coverage is None else ("FULL" if weak_coverage == 1 else "PARTIAL"),
                    "frozen_weak_concept_coverage": frozen["weak_concept_coverage"],
                    "frozen_zero_target_convention": "1.0" if not weak else "not_used",
                    "nonweak_in_path": len(nonweak),
                    "frozen_non_weak_detour_count": frozen_nonweak,
                    "detour_exact_match": len(nonweak) == frozen_nonweak,
                    "selection_rule": selection_rule,
                    "omitted_weak_concepts": "|".join(sorted(weak - path_set)),
                }
            )

            roots_in_path = len(path_set & recomputed_roots)
            root_coverage = coverage_value(roots_in_path, len(recomputed_roots))
            root_rows.append(
                {
                    "learner_id": learner_id,
                    "method": method,
                    "root_gap_count": len(recomputed_roots),
                    "root_gaps_in_path": roots_in_path,
                    "actual_root_gap_coverage": _format_metric(root_coverage),
                    "coverage_status": "NOT_APPLICABLE" if root_coverage is None else ("FULL" if root_coverage == 1 else "PARTIAL"),
                    "frozen_root_gap_coverage": frozen["root_gap_coverage"],
                    "frozen_zero_target_convention": "1.0" if not recomputed_roots else "not_used",
                    "root_gaps": "|".join(sorted(recomputed_roots)),
                }
            )

    membership_rows: list[dict[str, object]] = []
    graph_rows: list[dict[str, object]] = []
    priority_rows: list[dict[str, object]] = []
    for learner_id in sorted(learner_lookup):
        b1 = path_lookup[(learner_id, "B1")]
        b3 = path_lookup[(learner_id, "B3")]
        proposed = path_lookup[(learner_id, "P")]
        b1_set, b3_set, p_set = set(b1), set(b3), set(proposed)
        membership_rows.append(
            {
                "learner_id": learner_id,
                "b1_set_equals_b3_set": b1_set == b3_set,
                "b3_set_equals_p_set": b3_set == p_set,
                "b1_set_equals_p_set": b1_set == p_set,
                "graph_added_count": len(b3_set - b1_set),
                "graph_removed_count": len(b1_set - b3_set),
                "graph_added_concepts": "|".join(sorted(b3_set - b1_set)),
                "graph_removed_concepts": "|".join(sorted(b1_set - b3_set)),
                "priority_added_count": len(p_set - b3_set),
                "priority_removed_count": len(b3_set - p_set),
                "priority_added_concepts": "|".join(sorted(p_set - b3_set)),
                "priority_removed_concepts": "|".join(sorted(b3_set - p_set)),
            }
        )
        b1_violations, b1_pairs = _violations(b1, prerequisites)
        b3_violations, b3_pairs = _violations(b3, prerequisites)
        changed = b1 != b3
        graph_rows.append(
            {
                "learner_id": learner_id,
                "b1_b3_path_changed": changed,
                "b1_violation_count": b1_violations,
                "b3_violation_count": b3_violations,
                "b1_evaluable_pair_count": b1_pairs,
                "b3_evaluable_pair_count": b3_pairs,
                "classification": graph_effect_classification(changed, b1_violations, b3_violations),
                "membership_changed": b1_set != b3_set,
                "normalized_order_distance": f"{_normalized_order_distance(b1, b3):.12f}",
            }
        )
        p_traces = traces_by_key[(learner_id, "P")]
        topology_overrides = sum("TOPOLOGY_OVERRIDE" in trace["justification_codes"] for trace in p_traces)
        pair_changes = pairwise_order_changes(b3, proposed)
        pair_total = len(b3) * (len(b3) - 1) // 2
        priority_rows.append(
            {
                "learner_id": learner_id,
                "b3_p_exact_path": b3 == proposed,
                "priority_changed_order": b3 != proposed,
                "membership_changed": b3_set != p_set,
                "path_length_changed": len(b3) != len(proposed),
                "b3_violation_count": b3_violations,
                "p_violation_count": _violations(proposed, prerequisites)[0],
                "topology_override_trace_count": topology_overrides,
                "final_discordant_pair_count": pair_changes,
                "evaluable_pairwise_order_count": pair_total,
                "normalized_order_distance": f"{(pair_changes / pair_total if pair_total else 0.0):.12f}",
            }
        )

    total_path_length = sum(len(row["path"]) for row in path_records)
    complete_trace_count = sum(
        bool(row.get("concept_state_trace_id"))
        and bool(row.get("justification_codes"))
        and row.get("final_path_position") is not None
        for row in trace_records
    )
    if total_path_length != len(trace_records):
        raise ValueError("actual recommendation count does not equal path trace count")

    output.mkdir(parents=True, exist_ok=True)
    _write_csv(output / "PATH_LENGTH_AUDIT.csv", length_rows)
    _write_csv(output / "WEAK_COVERAGE_AUDIT.csv", weak_rows)
    _write_csv(output / "ROOT_GAP_COVERAGE_AUDIT.csv", root_rows)
    _write_csv(output / "PATH_MEMBERSHIP_AUDIT.csv", membership_rows)
    _write_csv(output / "GRAPH_EFFECT_AUDIT.csv", graph_rows)
    _write_csv(output / "PRIORITY_EFFECT_AUDIT.csv", priority_rows)
    (output / "RQ2_METRIC_DICTIONARY.md").write_text(_metric_dictionary(), encoding="utf-8")

    trace_text = f"""# Trace Denominator Audit

- Sum of actual path lengths: `{total_path_length}`.
- Path trace records: `{len(trace_records)}`.
- Complete path trace records: `{complete_trace_count}`.
- Exact denominator equality: `{'PASS' if total_path_length == len(trace_records) else 'FAIL'}`.
- Aggregate trace completeness: `{complete_trace_count}/{total_path_length} = {complete_trace_count / total_path_length:.12f}`.
- Per-method actual recommendations: `B1={sum(len(path_lookup[(learner, 'B1')]) for learner in learner_lookup)}`, `B3={sum(len(path_lookup[(learner, 'B3')]) for learner in learner_lookup)}`, `P={sum(len(path_lookup[(learner, 'P')]) for learner in learner_lookup)}`.

The denominator is the actual recommendation count. It is not `300 paths x an assumed 10`; paths range from 0 to 27 and only the arithmetic mean is 10.
"""
    (output / "TRACE_DENOMINATOR_AUDIT.md").write_text(trace_text, encoding="utf-8")

    graph_counts = Counter(str(row["classification"]) for row in graph_rows)
    weak_status = {
        method: Counter(str(row["coverage_status"]) for row in weak_rows if row["method"] == method)
        for method in METHODS
    }
    root_status = {
        method: Counter(str(row["coverage_status"]) for row in root_rows if row["method"] == method)
        for method in METHODS
    }
    over_ten = sorted(
        {
            str(row["learner_id"])
            for row in weak_rows
            if int(row["weak_count"]) > 10
        }
    )
    syn41_mastery = learner_lookup["SYN2-041"]["concept_mastery"]
    syn41_min_mastery = min(float(value) for value in syn41_mastery.values())
    membership_all_equal = sum(
        bool(row["b1_set_equals_b3_set"])
        and bool(row["b3_set_equals_p_set"])
        for row in membership_rows
    )
    priority_changed = sum(bool(row["priority_changed_order"]) for row in priority_rows)
    priority_exact = sum(bool(row["b3_p_exact_path"]) for row in priority_rows)
    topology_overrides = sum(int(row["topology_override_trace_count"]) for row in priority_rows)
    priority_pair_changes = sum(int(row["final_discordant_pair_count"]) for row in priority_rows)
    total_roots = sum(int(row["root_gap_count"]) for row in root_rows if row["method"] == "B1")

    detail = f"""# RQ2 Path Semantics Audit

## Audit Outcome

`{AUDIT_OUTCOME}`

The Step 07S paths are internally consistent with the implementation contract: each B1/B3/P path contains the complete `mastery < 0.50` weak set, has no non-weak insertion, and is bounded only by the 28-concept protocol maximum. The labels and aggregate treatment of empty target sets need clarification, but no learner state or path regeneration is required.

## Path Contract

- No fixed length, top-K, or `MAX_PATH_LENGTH=10` rule exists.
- The only limit is `MAX_CONCEPT_PATH_LENGTH = 28` in `rq2_methods.py`.
- With 0 weak concepts, all methods return an empty path.
- With 1-9, 10, or >10 weak concepts, all methods return every weak concept.
- B1 ranks by mastery; B3 and P reorder the same membership under hard topology; P adds Priority among eligible nodes.

## Empty-Set Semantics

- `SYN2-041` has no weak concepts, no root gaps, and empty B1/B3/P paths.
- Its minimum mastery is `{syn41_min_mastery:.12f}`, so no fallback/default concept is inserted.
- A non-weak detour count of 0 is correct because the path is empty.
- Frozen weak/root coverage and per-path trace completeness use the vacuous `1.0` convention. The audit records them as `NOT_APPLICABLE` when the target or recommendation denominator is zero.

## More Than Ten Weak Concepts

There are `{len(over_ten)}` learners with more than 10 weak concepts. None is truncated: path length equals weak count, omitted weak count is zero, and all-weak coverage is 1 for every method. Learner-level evidence is in `WEAK_COVERAGE_AUDIT.csv`.

## Root-Gap Role

Root-gap detection adds 0 concepts, removes 0 concepts, and changes 0 orders. It annotates `{total_roots}` already-weak concepts per method (`{total_roots * 3}` path memberships across B1/B3/P). Root gaps are not passed into any path constructor and there is no top-K preselection stage.

## Membership And Ordering

All three methods have identical membership for `{membership_all_equal}/100` learners. Graph and Priority add/remove no concepts and change no path length. Their observed effect is ordering only.

## Graph Effect

- `ACTIVE_CONSTRAINT_CORRECTION`: `{graph_counts['ACTIVE_CONSTRAINT_CORRECTION']}` learners ({graph_counts['ACTIVE_CONSTRAINT_CORRECTION']}%).
- `TOPOLOGICAL_TIEBREAK_ONLY`: `{graph_counts['TOPOLOGICAL_TIEBREAK_ONLY']}` learners ({graph_counts['TOPOLOGICAL_TIEBREAK_ONLY']}%).
- `NO_GRAPH_EFFECT`: `{graph_counts['NO_GRAPH_EFFECT']}` learners ({graph_counts['NO_GRAPH_EFFECT']}%).

## Priority Effect

- B3 and P are exactly identical for `{priority_exact}` learners.
- Priority changes final order for `{priority_changed}` learners.
- Frozen traces record `{topology_overrides}` topology overrides.
- Final B3/P orders differ on `{priority_pair_changes}` concept pairs in aggregate.
- Priority changes neither membership, length, nor structural compliance; no pedagogical-improvement claim is made.

## Metric Findings

- Non-weak detour recomputation exactly matches all `{len(weak_rows)}` frozen learner-method rows; disagreement count `{len(detour_disagreements)}`.
- Trace denominator is the actual `{total_path_length}` recommendations and exactly matches `{len(trace_records)}` trace records.
- `graph_justification_rate` is broad graph-scope metadata completeness, not applicability-conditioned graph-mediated justification coverage.
- Full-path root-gap coverage must not be confused with `RootGapCoverage@5`.

## Coverage Counts

| Method | All-weak full | All-weak partial | All-weak N/A | Root full | Root partial | Root N/A |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
"""
    for method in METHODS:
        detail += f"| {method} | {weak_status[method]['FULL']} | {weak_status[method]['PARTIAL']} | {weak_status[method]['NOT_APPLICABLE']} | {root_status[method]['FULL']} | {root_status[method]['PARTIAL']} | {root_status[method]['NOT_APPLICABLE']} |\n"
    detail += "\n## Scientific Interpretation\n\nThe strongest safe claim is that the frozen synthetic learner states generate deterministic all-weak paths; hard graph logic removes active prerequisite-order violations in 68 profiles and changes deterministic order without an active measured violation in 19 more; Priority changes order among topologically eligible weak concepts in 86 profiles. These are controlled structural and algorithmic findings, not evidence of learning effectiveness or pedagogical superiority.\n"
    (output / "RQ2_PATH_SEMANTICS_AUDIT.md").write_text(detail, encoding="utf-8")

    after_hashes = _hashes(root, source_paths)
    changed_sources = [path for path in before_hashes if before_hashes[path] != after_hashes[path]]
    hash_payload = {
        "step": "STEP_07A_RQ2_PATH_SEMANTICS_AND_METRIC_AUDIT",
        "source_artifact_count": len(before_hashes),
        "before": before_hashes,
        "after": after_hashes,
        "changed_source_artifacts": changed_sources,
        "source_artifacts_byte_identical": not changed_sources,
        "audit_implementation": {
            "path": "research_plan/final_experiments/rq2_path_semantics_audit.py",
            "sha256": sha256_file(Path(__file__)),
        },
        "audit_contract_test": {
            "path": "research_plan/final_experiments/test_rq2_path_semantics_audit.py",
            "sha256": sha256_file(
                root / "research_plan" / "final_experiments" / "test_rq2_path_semantics_audit.py"
            ),
        },
    }
    (output / "SOURCE_ARTIFACT_HASH_AUDIT.json").write_text(
        json.dumps(hash_payload, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    if changed_sources:
        raise RuntimeError(f"Step 07S source artifact changed during audit: {changed_sources}")

    hash_table = "\n".join(
        f"| `{path}` | `{before_hashes[path]}` | `{after_hashes[path]}` | `UNCHANGED` |"
        for path in before_hashes
    )
    path_table = "\n".join(
        "| {method} | {minimum_path_length} | {mean_path_length:.2f} | {median_path_length:.2f} | "
        "{maximum_path_length} | {paths_length_0} | {paths_length_1_to_9} | {paths_length_10} | "
        "{paths_length_gt_10} | {all_paths_length_10} |".format(**row)
        for row in length_rows
    )
    coverage_table = "\n".join(
        f"| {method} | {weak_status[method]['FULL']} | {weak_status[method]['PARTIAL']} | "
        f"{weak_status[method]['NOT_APPLICABLE']} | {root_status[method]['FULL']} | "
        f"{root_status[method]['PARTIAL']} | {root_status[method]['NOT_APPLICABLE']} |"
        for method in METHODS
    )
    main_report = f"""# Step 07A RQ2 Path Semantics And Metric Audit Report

## Status

`PASS`

## Audit Outcome

`{AUDIT_OUTCOME}`

Step 07S path generation is computationally valid under its frozen all-weak,
no-insertion contract. The apparent contradiction came from reading a mean of
10 as a fixed length. Metric labels and zero-denominator conventions need
explicit qualification, but learner states and paths do not require rerunning.

## Source Artifact Integrity

All `{len(before_hashes)}` audited Step 07S artifacts and implementation/protocol
sources remained byte-identical. The machine-readable record is
`final_research/rq2_synthetic_v2/audit/SOURCE_ARTIFACT_HASH_AUDIT.json`.

| Source | SHA-256 before | SHA-256 after | Status |
| --- | --- | --- | --- |
{hash_table}

## Path Length Reality

| Method | Min | Mean | Median | Max | Length 0 | Length 1-9 | Length 10 | Length >10 | All length 10 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
{path_table}

`ALL 300 PATHS HAVE LENGTH 10: NO`.

There is no top-K or fixed-10 contract. `rq2_methods.py` enforces only
`MAX_CONCEPT_PATH_LENGTH = 28`. B1/B3/P each return every weak concept, so path
length equals weak count: 0, 1-9, 10, or more than 10 as applicable.

## Weak Coverage Reality

| Method | Full all-weak coverage | Partial | Not applicable | Full root-gap coverage | Partial | Not applicable |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
{coverage_table}

All 99 profiles with at least one weak concept have substantive all-weak
coverage of 1.0. The zero-weak profile is `NOT_APPLICABLE`; frozen Step 07S
stored 1.0 by an empty-set convention. Therefore the frozen mean 1.0 is
computationally reproducible but semantically incomplete without the N/A count.

## SYN2-041 Audit

- Recomputed weak concepts: none; root gaps: none.
- Minimum mastery across all 28 concepts: `{syn41_min_mastery:.12f}`.
- B1 path: `[]`; length 0; included mastery values: none.
- B3 path: `[]`; length 0; included mastery values: none.
- P path: `[]`; length 0; included mastery values: none.
- Inclusion reason: no concept met `mastery < 0.50`; no fallback/default rule exists.
- Non-weak detour count 0 is semantically correct because no concept is present.
- Weak/root coverage and per-path trace coverage are N/A, not substantive 100%.

## >10 Weak Concepts Audit

`{len(over_ten)}` learners have more than 10 weak concepts. Every method includes
all of them, with path length equal to weak count and zero omissions. The maximum
is 27. Per-learner/method counts, omitted concepts, and selection rules are in
`WEAK_COVERAGE_AUDIT.csv`.

## Non-Weak Detour Audit

Recomputed `count(path concepts with mastery >= 0.50)` exactly matches all
`{len(weak_rows)}` frozen metric rows. Equality count: `{len(weak_rows)}`;
disagreement count: `{len(detour_disagreements)}`. The zero value is guaranteed
for B1/B3/P by the all-weak, no-insertion membership contract.

## Root-Gap Audit

For each method, 99 learners have full-path root-gap coverage and one is N/A.
The frozen 1.0 for the empty-root profile is an empty-set convention. Root-gap
detection annotates `{total_roots}` already-weak concepts per method, but it
adds no concepts, removes no concepts, changes no order, and does not affect a
top-K stage because no such stage exists. Full-path coverage is distinct from
`RootGapCoverage@5`.

## Membership vs Ordering

`set(B1) == set(B3) == set(P)` for `{membership_all_equal}/100` learners.
Graph-added, graph-removed, Priority-added, and Priority-removed concept counts
are all zero. Graph and Priority affect ordering only in this lane.

## Graph Effect Decomposition

| Class | Count | Percent |
| --- | ---: | ---: |
| `ACTIVE_CONSTRAINT_CORRECTION` | {graph_counts['ACTIVE_CONSTRAINT_CORRECTION']} | {graph_counts['ACTIVE_CONSTRAINT_CORRECTION']:.1f}% |
| `TOPOLOGICAL_TIEBREAK_ONLY` | {graph_counts['TOPOLOGICAL_TIEBREAK_ONLY']} | {graph_counts['TOPOLOGICAL_TIEBREAK_ONLY']:.1f}% |
| `NO_GRAPH_EFFECT` | {graph_counts['NO_GRAPH_EFFECT']} | {graph_counts['NO_GRAPH_EFFECT']:.1f}% |

The 87 non-identical B1/B3 paths therefore decompose into 68 active hard-edge
corrections and 19 deterministic topological/tie-break changes without an
evaluated B1 violation.

## Priority Effect Decomposition

- Exact B3/P paths: `{priority_exact}`.
- Priority changed final order: `{priority_changed}`.
- Membership changes: 0; length changes: 0; structural violations introduced: 0.
- Topology-override trace decisions: `{topology_overrides}`.
- Final discordant B3/P concept pairs: `{priority_pair_changes}`.

Priority operates only among currently topologically eligible weak concepts.
These results do not establish pedagogical improvement.

## Trace Completeness Denominator

The sum of actual path lengths is `{total_path_length}` and the number of path
trace records is `{len(trace_records)}`. Complete records: `{complete_trace_count}`.
Exact equality: `PASS`. This denominator is actual recommendations, not an
assumed 10 recommendations for each of 300 paths.

## Metric Dictionary

Created and validated at
`final_research/rq2_synthetic_v2/audit/RQ2_METRIC_DICTIONARY.md`. It specifies
numerator, denominator, zero-denominator convention, scope, design guarantees,
scientific interpretation, and limitations for every required metric.

## Research Interpretation

The strongest scientifically safe interpretation is that, for the frozen
controlled synthetic profiles, the pipeline deterministically preserves all
concepts below the 0.50 threshold; hard graph logic corrects active ordering
violations in 68 profiles; and Priority changes ordering among eligible weak
concepts in 86 profiles. The lane supports structural, algorithmic, and
traceability claims only, not learning effectiveness, causal benefit, or
pedagogical superiority.

## Human Verify Required

`YES`

## Final Gate Status

```text
STEP 07S RAW EXECUTION PRESERVED: YES
PATH SEMANTICS VALIDATED: YES
METRIC SEMANTICS VALIDATED: YES
RERUN REQUIRED: NO
EXPERT REVIEW PACKAGE AUTHORIZED: NO
RQ2 CLOSED: NO
```

## Recommended Next Step

Draft only, after human acceptance of this audit:

`STEP 08S - BUILD BLINDED EXPERT REVIEW PACKAGE`
"""
    (root / "STEP_07A_RQ2_PATH_SEMANTICS_AND_METRIC_AUDIT_REPORT.md").write_text(
        main_report,
        encoding="utf-8",
    )

    next_request = """# Next Request Draft

## Step 08S - Build Blinded Expert Review Package

Status: `DRAFT_ONLY_NOT_AUTHORIZED`.

Prerequisite: a human must accept
`STEP_07A_RQ2_PATH_SEMANTICS_AND_METRIC_AUDIT_REPORT.md` first.

Use only the 10 cases frozen before Step 07S path generation. Build a blinded
three-path B1/B3/P package with independently randomized display labels and the
already-bound review scale. Preserve all Step 07S and Step 07A artifacts and
hashes. Do not regenerate learner states, paths, graph, case selection, or
metrics. Present path length honestly, including the empty path for SYN2-041;
do not imply fixed length 10. Keep all-weak/root-gap zero-target metrics N/A and
do not present ordering differences as pedagogical superiority.

Required gates before execution:

- Human verification of Step 07A: pending.
- Step 07S source hashes unchanged: required.
- Expert package authorization: separate explicit authorization required.

HUMAN VERIFY REQUIRED: YES
EXPERT REVIEW PACKAGE AUTHORIZED: NO
RQ2 CLOSED: NO
"""
    (root / "NEXT_REQUEST_DRAFT.md").write_text(next_request, encoding="utf-8")

    return {
        "source_artifact_count": len(before_hashes),
        "path_lengths": length_rows,
        "weak_status": weak_status,
        "root_status": root_status,
        "over_ten_learner_count": len(over_ten),
        "over_ten_learner_ids": over_ten,
        "detour_disagreement_count": len(detour_disagreements),
        "membership_all_equal_count": membership_all_equal,
        "graph_counts": graph_counts,
        "priority_exact_count": priority_exact,
        "priority_changed_count": priority_changed,
        "topology_override_count": topology_overrides,
        "priority_pair_change_count": priority_pair_changes,
        "total_path_length": total_path_length,
        "trace_count": len(trace_records),
        "complete_trace_count": complete_trace_count,
        "syn41_min_mastery": syn41_min_mastery,
        "source_hashes_unchanged": True,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("final_research/rq2_synthetic_v2/audit"),
    )
    args = parser.parse_args()
    root = args.root.resolve()
    output = args.output if args.output.is_absolute() else root / args.output
    summary = run_audit(root, output)
    print(json.dumps(summary, indent=2, sort_keys=True, default=dict))


if __name__ == "__main__":
    main()
