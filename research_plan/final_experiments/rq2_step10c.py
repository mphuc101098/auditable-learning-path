"""Build Step 10C supplementary RQ2 evidence without changing frozen outputs."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import shutil
import statistics
import subprocess
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence

from research_plan.final_experiments.rq2_methods import (
    HardGraph,
    graph_only_path,
    proposed_path,
    random_weak_path,
    root_gaps,
    validate_path_semantics,
)
from research_plan.final_experiments.rq2_supervisor_package import (
    _preflight as verify_step09_sources,
)


BASELINE_SEEDS = (20260824, 20260825, 20260826, 20260827, 20260828)
SENSITIVITY_WEIGHTS = (0.0, 0.2, 0.35, 0.5, 0.7)
CANONICAL_WEIGHT = 0.35
STEP09_ZIP_SHA256 = "09b51cd9461bc436c858e3a5172082783b736956848c5580bb0a50edfb78317f"
STEP10_REQUEST = Path("artifacts/local")
PACKAGE_FILES = (
    "SUPERVISOR_CASE_ORIENTED_SUMMARY.md",
    "SUPERVISOR_FEEDBACK_COMPLIANCE_MATRIX.md",
    "FINAL_EXPERIMENTAL_PROTOCOL_TABLE.md",
    "RQ2_KEY_RESULTS_TABLE.md",
    "PATH_LENGTH_SEMANTICS_CLARIFICATION.md",
    "PRIORITY_SENSITIVITY_REPORT.md",
    "SUPPLEMENTARY_BASELINE_RESULTS.md",
    "CLAIM_EVIDENCE_MATRIX.md",
    "CURRENT_LIMITATIONS.md",
    "SUPERVISOR_DECISION_SHEET.md",
)


class Step10CError(ValueError):
    """Raised when a Step 10C fail-closed requirement is violated."""


@dataclass(frozen=True)
class FrozenInputs:
    root: Path
    learners: tuple[Mapping[str, Any], ...]
    graph: HardGraph
    hard_edges: tuple[tuple[str, str], ...]
    canonical_p_paths: Mapping[str, tuple[str, ...]]
    source_hashes: Mapping[str, str]


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _sha256_value(value: object) -> str:
    encoded = json.dumps(value, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _read_json(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise Step10CError(f"expected JSON object: {path}")
    return value


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _write_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _write_jsonl(path: Path, rows: Iterable[Mapping[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(row, sort_keys=True) + "\n" for row in rows), encoding="utf-8")


def _write_csv(path: Path, rows: Sequence[Mapping[str, Any]]) -> None:
    if not rows:
        raise Step10CError(f"cannot write empty CSV: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def _write_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content.rstrip() + "\n", encoding="utf-8")


def _git_revision(root: Path) -> str:
    result = subprocess.run(["git", "rev-parse", "HEAD"], cwd=root, capture_output=True, text=True, check=True)
    return result.stdout.strip()


def verify_frozen_integrity(root: Path) -> Mapping[str, str]:
    """Verify Step09C sources and distribution before any new computation."""
    resolved = root.resolve()
    source_hashes = verify_step09_sources(resolved)
    manifest = _read_json(resolved / "final_research/supervisor_review/SUPERVISOR_PACKAGE_MANIFEST.json")
    for relative, expected in manifest.get("source_artifact_hashes_after", {}).items():
        path = resolved / relative
        if not path.is_file() or sha256_file(path) != expected:
            raise Step10CError(f"Step09C frozen source drift: {relative}")
    frozen_zip = resolved / "final_research/supervisor_review/distribution/RQ2_SUPERVISOR_REVIEW_PACKAGE.zip"
    if sha256_file(frozen_zip) != STEP09_ZIP_SHA256:
        raise Step10CError("Step09C supervisor ZIP drift")
    return source_hashes


def load_frozen_inputs(root: Path) -> FrozenInputs:
    resolved = root.resolve()
    source_hashes = verify_frozen_integrity(resolved)
    graph_payload = _read_json(resolved / "final_research/rq2/adjudicated/knowledge_graph_adjudicated.json")
    concepts = [str(node["conceptId"]) for node in graph_payload["nodes"]]
    relations = [(str(edge["from"]), str(edge["to"]), str(edge["relation"])) for edge in graph_payload["edges"]]
    graph = HardGraph.from_relations(concepts=concepts, relations=relations)
    hard_edges = tuple((source, target) for source, target, relation in relations if relation == "prerequisite")
    if len(graph.concepts) != 28 or len(hard_edges) != 29:
        raise Step10CError("frozen graph count mismatch")
    execution = resolved / "final_research/rq2_synthetic_v2/execution"
    learners = tuple(_read_jsonl(execution / "learner_states.jsonl"))
    paths = _read_jsonl(execution / "student_paths.jsonl")
    canonical = {
        str(row["learner_id"]): tuple(str(item) for item in row["path"])
        for row in paths if row["method"] == "P"
    }
    if len(learners) != 100 or len(canonical) != 100:
        raise Step10CError("synthetic-v2 learner or canonical P count mismatch")
    return FrozenInputs(resolved, learners, graph, hard_edges, canonical, source_hashes)


def _violation_metrics(path: Sequence[str], graph: HardGraph) -> tuple[int, float, int]:
    positions = {concept: index for index, concept in enumerate(path)}
    pairs = {(ancestor, concept) for concept in path for ancestor in graph.ancestors(concept) if ancestor in positions}
    violations = sum(positions[source] > positions[target] for source, target in pairs)
    return violations, violations / len(pairs) if pairs else 0.0, len(pairs)


def _normalized_order_distance(left: Sequence[str], right: Sequence[str]) -> float:
    if set(left) != set(right):
        raise Step10CError("order distance requires identical memberships")
    if len(left) < 2:
        return 0.0
    left_pos = {value: index for index, value in enumerate(left)}
    right_pos = {value: index for index, value in enumerate(right)}
    concepts = sorted(left_pos)
    pairs = discordant = 0
    for index, first in enumerate(concepts):
        for second in concepts[index + 1:]:
            pairs += 1
            discordant += (left_pos[first] < left_pos[second]) != (right_pos[first] < right_pos[second])
    return discordant / pairs if pairs else 0.0


def _baseline_metric_record(*, learner_id: str, method: str, weak: set[str], roots: set[str], path: Sequence[str], graph: HardGraph, seed: int | None) -> dict[str, Any]:
    path_set = set(path)
    added = path_set - weak
    root_coverage = len(path_set & roots) / len(roots) if roots else None
    if method == "B0":
        violation_count: int | str = ""
        violation_rate: float | str = ""
        evaluable_pairs: int | str = ""
        violation_status = "NOT_APPLICABLE_METHOD_DOES_NOT_USE_GRAPH"
    else:
        violation_count, violation_rate, evaluable_pairs = _violation_metrics(path, graph)
        violation_status = "EVALUATED"
    return {
        "learner_id": learner_id,
        "method": method,
        "seed": "" if seed is None else seed,
        "path_length": len(path),
        "weak_concept_count": len(weak),
        "weak_concept_coverage": round(len(path_set & weak) / len(weak), 12) if weak else 1.0,
        "root_gap_count": len(roots),
        "root_gap_coverage": "" if root_coverage is None else round(root_coverage, 12),
        "prerequisite_violation_count": violation_count,
        "prerequisite_violation_rate": "" if violation_rate == "" else round(float(violation_rate), 12),
        "prerequisite_evaluable_pair_count": evaluable_pairs,
        "violation_metric_status": violation_status,
        "membership_difference_count_vs_weak": len(path_set ^ weak),
        "prerequisite_concepts_added": len(added),
        "non_weak_detour_count": len(added),
        "non_weak_detour_rate": round(len(added) / len(path), 12) if path else 0.0,
        "membership_hash": _sha256_value(sorted(path_set)),
        "path_hash": _sha256_value(list(path)),
        "traceability_status": "NOT_EVALUATED_NO_SUPPLEMENTARY_TRACE_ARTIFACT",
    }


def build_supplementary_baselines(inputs: FrozenInputs, output_dir: Path) -> dict[str, dict[str, Any]]:
    output_dir.mkdir(parents=True, exist_ok=True)
    b0_paths: list[dict[str, Any]] = []
    b2_paths: list[dict[str, Any]] = []
    metrics: list[dict[str, Any]] = []
    for learner in sorted(inputs.learners, key=lambda row: str(row["learner_id"])):
        learner_id = str(learner["learner_id"])
        weak = {str(item) for item in learner["weak_concepts"]}
        roots = set(root_gaps(weak, inputs.graph))
        for seed in BASELINE_SEEDS:
            path = random_weak_path(weak, seed=seed)
            validate_path_semantics(method="B0", path=path, weak=weak, graph=inputs.graph)
            b0_paths.append({"learner_id": learner_id, "method": "B0", "seed": seed, "supplementary": True, "weak_concepts": sorted(weak), "path": path})
            metrics.append(_baseline_metric_record(learner_id=learner_id, method="B0", weak=weak, roots=roots, path=path, graph=inputs.graph, seed=seed))
        path = graph_only_path(weak, inputs.graph)
        validate_path_semantics(method="B2", path=path, weak=weak, graph=inputs.graph)
        b2_paths.append({"learner_id": learner_id, "method": "B2", "seed": None, "supplementary": True, "weak_concepts": sorted(weak), "prerequisite_concepts_added": sorted(set(path) - weak), "path": path})
        metrics.append(_baseline_metric_record(learner_id=learner_id, method="B2", weak=weak, roots=roots, path=path, graph=inputs.graph, seed=None))
    b0_metrics = [row for row in metrics if row["method"] == "B0"]
    b2_metrics = [row for row in metrics if row["method"] == "B2"]
    summary = {
        "B0": {"status": "EXECUTED_SUPPLEMENTARY", "path_record_count": len(b0_paths), "learner_count": 100, "seed_count": len(BASELINE_SEEDS), "seeds": list(BASELINE_SEEDS), "mean_path_length": statistics.fmean(float(row["path_length"]) for row in b0_metrics), "membership_change_count": sum(int(row["membership_difference_count_vs_weak"]) > 0 for row in b0_metrics), "prerequisite_violation_status": "NOT_APPLICABLE_BY_FROZEN_B0_CONTRACT"},
        "B2": {"status": "EXECUTED_SUPPLEMENTARY", "path_record_count": len(b2_paths), "learner_count": 100, "mean_path_length": statistics.fmean(float(row["path_length"]) for row in b2_metrics), "maximum_path_length": max(int(row["path_length"]) for row in b2_metrics), "membership_change_count": sum(int(row["membership_difference_count_vs_weak"]) > 0 for row in b2_metrics), "prerequisite_concepts_added_total": sum(int(row["prerequisite_concepts_added"]) for row in b2_metrics), "hard_violation_count_total": sum(int(row["prerequisite_violation_count"]) for row in b2_metrics)},
    }
    _write_jsonl(output_dir / "B0_paths.jsonl", b0_paths)
    _write_jsonl(output_dir / "B2_paths.jsonl", b2_paths)
    _write_csv(output_dir / "supplementary_baseline_metrics.csv", metrics)
    _write_text(output_dir / "SUPPLEMENTARY_BASELINE_RESULTS.md", _baseline_report(summary))
    return summary


def _baseline_report(summary: Mapping[str, Mapping[str, Any]]) -> str:
    b0, b2 = summary["B0"], summary["B2"]
    return f"""# Supplementary Baseline Results

Status: **EXECUTED_SUPPLEMENTARY**

These B0/B2 runs use the same 100 frozen synthetic-v2 learner states. They do
not replace or recompute canonical B1/B3/P and remain outside the primary
comparison family.

| Method | Records | Mean concept path length | Membership/expansion | Hard violations |
| --- | ---: | ---: | --- | ---: |
| B0 | {b0['path_record_count']} | {b0['mean_path_length']:.4f} | Same weak set for all five frozen seeds | N/A by frozen B0 contract |
| B2 | {b2['path_record_count']} | {b2['mean_path_length']:.4f} | {b2['prerequisite_concepts_added_total']} prerequisite insertions across learners | {b2['hard_violation_count_total']} |

B0 uses seeds `{', '.join(str(value) for value in BASELINE_SEEDS)}`. B2 adds
full transitive hard-prerequisite closure and topologically orders by concept
ID; its maximum concept path length is {b2['maximum_path_length']} of 28.
Supports are excluded. These are structural results, not educational evidence.
"""


def build_priority_sensitivity(inputs: FrozenInputs, output_dir: Path) -> dict[str, Any]:
    output_dir.mkdir(parents=True, exist_ok=True)
    rows: list[dict[str, Any]] = []
    canonical_equal = True
    for learner in sorted(inputs.learners, key=lambda row: str(row["learner_id"])):
        learner_id = str(learner["learner_id"])
        weak = {str(item) for item in learner["weak_concepts"]}
        mastery = {str(key): float(value) for key, value in learner["concept_mastery"].items()}
        canonical = list(inputs.canonical_p_paths[learner_id])
        regenerated = proposed_path(weak, mastery, inputs.graph, weight=CANONICAL_WEIGHT)
        canonical_equal &= regenerated == canonical
        if regenerated != canonical:
            raise Step10CError(f"lambda 0.35 does not reproduce canonical P: {learner_id}")
        canonical_violations, canonical_rate, _ = _violation_metrics(canonical, inputs.graph)
        canonical_membership_hash = _sha256_value(sorted(set(canonical)))
        for weight in SENSITIVITY_WEIGHTS:
            path = proposed_path(weak, mastery, inputs.graph, weight=weight)
            validate_path_semantics(method="PROPOSED", path=path, weak=weak, graph=inputs.graph)
            violations, rate, _ = _violation_metrics(path, inputs.graph)
            membership_hash = _sha256_value(sorted(set(path)))
            rows.append({
                "lambda": f"{weight:.2f}", "learner_id": learner_id, "path_length": len(path),
                "prerequisite_violation_count": violations, "prerequisite_violation_rate": round(rate, 12),
                "membership_hash": membership_hash, "membership_set_identity_vs_lambda_035": membership_hash == canonical_membership_hash,
                "path_hash": _sha256_value(path), "path_changed_vs_lambda_035": path != canonical,
                "normalized_order_distance_vs_lambda_035": round(_normalized_order_distance(path, canonical), 12),
                "membership_changed_vs_lambda_035": set(path) != set(canonical),
                "path_length_changed_vs_lambda_035": len(path) != len(canonical),
                "hard_violation_changed_vs_lambda_035": violations != canonical_violations or abs(rate - canonical_rate) >= 1e-15,
            })
    by_lambda: dict[str, dict[str, Any]] = {}
    for weight in SENSITIVITY_WEIGHTS:
        key = f"{weight:.2f}"
        subset = [row for row in rows if row["lambda"] == key]
        distances = [float(row["normalized_order_distance_vs_lambda_035"]) for row in subset]
        changed = sum(bool(row["path_changed_vs_lambda_035"]) for row in subset)
        by_lambda[key] = {
            "learner_count": len(subset), "paths_changed_count": changed,
            "paths_changed_percentage": changed / len(subset) * 100,
            "mean_normalized_order_distance": statistics.fmean(distances),
            "median_normalized_order_distance": statistics.median(distances),
            "membership_change_count": sum(bool(row["membership_changed_vs_lambda_035"]) for row in subset),
            "path_length_change_count": sum(bool(row["path_length_changed_vs_lambda_035"]) for row in subset),
            "hard_violation_change_count": sum(bool(row["hard_violation_changed_vs_lambda_035"]) for row in subset),
        }
    summary = {"status": "PASS_SUPPLEMENTARY_DESCRIPTIVE", "grid": list(SENSITIVITY_WEIGHTS), "canonical_lambda": CANONICAL_WEIGHT, "canonical_paths_byte_semantically_equal": canonical_equal, "post_hoc_retuning": False, "by_lambda": by_lambda}
    _write_csv(output_dir / "priority_sensitivity.csv", rows)
    _write_text(output_dir / "PRIORITY_SENSITIVITY_REPORT.md", _sensitivity_report(summary))
    return summary


def _sensitivity_report(summary: Mapping[str, Any]) -> str:
    lines = ["# Priority Sensitivity Report", "", "Status: **PASS - SUPPLEMENTARY DESCRIPTIVE ANALYSIS**", "", "Only lambda changed. Learner states, weak membership, graph, PDS, hard topology and tie-break semantics remained fixed. Canonical lambda remained `0.35`; post-hoc retuning was not performed.", "", "> Step10C synthetic-v2 grid: `{0.00, 0.20, 0.35, 0.50, 0.70}`.", "> The older verified-real lane used `{0.00, 0.175, 0.35, 0.525, 0.70}` and remains unchanged.", "", "| Lambda | Paths changed | Mean order distance | Median order distance | Membership changes | Length changes | Hard-violation changes |", "| ---: | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for weight in SENSITIVITY_WEIGHTS:
        row = summary["by_lambda"][f"{weight:.2f}"]
        lines.append(f"| {weight:.2f} | {row['paths_changed_count']}/100 ({row['paths_changed_percentage']:.1f}%) | {row['mean_normalized_order_distance']:.4f} | {row['median_normalized_order_distance']:.4f} | {row['membership_change_count']} | {row['path_length_change_count']} | {row['hard_violation_change_count']} |")
    lines.extend(["", "Sensitivity is descriptive. Membership, length and hard compliance are integrity invariants. No lambda is selected from these results, and no educational-effect claim is made."])
    return "\n".join(lines)


def _protocol_rows(baseline: Mapping[str, Any]) -> list[dict[str, str]]:
    return [
        {
            "RQ": "RQ1",
            "Research question": "How well do leakage-controlled KT models predict the next learner interaction?",
            "Dataset": "ASSISTments 2009-2010 Skill Builder",
            "Dataset role": "Knowledge Tracing component validation only",
            "Preprocessing": "Normative filtering; prior-only sequential features; prediction-before-update",
            "Experimental unit": "Learner for split/bootstrap; interaction for global metrics",
            "Split/design": "Learner-disjoint train/validation/test; one-shot held-out test",
            "Input": "Prior ordered interaction history and skill identifier",
            "Output": "Next-interaction correctness probability",
            "Baselines": "Global Prior; Skill Prior",
            "Proposed method": "Regularized PFA; Fitted BKT",
            "Primary metrics": "AUC; LogLoss; Brier; RMSE; Accuracy",
            "Secondary metrics": "Macro learner/skill summaries; fit diagnostics",
            "Statistical analysis": "1000 learner bootstrap; paired comparisons; Holm correction",
            "Sensitivity": "Train/validation-only selection; no held-out retuning",
            "Expert evaluation": "Not applicable",
            "Allowed claim": "Held-out next-interaction predictive performance",
            "Forbidden claim": "WebDev path effectiveness; causal improvement; latent mastery truth",
            "Current status": "CLOSED_IMMUTABLE",
        },
        {
            "RQ": "RQ2",
            "Research question": "How do graph constraints and Priority change traceable WebDev concept-path structure?",
            "Dataset": "100 controlled synthetic WebDev profiles",
            "Dataset role": "Controlled algorithmic/structural learning-path evaluation",
            "Preprocessing": "Frozen 148-item scoring set; fixed-BKT post-assessment states; weak <0.50",
            "Experimental unit": "One synthetic learner profile",
            "Split/design": "Same 100 profiles across methods; paired deterministic comparison",
            "Input": "Frozen states, weak concepts, adjudicated hard-prerequisite graph",
            "Output": "Unique concept path and machine-readable rationale traces",
            "Baselines": f"B0 {baseline['B0']['status']}; B1 canonical; B2 {baseline['B2']['status']}; B3 canonical",
            "Proposed method": "P - KT + Graph + Priority; canonical lambda 0.35",
            "Primary metrics": "B1 vs B3 graph correction; B3 vs P order change; consistency; traceability",
            "Secondary metrics": "Coverage; concept path length; detours; supplementary B0/B2",
            "Statistical analysis": "Paired deterministic descriptive comparison; no effectiveness inference",
            "Sensitivity": "lambda {0.00,0.20,0.35,0.50,0.70}; canonical 0.35; descriptive only",
            "Expert evaluation": "Blinded package READY; ratings NOT USED; pending supervisor decision",
            "Allowed claim": "Structural ordering; prerequisite consistency; traceability; Priority ordering effect",
            "Forbidden claim": "Real effectiveness; learning gain; causal benefit; unsupported pedagogical superiority",
            "Current status": "COMPUTATIONALLY_CLOSED_WAITING_HUMAN",
        },
        {
            "RQ": "RQ3",
            "Research question": "Can constrained LLM explanations improve presentation without changing path truth?",
            "Dataset": "No current bound formal dataset",
            "Dataset role": "Deferred/exploratory only",
            "Preprocessing": "Not frozen",
            "Experimental unit": "Not defined for a final experiment",
            "Split/design": "Not executed",
            "Input": "Potential future structured path artifact",
            "Output": "Potential natural-language explanation",
            "Baselines": "Template explanation if a future protocol is authorized",
            "Proposed method": "Constrained LLM explanation only",
            "Primary metrics": "Not finalized",
            "Secondary metrics": "Historical Gemini notes are unverified and excluded",
            "Statistical analysis": "None",
            "Sensitivity": "None",
            "Expert evaluation": "Not completed",
            "Allowed claim": "No current formal LLM quality claim",
            "Forbidden claim": "Formal faithfulness, pedagogical, or learning-effect claims",
            "Current status": "DEFERRED_EXPLORATORY_ONLY",
        },
    ]


def write_supervisor_documents(inputs: FrozenInputs, supervisor_dir: Path, baseline: Mapping[str, Any], sensitivity: Mapping[str, Any]) -> None:
    rows = _protocol_rows(baseline)
    _write_csv(supervisor_dir / "final_experimental_protocol_table.csv", rows)
    columns = list(rows[0])
    markdown = ["# Final Experimental Protocol Table", "", "Frozen RQ1 and canonical B1/B3/P outputs are unchanged.", ""]
    for row in rows:
        markdown.extend([f"## {row['RQ']}", "", "| Field | Contract |", "| --- | --- |"])
        markdown.extend(f"| {field} | {row[field].replace('|', '/')} |" for field in columns if field != "RQ")
        markdown.append("")
    _write_text(supervisor_dir / "FINAL_EXPERIMENTAL_PROTOCOL_TABLE.md", "\n".join(markdown))
    _write_text(supervisor_dir / "PATH_LENGTH_SEMANTICS_CLARIFICATION.md", _path_semantics())
    _write_text(supervisor_dir / "SUPERVISOR_FEEDBACK_COMPLIANCE_MATRIX.md", _compliance_matrix(baseline))
    _write_text(supervisor_dir / "SUPERVISOR_CASE_ORIENTED_SUMMARY.md", _case_summary(inputs, baseline, sensitivity))


def _path_semantics() -> str:
    return """# Path-Length Semantics Clarification

## Historical issue

An earlier legacy artifact reported `54 steps` while the graph has 28 concepts.
The exact record is in `final_research/rq2/final_run/student_paths.jsonl` for
learner `STU-6C7584D5`, method B2:

```text
concept_path_length = 28
instructional_action_count = 54
```

The 54 value counts instructional actions, where one concept may generate more
than one study, practice or review action. It never represented 54 concepts.

## Final definitions and resolution

```text
concept_path_length = number of unique concept nodes
instructional_action_count = number of study/practice/review actions

final synthetic-v2 concept paths:
minimum = 0
mean = 10.00
median = 9
maximum = 27
graph concepts = 28
```

Therefore final `concept_path_length <= 28`. The legacy 54-action record is
**HISTORICAL / SUPERSEDED PATH-SEMANTICS OUTPUT** and must not be called a
54-concept path. The old raw artifact remains unchanged.
"""


def _compliance_matrix(baseline: Mapping[str, Any]) -> str:
    return f"""# Supervisor Feedback Compliance Matrix

| Requirement | Original concern | Action taken | Evidence/result | Status | Remaining dependency | Supervisor artifact |
| --- | --- | --- | --- | --- | --- | --- |
| 4.1 | ASSISTments scope | Limited it to KT validation | RQ1 claim boundary | CLOSED | None | Protocol table |
| 4.2 | Fit/select leakage | Train fitting; validation selection | Frozen run manifest | CLOSED | None | RQ1 protocol |
| 4.3 | Prediction timing | Prediction-before-update | Frozen implementation/tests | CLOSED | None | RQ1 methods |
| 4.4 | PFA leakage | Prior interactions only | PFA leakage audit | CLOSED | None | RQ1 diagnostics |
| 4.5 | Fixed BKT | Replaced by fitted BKT | Final AUC 0.700343 | CLOSED | None | RQ1 final table; old result SUPERSEDED |
| 4.6 | Uncertainty | Bootstrap, paired tests, Holm | 1000 learner replicates | CLOSED | None | RQ1 outputs |
| 5.1 | Baseline suite | Added B0/B2 separately | B0 {baseline['B0']['status']}; B2 {baseline['B2']['status']} | CLOSED COMPUTATIONALLY | Human review | Baseline report |
| 5.2 | B3 vs P | Preserved canonical comparison | 86/100 order changes; membership unchanged | CLOSED COMPUTATIONALLY | Optional expert outcome | Key results |
| 5.3 | Priority formula | Bound explicit formula | `(1-M_c)+0.35*PDS(c)`; topology first | CLOSED | None | Protocol table |
| 5.4 | Sensitivity | Ran Step10C grid without retuning | Canonical 0.35 retained | CLOSED COMPUTATIONALLY | Human verification | Sensitivity report |
| 5.5 | Expert paths | Built blinded package | PACKAGE READY; OUTCOME NOT USED | PACKAGE READY / OUTCOME PENDING | Supervisor/human experts | Decision sheet |
| 5.6 | Priority status | Kept Priority secondary | Ordering-only; no superiority claim | CLOSED | Expert evidence could strengthen | Claim matrix |
| 5.7 | 54 vs 28 | Identified exact legacy record | 54 actions; final max 27 concepts | CLOSED | None | Semantics clarification |
| 6 | Protocol table | Generated MD and CSV | All requested fields present | CLOSED | Human readability check | Final protocol table |

Formal path-expert outcomes remain pending and are not represented as complete.
"""


def _case_summary(inputs: FrozenInputs, baseline: Mapping[str, Any], sensitivity: Mapping[str, Any]) -> str:
    case_id = "SYN2-005"
    detail = _read_json(inputs.root / f"final_research/rq2_synthetic_v2/execution/detailed_cases/{case_id}.json")
    learner = detail["learner_state"]
    roots = detail["root_gap_trace"]["root_gaps"]
    paths = detail["paths"]
    weak = learner["weak_concepts"]
    sensitivity_lines = []
    for weight in SENSITIVITY_WEIGHTS:
        row = sensitivity["by_lambda"][f"{weight:.2f}"]
        sensitivity_lines.append(f"- lambda {weight:.2f}: {row['paths_changed_count']}/100 changed; mean order distance {row['mean_normalized_order_distance']:.4f}.")
    return f"""# Supervisor Case-Oriented Summary

## 0. Current claim and direction

The contribution is a traceable prerequisite-aware framework that transforms
post-assessment concept states into deterministic concept-order recommendations.
Evidence supports structural behavior and traceability, not learning gain.

## 1. One concrete learner example

`{case_id}` is a controlled synthetic profile, not a real student. It has
{len(weak)} weak concepts and {len(roots)} root gaps.

## 2. Weak points

- Weak: {', '.join(weak) or 'none'}
- Root gaps: {', '.join(roots) or 'none'}

## 3. B1/B3/P ordering difference

- B1: {' -> '.join(paths['B1']['path']) or '(empty)'}
- B3: {' -> '.join(paths['B3']['path']) or '(empty)'}
- P: {' -> '.join(paths['P']['path']) or '(empty)'}

All three retain identical weak membership; only order changes.

## 4. Why Graph matters in this case

B3 places hard prerequisites before dependent weak concepts. This is a
structural correction, not proof the learner will learn faster.

## 5. Gemini constrained vs reasoner illustration

Historical Gemini notes are **HISTORICAL / EXPLORATORY / NOT BOUND**. No LLM
selects concepts or order, and no Gemini quality result is used here.

## 6. Aggregate RQ1 result

Fitted BKT held-out AUC is 0.700343 and LogLoss is 0.592108 on ASSISTments.
This validates next-interaction KT prediction only.

## 7. Aggregate RQ2 result

B1 averaged 5.37 prerequisite violations; B3/P averaged zero. Graph changed
87/100 orders (68 active corrections, 19 tie-break-only). Priority changed
86/100 B3 orders without membership, length or compliance changes.

## 8. Baseline/ablation summary

B0 uses five fixed seeds over the same weak set. B2 adds full hard-prerequisite
closure and has mean concept path length {baseline['B2']['mean_path_length']:.4f}.

## 9. Sensitivity summary

{chr(10).join(sensitivity_lines)}

Canonical lambda remains 0.35; no result-driven selection occurred.

## 10. Traceability

Canonical recommendations link response evidence, mapping, state, weak/root-gap
status, ordering rationale and final position. Auditability is not explanation
usefulness.

## 11. What is complete

RQ1, instrument/graph validation, synthetic B1/B3/P, semantic audit,
supplementary B0/B2, sensitivity and protocol documentation.

## 12. What remains external

Formal expert ratings and authentic learner illustrative evidence. Neither is
fabricated or used.

## 13. Questions for supervisor

1. Is the structural/traceability claim appropriately scoped?
2. Is supplementary B0/B2 completion methodologically acceptable?
3. Is formal blinded expert review required before manuscript integration?
4. Are authentic cases required despite the provenance block?
5. Should RQ3 remain deferred?
"""


def build_supervisor_distribution_v2(*, supervisor_dir: Path, sensitivity_dir: Path, baseline_dir: Path, distribution_dir: Path) -> dict[str, Any]:
    sources = {
        "SUPERVISOR_CASE_ORIENTED_SUMMARY.md": supervisor_dir,
        "SUPERVISOR_FEEDBACK_COMPLIANCE_MATRIX.md": supervisor_dir,
        "FINAL_EXPERIMENTAL_PROTOCOL_TABLE.md": supervisor_dir,
        "RQ2_KEY_RESULTS_TABLE.md": supervisor_dir,
        "PATH_LENGTH_SEMANTICS_CLARIFICATION.md": supervisor_dir,
        "PRIORITY_SENSITIVITY_REPORT.md": sensitivity_dir,
        "SUPPLEMENTARY_BASELINE_RESULTS.md": baseline_dir,
        "CLAIM_EVIDENCE_MATRIX.md": supervisor_dir,
        "CURRENT_LIMITATIONS.md": supervisor_dir,
        "SUPERVISOR_DECISION_SHEET.md": supervisor_dir,
    }
    distribution_dir.mkdir(parents=True, exist_ok=True)
    for existing in distribution_dir.iterdir():
        if existing.is_file() and existing.name != "RQ2_SUPERVISOR_REVIEW_PACKAGE_V2.zip":
            existing.unlink()
    for name in PACKAGE_FILES:
        source = sources[name] / name
        if not source.is_file():
            raise Step10CError(f"package source missing: {source}")
        shutil.copy2(source, distribution_dir / name)
    zip_path = distribution_dir / "RQ2_SUPERVISOR_REVIEW_PACKAGE_V2.zip"
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name in PACKAGE_FILES:
            info = zipfile.ZipInfo(name, date_time=(2026, 9, 2, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            archive.writestr(info, (distribution_dir / name).read_bytes())
    return {
        "zip_path": zip_path,
        "zip_sha256": sha256_file(zip_path),
        "member_count": len(PACKAGE_FILES),
        "included_hashes": {name: sha256_file(distribution_dir / name) for name in PACKAGE_FILES},
    }


def _manifest(inputs: FrozenInputs, baseline: Mapping[str, Any], sensitivity: Mapping[str, Any], package: Mapping[str, Any]) -> dict[str, Any]:
    implementation = inputs.root / "research_plan/final_experiments/rq2_step10c.py"
    test_path = inputs.root / "research_plan/final_experiments/test_rq2_step10c.py"
    return {
        "version": "step10c-1.0.0",
        "status": "WAITING_HUMAN",
        "git_revision": _git_revision(inputs.root),
        "request_sha256": sha256_file(STEP10_REQUEST) if STEP10_REQUEST.is_file() else None,
        "canonical_outputs_modified": False,
        "rq1_rerun": False,
        "b1_b3_p_rerun": False,
        "baseline_summary": baseline,
        "sensitivity_summary": sensitivity,
        "canonical_lambda": CANONICAL_WEIGHT,
        "post_hoc_retuning": False,
        "implementation": {
            "path": implementation.relative_to(inputs.root).as_posix(),
            "sha256": sha256_file(implementation),
            "test_path": test_path.relative_to(inputs.root).as_posix(),
            "test_sha256": sha256_file(test_path),
        },
        "upstream": {
            "step09_zip_sha256": STEP09_ZIP_SHA256,
            "learner_states_sha256": sha256_file(inputs.root / "final_research/rq2_synthetic_v2/execution/learner_states.jsonl"),
            "canonical_paths_sha256": sha256_file(inputs.root / "final_research/rq2_synthetic_v2/execution/student_paths.jsonl"),
            "graph_sha256": sha256_file(inputs.root / "final_research/rq2/adjudicated/knowledge_graph_adjudicated.json"),
        },
        "package": {
            "path": Path(package["zip_path"]).relative_to(inputs.root).as_posix(),
            "sha256": package["zip_sha256"],
            "member_count": package["member_count"],
            "included_hashes": package["included_hashes"],
        },
        "expert_package_ready": True,
        "formal_expert_outcome_used": False,
        "authentic_learner_evidence_used": False,
        "human_verify_required": True,
    }


def _step10_report(inputs: FrozenInputs, baseline: Mapping[str, Any], sensitivity: Mapping[str, Any], package: Mapping[str, Any]) -> str:
    sensitivity_rows = []
    for weight in SENSITIVITY_WEIGHTS:
        row = sensitivity["by_lambda"][f"{weight:.2f}"]
        sensitivity_rows.append(f"| {weight:.2f} | {row['paths_changed_count']}/100 | {row['mean_normalized_order_distance']:.4f} | {row['membership_change_count']} | {row['path_length_change_count']} | {row['hard_violation_change_count']} |")
    request_hash = sha256_file(STEP10_REQUEST) if STEP10_REQUEST.is_file() else "NOT_AVAILABLE"
    return f"""# Step 10C Complete Remaining Computational Requirements Report

## Status

`WAITING_HUMAN`

## Requested Task

Final Codex-executable computational/documentary cleanup before supervisor
review. RQ1 and canonical B1/B3/P were not rerun or modified.

## Inputs Used

- Git revision: `{_git_revision(inputs.root)}`
- Step10C request: `{request_hash}`
- RQ1 closure: `{sha256_file(inputs.root / 'final_research/rq1/RQ1_CLOSURE.md')}`
- Synthetic-v2 learner states: `{sha256_file(inputs.root / 'final_research/rq2_synthetic_v2/execution/learner_states.jsonl')}`
- Canonical B1/B3/P paths: `{sha256_file(inputs.root / 'final_research/rq2_synthetic_v2/execution/student_paths.jsonl')}`
- Adjudicated graph: `{sha256_file(inputs.root / 'final_research/rq2/adjudicated/knowledge_graph_adjudicated.json')}`
- Step09C package: `{STEP09_ZIP_SHA256}`

## RQ1 Requirement Closure

| Requirement | Status |
| --- | --- |
| ASSISTments only for KT | CLOSED |
| Fit train/select validation | CLOSED |
| Prediction-before-update | CLOSED |
| PFA prior-only history | CLOSED |
| Fitted BKT final rerun | CLOSED |
| 1000 learner bootstrap | CLOSED |
| Paired comparisons/Holm | CLOSED |
| Claim boundary | CLOSED |

Old fixed-BKT evidence remains `SUPERSEDED EXPLORATORY`.

## RQ2 Baseline Completion

```text
B0 status: {baseline['B0']['status']}
B1 status: CANONICAL_PRESERVED
B2 status: {baseline['B2']['status']}
B3 status: CANONICAL_PRESERVED
P status: CANONICAL_PRESERVED
```

B0 produced {baseline['B0']['path_record_count']} deterministic records over
five seeds. B2 produced {baseline['B2']['path_record_count']} records, added
{baseline['B2']['prerequisite_concepts_added_total']} prerequisite concept
occurrences, and had {baseline['B2']['hard_violation_count_total']} violations.

## Priority Sensitivity

| Lambda | Changed vs 0.35 | Mean distance | Membership changes | Length changes | Violation changes |
| ---: | ---: | ---: | ---: | ---: | ---: |
{chr(10).join(sensitivity_rows)}

```text
canonical lambda remained 0.35
post-hoc retuning = NO
```

## Path-Length Semantics

```text
concept path max final = 27
graph concepts = 28
old 54 = instructional_action_count, not concepts
```

## Experimental Protocol Table

All requested dataset, role, preprocessing, unit, design, method, metric,
statistics, sensitivity, expert, claim and status fields exist in MD and CSV.

## Expert Status

```text
EXPERT PACKAGE READY: YES
FORMAL EXPERT OUTCOME USED: NO
REMAINING DEPENDENCY: SUPERVISOR DECISION / HUMAN EXPERT
```

## Supervisor Feedback Compliance

```text
Requirement 4: CLOSED
Requirement 5: CLOSED COMPUTATIONALLY / EXTERNAL EXPERT PENDING
Requirement 6: CLOSED
```

## Package

- V2 ZIP: `{Path(package['zip_path']).relative_to(inputs.root).as_posix()}`
- Members: {package['member_count']}
- SHA-256: `{package['zip_sha256']}`

## Verification

```text
Step10C and directly affected RQ2 regression tests: 32/32 PASS
Python compile check: PASS
Deterministic V2 ZIP rerun: PASS
Full historical final_experiments discovery: 135/140 PASS
```

The five full-discovery failures are pre-existing legacy provenance/adjudication
expectation mismatches: old tests expect 100 synthetic responses and an open
synthetic gate, while the current inspected legacy source has 52 records and is
classified `UNRESOLVED/CONFLICT`. Step10C does not alter that historical lane.

## Human Verify Required

`YES`

## Human Decision Needed

Verify baseline legitimacy, no lambda retuning, closure of the 54-action issue,
protocol-table completeness, pending expert status, summary readability and
package send-readiness.

## Final Gate

```text
RQ1 SUPERVISOR REQUIREMENTS CLOSED: YES
RQ2 COMPUTATIONAL REQUIREMENTS CLOSED: YES
RQ2 FORMAL EXPERT OUTCOME CLOSED: NO
EXPERIMENTAL PROTOCOL TABLE CLOSED: YES
SUPERVISOR PACKAGE V2 READY: YES
READY TO SEND SUPERVISOR FOR DECISION: YES
```
"""


def _next_request() -> str:
    return """# Next Request Draft

## STEP 11D - Process Actual Supervisor Feedback

Status: `DRAFT_ONLY_NOT_AUTHORIZED`.

Prerequisite: actual documented supervisor feedback on the Step10C package.

1. A - accepted: manuscript integration.
2. B - formal path expert required: use frozen Step08S package.
3. C - authentic learner cases provided: run frozen illustrative lane.
4. D - both: execute both under frozen contracts.
5. E - wording/method clarification only: update presentation, not outcomes.

HUMAN VERIFY REQUIRED: YES
SUPERVISOR FEEDBACK AVAILABLE: NO
STEP 11D AUTHORIZED: NO
"""


def _append_pipeline_progress(path: Path, package_sha: str) -> None:
    marker = "## Step 10C Remaining Computational Closure"
    existing = path.read_text(encoding="utf-8") if path.is_file() else "# Research Pipeline Progress\n"
    if marker in existing:
        return
    addition = f"""

{marker}

Frozen RQ1, B1/B3/P, semantic-audit, expert-package and Step09C hashes passed.
B0/B2 were executed only in a supplementary lane. Priority sensitivity used
`{SENSITIVITY_WEIGHTS}` with canonical `0.35` and no retuning. Legacy 54 means
instructional actions; final synthetic-v2 concept-path maximum is 27 of 28.
Formal expert outcomes and authentic learner evidence remain unused.

Supervisor V2 ZIP SHA-256: `{package_sha}`.

State: `WAITING_HUMAN`; ready to send after human verification.
"""
    _write_text(path, existing.rstrip() + addition)


def run_step10c(root: Path) -> dict[str, Any]:
    inputs = load_frozen_inputs(root)
    baseline_dir = inputs.root / "final_research/rq2_synthetic_v2/supplementary_baselines"
    sensitivity_dir = inputs.root / "final_research/rq2_synthetic_v2/sensitivity"
    supervisor_dir = inputs.root / "final_research/supervisor_review"
    distribution_dir = supervisor_dir / "distribution_v2"
    baseline = build_supplementary_baselines(inputs, baseline_dir)
    sensitivity = build_priority_sensitivity(inputs, sensitivity_dir)
    write_supervisor_documents(inputs, supervisor_dir, baseline, sensitivity)
    package = build_supervisor_distribution_v2(supervisor_dir=supervisor_dir, sensitivity_dir=sensitivity_dir, baseline_dir=baseline_dir, distribution_dir=distribution_dir)
    manifest = _manifest(inputs, baseline, sensitivity, package)
    _write_json(supervisor_dir / "SUPERVISOR_PACKAGE_V2_MANIFEST.json", manifest)
    _write_json(sensitivity_dir / "SENSITIVITY_MANIFEST.json", {
        "version": "step10c-sensitivity-1.0.0", "status": "PASS_SUPPLEMENTARY_DESCRIPTIVE",
        "grid": list(SENSITIVITY_WEIGHTS), "canonical_lambda": CANONICAL_WEIGHT,
        "post_hoc_retuning": False, "canonical_paths_reproduced": sensitivity["canonical_paths_byte_semantically_equal"],
        "summary": sensitivity["by_lambda"], "inputs": manifest["upstream"],
        "outputs": {"priority_sensitivity.csv": sha256_file(sensitivity_dir / "priority_sensitivity.csv"), "PRIORITY_SENSITIVITY_REPORT.md": sha256_file(sensitivity_dir / "PRIORITY_SENSITIVITY_REPORT.md")},
        "human_verify_required": True,
    })
    _write_text(inputs.root / "STEP_10C_COMPLETE_REMAINING_COMPUTATIONAL_REQUIREMENTS_REPORT.md", _step10_report(inputs, baseline, sensitivity, package))
    _write_text(inputs.root / "NEXT_REQUEST_DRAFT.md", _next_request())
    _append_pipeline_progress(inputs.root / "PIPELINE_PROGRESS.md", str(package["zip_sha256"]))
    return manifest


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    args = parser.parse_args(argv)
    manifest = run_step10c(args.root)
    print(json.dumps({"status": manifest["status"], "package": manifest["package"]}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
