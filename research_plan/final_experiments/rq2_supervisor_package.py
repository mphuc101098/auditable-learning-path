"""Build the Step 09C computational closure and supervisor review package.

This module reads frozen evidence and creates documentation only. It does not
rerun learner-state estimation, path generation, expert analysis, or any model.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import shutil
import statistics
import subprocess
import zipfile
from collections import Counter
from pathlib import Path
from typing import Any


PACKAGE_VERSION = "rq2-supervisor-review-1.0.0"
CLAIM_BOUNDARY_VERSION = "rq2-computational-1.0.0"
PACKAGE_DATE = "2026-09-02"
CASE_IDS = (
    "SYN2-041",
    "SYN2-065",
    "SYN2-005",
    "SYN2-095",
    "SYN2-031",
    "SYN2-064",
    "SYN2-083",
    "SYN2-094",
    "SYN2-057",
    "SYN2-010",
)
DISTRIBUTION_FILES = (
    "SUPERVISOR_RESEARCH_SUMMARY.md",
    "SUPERVISOR_DECISION_SHEET.md",
    "CURRENT_EVIDENCE_INVENTORY.md",
    "RQ2_KEY_RESULTS_TABLE.md",
    "CONTRIBUTION_STATEMENT.md",
    "CURRENT_LIMITATIONS.md",
    "CLAIM_EVIDENCE_MATRIX.md",
    "REMAINING_WORK_CHECKLIST.md",
    "RQ2_REPRESENTATIVE_CASES.md",
    "RQ2_COMPUTATIONAL_CLOSURE.md",
)
RQ2_REQUIRED_OUTPUTS = (
    "learner_states.jsonl",
    "concept_state_traces.jsonl",
    "root_gap_traces.jsonl",
    "student_paths.jsonl",
    "path_traces.jsonl",
    "baseline_metrics.csv",
    "paired_comparisons.csv",
    "RQ2_SYNTHETIC_V2_RESULTS.md",
)
RQ2_AUDIT_FILES = (
    "RQ2_PATH_SEMANTICS_AUDIT.md",
    "RQ2_METRIC_DICTIONARY.md",
    "GRAPH_EFFECT_AUDIT.csv",
    "PRIORITY_EFFECT_AUDIT.csv",
)


class SupervisorPackageError(ValueError):
    """Raised when a frozen evidence or packaging contract is violated."""


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def _read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def _write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text.rstrip() + "\n", encoding="utf-8")


def _write_json(path: Path, payload: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _git_revision(root: Path) -> str:
    result = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=root,
        capture_output=True,
        text=True,
        check=True,
    )
    return result.stdout.strip()


def _preflight(root: Path) -> dict[str, str]:
    required = [
        "research_protocol/rq1_protocol.md",
        "final_research/rq1/RQ1_PROTOCOL_FREEZE.md",
        "final_research/rq1/RQ1_CLOSURE.md",
        "final_research/rq1/FINAL_RUN_ATTEMPT.json",
        "final_research/rq2/adjudicated/historical_pack_1_adjudicated.json",
        "final_research/rq2/adjudicated/knowledge_graph_adjudicated.json",
        "final_research/rq2/adjudicated/adjudication_change_manifest.json",
        "final_research/rq2_synthetic_v2/execution/reproducibility_manifest.json",
        "final_research/rq2_synthetic_v2/execution/SELECTED_CASES_FREEZE.json",
        "final_research/rq2_synthetic_v2/audit/SOURCE_ARTIFACT_HASH_AUDIT.json",
        "final_research/rq2_synthetic_v2/expert_review/EXPERT_PACKAGE_MANIFEST.json",
        "final_research/rq2_synthetic_v2/expert_review/distribution/RQ2_SYNTHETIC_V2_EXPERT_REVIEW_PACKAGE.zip",
    ]
    required.extend(
        f"final_research/rq2_synthetic_v2/execution/{name}"
        for name in RQ2_REQUIRED_OUTPUTS
    )
    required.extend(
        f"final_research/rq2_synthetic_v2/audit/{name}"
        for name in RQ2_AUDIT_FILES
    )
    required.extend(
        f"final_research/rq2_synthetic_v2/execution/detailed_cases/{case_id}.json"
        for case_id in CASE_IDS
    )
    required.extend(
        f"final_research/rq1/final_run/{path.name}"
        for path in (root / "final_research/rq1/final_run").glob("*")
        if path.is_file()
    )
    missing = [relative for relative in required if not (root / relative).is_file()]
    if missing:
        raise SupervisorPackageError(f"required frozen evidence missing: {missing}")

    rq1_attempt = _read_json(root / "final_research/rq1/FINAL_RUN_ATTEMPT.json")
    if rq1_attempt.get("status") != "COMPLETE":
        raise SupervisorPackageError("RQ1 one-shot final attempt is not COMPLETE")
    freeze_hash = sha256_file(root / "final_research/rq1/RQ1_PROTOCOL_FREEZE.md")
    if freeze_hash != rq1_attempt.get("freezeSha256"):
        raise SupervisorPackageError("RQ1 protocol freeze hash mismatch")
    run_manifest = root / "final_research/rq1/final_run/run_manifest.json"
    if sha256_file(run_manifest) != rq1_attempt["details"]["runManifestSha256"]:
        raise SupervisorPackageError("RQ1 final run manifest hash mismatch")
    rq1_repro = _read_json(root / "final_research/rq1/final_run/reproducibility_manifest.json")
    protocol_hash = sha256_file(root / "research_protocol/rq1_protocol.md")
    if protocol_hash != rq1_repro["implementation_sha256"]["normative_protocol"]:
        raise SupervisorPackageError("RQ1 normative protocol hash mismatch")
    for name, expected in rq1_repro["artifact_sha256"].items():
        actual = sha256_file(root / "final_research/rq1/final_run" / name)
        if actual != expected:
            raise SupervisorPackageError(f"RQ1 final artifact hash mismatch: {name}")

    adjudication = _read_json(
        root / "final_research/rq2/adjudicated/adjudication_change_manifest.json"
    )
    for key in ("newInstrument", "newGraph"):
        reference = adjudication[key]
        path = root / str(reference["path"]).replace("\\", "/")
        if sha256_file(path) != reference["sha256"]:
            raise SupervisorPackageError(f"RQ2 adjudicated hash mismatch: {key}")
    graph_validation = adjudication["graphValidation"]
    expected_graph = {
        "conceptCount": 28,
        "prerequisiteCount": 29,
        "supportsCount": 5,
        "dag": True,
        "supportsHardLogicIsolation": True,
    }
    if any(graph_validation.get(key) != value for key, value in expected_graph.items()):
        raise SupervisorPackageError("adjudicated graph contract mismatch")
    instrument = adjudication["instrumentValidation"]
    if instrument.get("itemCount") != 150 or instrument.get("usableScoringItemCount") != 148:
        raise SupervisorPackageError("adjudicated instrument count mismatch")
    if instrument.get("excludedItemIds") != ["Q017", "Q026"]:
        raise SupervisorPackageError("adjudicated excluded item set mismatch")

    rq2_repro = _read_json(
        root / "final_research/rq2_synthetic_v2/execution/reproducibility_manifest.json"
    )
    execution_dir = root / "final_research/rq2_synthetic_v2/execution"
    for name, expected in rq2_repro["outputs"].items():
        if sha256_file(execution_dir / name) != expected:
            raise SupervisorPackageError(f"RQ2 execution hash mismatch: {name}")
    audit = _read_json(
        root / "final_research/rq2_synthetic_v2/audit/SOURCE_ARTIFACT_HASH_AUDIT.json"
    )
    if not audit.get("source_artifacts_byte_identical"):
        raise SupervisorPackageError("Step 07A source integrity was not closed")
    for relative, expected in audit["after"].items():
        if sha256_file(root / relative) != expected:
            raise SupervisorPackageError(f"Step 07A frozen source changed: {relative}")

    selected = _read_json(execution_dir / "SELECTED_CASES_FREEZE.json")
    selected_ids = tuple(
        str(item["learner_id"]) if isinstance(item, dict) else str(item)
        for item in selected["selected_cases"]
    )
    if selected_ids != CASE_IDS:
        raise SupervisorPackageError(f"frozen case set changed: {selected_ids}")

    expert = _read_json(
        root / "final_research/rq2_synthetic_v2/expert_review/EXPERT_PACKAGE_MANIFEST.json"
    )
    if not expert.get("source_artifacts_unchanged") or expert.get("fabricated_rating_count") != 0:
        raise SupervisorPackageError("Step 08S package integrity contract failed")
    expert_zip = root / "final_research/rq2_synthetic_v2/expert_review" / expert["distribution_zip"]["path"]
    if sha256_file(expert_zip) != expert["distribution_zip"]["sha256"]:
        raise SupervisorPackageError("Step 08S distribution ZIP hash mismatch")

    return {relative: sha256_file(root / relative) for relative in sorted(set(required))}


def _derive_results(root: Path) -> dict[str, Any]:
    execution = root / "final_research/rq2_synthetic_v2/execution"
    learners = _read_jsonl(execution / "learner_states.jsonl")
    paths = _read_jsonl(execution / "student_paths.jsonl")
    traces = _read_jsonl(execution / "path_traces.jsonl")
    root_traces = _read_jsonl(execution / "root_gap_traces.jsonl")
    metrics = _read_csv(execution / "baseline_metrics.csv")
    scoring_path = root / "final_research/rq2_synthetic_v2/scoring_interactions_v2.csv"
    scoring_rows = _read_csv(scoring_path)
    graph_rows = _read_csv(
        root / "final_research/rq2_synthetic_v2/audit/GRAPH_EFFECT_AUDIT.csv"
    )
    priority_rows = _read_csv(
        root / "final_research/rq2_synthetic_v2/audit/PRIORITY_EFFECT_AUDIT.csv"
    )

    if len(learners) != 100 or len(scoring_rows) != 14_800 or len(traces) != 3_000:
        raise SupervisorPackageError("RQ2 cohort/interaction/trace count mismatch")
    if any(len(row["concept_mastery"]) != 28 for row in learners):
        raise SupervisorPackageError("not every synthetic profile has 28 concept states")

    weak_counts = [len(row["weak_concepts"]) for row in learners]
    root_counts = [len(row["root_gaps"]) for row in root_traces]
    metric_by_method: dict[str, list[dict[str, str]]] = {
        method: [row for row in metrics if row["method"] == method]
        for method in ("B1", "B3", "P")
    }
    violation_mean = {
        method: statistics.mean(float(row["prerequisite_violation_count"]) for row in rows)
        for method, rows in metric_by_method.items()
    }
    path_lookup = {
        (str(row["learner_id"]), str(row["method"])): list(row["path"])
        for row in paths
    }
    membership_equal = sum(
        set(path_lookup[(learner_id, "B1")])
        == set(path_lookup[(learner_id, "B3")])
        == set(path_lookup[(learner_id, "P")])
        for learner_id in sorted({str(row["learner_id"]) for row in paths})
    )
    graph_counts = Counter(row["classification"] for row in graph_rows)
    priority_changed = sum(row["priority_changed_order"].lower() == "true" for row in priority_rows)

    expected = {
        "weak_mean": 10.0,
        "root_mean": 4.23,
        "B1_violation_mean": 5.37,
        "B3_violation_mean": 0.0,
        "P_violation_mean": 0.0,
        "active_corrections": 68,
        "tiebreak_only": 19,
        "no_graph_effect": 13,
        "priority_changed": 86,
        "membership_equal": 100,
    }
    actual = {
        "weak_mean": statistics.mean(weak_counts),
        "root_mean": statistics.mean(root_counts),
        "B1_violation_mean": violation_mean["B1"],
        "B3_violation_mean": violation_mean["B3"],
        "P_violation_mean": violation_mean["P"],
        "active_corrections": graph_counts["ACTIVE_CONSTRAINT_CORRECTION"],
        "tiebreak_only": graph_counts["TOPOLOGICAL_TIEBREAK_ONLY"],
        "no_graph_effect": graph_counts["NO_GRAPH_EFFECT"],
        "priority_changed": priority_changed,
        "membership_equal": membership_equal,
    }
    for key, expected_value in expected.items():
        if abs(float(actual[key]) - float(expected_value)) > 1e-9:
            raise SupervisorPackageError(
                f"Step 07A interpretation mismatch for {key}: {actual[key]} != {expected_value}"
            )
    return actual


def _closure() -> str:
    return """# RQ2 Computational Evidence Closure

Status: **PRELIMINARY CLOSED - COMPUTATIONAL LANE ONLY**

## Research Question

How does integrating estimated learner knowledge state with prerequisite
relations change the structure and traceability of generated learning paths
under controlled WebDev learner profiles compared with mastery-only
recommendations, and what incremental effect does the Priority mechanism
introduce?

## Evidence Scope

This closure uses frozen `CONTROLLED_SYNTHETIC_ALGORITHMIC_EVIDENCE`. The 100
profiles are deterministic simulations, not authentic learners. No experiment,
learner-state estimate, path, graph, or model was regenerated for this closure.

## Fixed Post-Assessment BKT Setup

```text
L0 = 0.30
T  = 0.09
G  = 0.20
S  = 0.10

weak       < 0.50
developing = 0.50 to <0.80
strong     >= 0.80
```

These are post-assessment concept-state estimates. They are not longitudinal
learning change and are not ground-truth latent mastery.

## Methods

- **B1:** mastery-only ordering of every concept with mastery below 0.50.
- **B3:** the same weak-concept membership ordered under the frozen 29-edge hard prerequisite DAG.
- **P:** the same weak-concept membership and hard constraints, with Priority used among topologically eligible concepts.

The five `supports` edges are descriptive and never act as hard constraints.

## Observed Synthetic Result

| Finding | Frozen result |
| --- | ---: |
| Controlled synthetic profiles | 100 |
| Concept states per profile | 28 |
| Scoring interactions | 14,800 |
| Mean weak concepts | 10.00 |
| Mean root gaps | 4.23 |
| Mean B1 prerequisite violations | 5.37 |
| Mean B3 prerequisite violations | 0.00 |
| Mean P prerequisite violations | 0.00 |
| B1 to B3 active corrections | 68/100 |
| B1 to B3 topological/tie-break-only changes | 19/100 |
| B1 equals B3 | 13/100 |
| B3 to P order changed | 86/100 |
| B3 equals P | 14/100 |
| B1/B3/P membership equal: 100/100 | Confirmed |

Coverage is substantively complete for 99 profiles. `SYN2-041` has zero weak
and root-gap targets, so its coverage is N/A and all three paths are empty.

## Guaranteed By Design

- B1, B3, and P return every and only concept with mastery below 0.50.
- B3 and P enforce hard prerequisite order and exclude support edges from hard logic.
- P preserves B3 membership and hard structural compliance.
- Every path is bounded by the 28-concept catalog.
- Every emitted recommendation has a machine-readable evidence trace.

These are algorithmic contracts, not empirical learning-effect findings.

## Traceability Chain

```text
response evidence
-> concept mapping
-> concept state
-> weak concept
-> graph/prerequisite evidence where applicable
-> ordering rule
-> final path position
```

## Negative And Null Findings

- Graph did not change path membership.
- Priority did not change path membership.
- Priority did not improve structural compliance beyond B3.
- Root-gap detection did not add, remove, or reorder concepts in this lane.
- Some profiles had no Graph effect or no Priority effect.
- Pedagogical superiority has not been established.
- Educational effectiveness and learning gain were not evaluated.

## Allowed Claims

1. The frozen framework transforms learner-state estimates into deterministic,
   fully traceable WebDev concept-order recommendations.
2. Hard prerequisite constraints remove active prerequisite-order violations
   relative to mastery-only ordering in controlled synthetic profiles.
3. The Priority term changes ordering among topologically eligible weak
   concepts for many controlled profiles.
4. The decision process is machine-traceable.

## Forbidden Claims

The current evidence does not support better student learning, learning-gain
improvement, real-world effectiveness, causal benefit, population superiority,
authentic learner personalization, cross-domain generalization, or
expert-confirmed pedagogical superiority.

## Closure Decision

The current RQ2 computational evidence lane is preliminarily closed. RQ2 is not
fully closed. Formal expert path-quality evidence and authentic learner
illustrative cases remain supervisor-controlled future branches.
"""


def _inventory() -> str:
    return """# Current Evidence Inventory

| Evidence | Status | Scope and interpretation |
| --- | --- | --- |
| RQ1 predictive evaluation | CLOSED | One-shot held-out ASSISTments evaluation; interaction-level predictive evidence only. |
| RQ1 protocol and outputs | FROZEN | Normative protocol, freeze, run manifest, metrics, bootstrap and paired comparisons are immutable. |
| WebDev 150-question historical instrument | EXPERT_VALIDATED_INPUT | Historical content preserved; 148 items form the final scoring set. |
| Question-to-concept adjudication | EXPERT_VALIDATED_INPUT | Q005 remapped to C21; Q125 remapped to C25; Q017/Q026 excluded from scoring. |
| WebDev concept graph | EXPERT_VALIDATED_INPUT | 28 concepts, 29 hard prerequisites, 5 descriptive support edges; DAG validated. |
| Synthetic-v2 cohort | FROZEN | 100 deterministic, explicitly synthetic, graph-independent and BKT-independent generated profiles. |
| Post-assessment learner states | COMPUTATIONAL_EVIDENCE | Fixed-BKT state estimates for 28 concepts/profile; not ground-truth mastery. |
| B1/B3/P paths | COMPUTATIONAL_EVIDENCE | Frozen deterministic ordering outputs over identical weak-concept membership. |
| Structural metrics and paired records | COMPUTATIONAL_EVIDENCE | Compliance, coverage, order change and trace completeness; not effectiveness. |
| Recommendation traceability | COMPUTATIONAL_EVIDENCE | 3,000 complete concept-position trace records. |
| Ten representative cases | FROZEN | Preselected before expert review; controlled synthetic examples only. |
| Step 08S blinded expert package | READY_BUT_NOT_USED | Available for formal validation if the supervisor requires it. |
| Expert path ratings | UNSUPPORTED | Not collected, ingested, analyzed, revealed or fabricated for current evidence. |
| Authentic WebDev learners | OPTIONAL_FUTURE | No authentic learner evidence is used in current RQ2 closure. |
| Learning gain or intervention effectiveness | UNSUPPORTED | No post-test/intervention design exists in the current evidence. |
| Cross-domain generalization | UNSUPPORTED | Current graph and path findings are WebDev-specific. |
"""


def _key_results() -> str:
    return """# RQ2 Key Results Table

All results below are **STRUCTURAL / COMPUTATIONAL**, not educational effectiveness.

| Evidence | B1 | B3 | P | Interpretation | Claim type |
| --- | --- | --- | --- | --- | --- |
| Mean prerequisite violations | 5.37 | 0.00 | 0.00 | Hard graph ordering removes measured active violations; P preserves compliance. | STRUCTURAL / COMPUTATIONAL |
| Full weak coverage | 99 full, 1 N/A | 99 full, 1 N/A | 99 full, 1 N/A | Every weak concept is returned; SYN2-041 has no target set. | GUARANTEED + AUDITED |
| Full root-gap coverage | 99 full, 1 N/A | 99 full, 1 N/A | 99 full, 1 N/A | Root gaps annotate already-weak concepts and do not alter paths. | STRUCTURAL / COMPUTATIONAL |
| Path membership | Same weak set | Same weak set | Same weak set | Membership equality is 100/100; method effect is ordering only. | GUARANTEED + AUDITED |
| Path length | Mean 10; range 0-27 | Same | Same | Length equals weak count; 10 is a mean, not top-K. | STRUCTURAL / COMPUTATIONAL |
| Graph ordering effect | Reference | 68 active corrections; 19 tie-break-only; 13 unchanged | Inherits hard topology | Graph effect is ordering-only in this lane. | OBSERVED SYNTHETIC |
| Priority ordering effect | N/A | Reference | 86 changed; 14 unchanged | Priority reorders eligible concepts but adds no compliance benefit beyond B3. | OBSERVED SYNTHETIC |
| Traceability | Complete | Complete | Complete | 3,000/3,000 actual recommendations have trace records. | MACHINE-AUDITABLE |
"""


def _contribution() -> str:
    return """# Contribution Statement

## Core Contribution

> A traceable prerequisite-aware learning-path construction framework combining
> estimated learner concept states, an expert-adjudicated prerequisite graph,
> and deterministic ordering logic.

## Supporting Contributions

1. A reproducible RQ1 knowledge-tracing validation with held-out predictive evidence.
2. An expert-adjudicated 150-item WebDev instrument with 148 scoring items.
3. An expert-adjudicated 28-concept DAG with 29 hard prerequisites and 5 non-hard support relations.
4. Machine-readable evidence-to-position traces for every generated recommendation.
5. Controlled synthetic algorithmic evaluation separating graph correction from Priority reordering.

## Not The Core Contribution

- Priority alone, unless later pedagogically validated.
- Any LLM component; none is used for path generation in this evidence lane.
- The synthetic generator itself.
- Root-gap insertion, because root gaps were annotations and no insertion occurred.
- Claims of learning gain, causal impact, or authentic learner effectiveness.
"""


def _limitations() -> str:
    return """# Current Limitations

| Limitation | Impact | Current mitigation | Possible future action | Required for current thesis? |
| --- | --- | --- | --- | --- |
| Controlled synthetic RQ2 profiles | Limits external validity and realism claims. | Deterministic frozen generation, explicit synthetic disclosure, structural claim boundary. | Add 3-10 authentic illustrative cases through the same frozen pipeline. | UNDECIDED |
| No authentic learner effectiveness study | Cannot claim real-world effectiveness. | Frame RQ2 as structural/computational evidence. | Prospective classroom or observational validation. | NO for the currently scoped computational claim |
| No learning-gain/post-test evidence | Cannot infer educational improvement. | Learning-outcome claims are forbidden. | Pre/post or controlled intervention study. | NO for current scope |
| One-shot post-assessment BKT state | Represents an assessment-derived state, not longitudinal growth. | Label all values as post-assessment estimates. | Collect time-indexed learner trajectories. | NO |
| Graph and Priority affect ordering only | No evidence of improved concept selection or path length. | Report membership equality and null findings explicitly. | Evaluate alternative selection only under a new protocol. | NO |
| Expert path-quality package prepared but unused | Pedagogical plausibility is not formally confirmed. | Frozen blinded package is ready if requested. | Obtain two qualified independent reviews. | UNDECIDED |
| No cross-domain generalization | Findings apply only to the frozen WebDev catalog. | Domain boundary is explicit. | Replicate with a separately adjudicated domain graph. | NO |
| Real-world applicability unvalidated | Operational usefulness for authentic learners is unknown. | Do not claim authentic personalization. | Supervisor-approved illustrative or prospective cases. | UNDECIDED |
| Synthetic diversity may not equal realism | Broad simulated profiles can still miss classroom behavior. | Generator is graph/BKT-independent and fully documented. | Calibrate future simulations against authentic distributions. | NO |
| Structural correctness is not pedagogical superiority | Constraint compliance alone cannot establish instructional quality. | Separate guaranteed properties from observed evidence and unsupported claims. | Formal expert review and learner outcome study. | UNDECIDED |
"""


def _claim_matrix() -> str:
    return """# Claim-Evidence Matrix

| Proposed claim | Evidence source | Evidence type | Strength | Allowed now? | Qualification | What would strengthen it? |
| --- | --- | --- | --- | --- | --- | --- |
| Fitted BKT improves held-out interaction prediction over skill prior and PFA. | RQ1 closure, frozen metrics, learner bootstrap and paired comparisons | Held-out predictive | Strong within RQ1 dataset | YES | Interaction-level ASSISTments prediction; not latent truth or WebDev transfer. | Independent replication and WebDev longitudinal data. |
| Hard prerequisite logic corrects active B1 order violations. | Graph audit, baseline metrics, traces | Controlled synthetic structural | Strong for frozen profiles | YES | 68/100 active corrections; ordering-only. | Authentic case audit and expert review. |
| Priority changes ordering among eligible weak concepts. | Priority audit and P traces | Controlled synthetic descriptive | Strong occurrence evidence | YES | 86/100 changed; no structural improvement beyond B3. | Formal pedagogical preference evidence. |
| Every recommendation is machine-traceable. | 3,000 path traces and denominator audit | Computational audit | Strong | YES | Trace completeness is not explanation usefulness. | Human trace-clarity ratings. |
| Generated orderings are pedagogically superior. | None in current evidence | Unsupported | None | NO | Expert ratings are not used. | Qualified blinded expert review and/or learner outcomes. |
| The framework improves learning outcomes. | None in current evidence | Unsupported | None | NO | No intervention or learning-gain design. | Pre/post or controlled outcome study. |
| Paths are applicable to authentic WebDev learners. | None in current closure | Unsupported | None | NO | Synthetic profiles are not authentic learners. | 3-10 illustrative authentic cases, then larger prospective validation. |
"""


def _decision_sheet() -> str:
    return """# Supervisor Decision Sheet

Reviewer: ____________________  Date: ____________________

## A. Contribution Scope

Is the contribution appropriately scoped?  YES / NO / REVISE

Comments:

________________________________________________________________________

## B. Computational Evidence

Is the current computational RQ2 evidence sufficient for the thesis?  YES / NO / CONDITIONAL

Comments:

________________________________________________________________________

## C. Formal Expert Evaluation

Is formal expert path-order evaluation required?  YES / NO / RECOMMENDED

If required, what qualification should reviewers have?

________________________________________________________________________

## D. Prepared Expert Materials

Are the blinded Step 08S materials methodologically acceptable?  YES / NO / REVISE

Comments:

________________________________________________________________________

## E. Authentic Learner Extension

Are authentic learner illustrative cases required?  YES / NO / RECOMMENDED

If available, can 3-10 complete learner attempts be obtained?  YES / NO / UNKNOWN

Comments:

________________________________________________________________________

## F. Claims And Positioning

Is the current claim boundary appropriate?  YES / NO / REVISE

Is positioning as a traceable prerequisite-aware learning-path framework acceptable?  YES / NO / REVISE

Comments:

________________________________________________________________________

## G. Completion Decision

What must be completed before the study is methodologically complete?

________________________________________________________________________

Decision branch: A / B / C / D / E

Signature or approval record: __________________________________________
"""


def _remaining_work() -> str:
    return """# Remaining Work Checklist

## Already Complete

- [x] RQ1 normative protocol, one-shot execution and closure.
- [x] WebDev instrument/question-to-concept validation and adjudication.
- [x] Knowledge-graph validation and adjudication.
- [x] Synthetic-v2 cohort freeze and quality control.
- [x] Post-assessment learner-state execution.
- [x] B1/B3/P path execution.
- [x] Trace generation and denominator validation.
- [x] RQ2 metric/path-semantics audit.
- [x] Ten-case freeze.
- [x] Blinded expert-package preparation.
- [x] Current computational RQ2 evidence closure.

## Pending Supervisor Decision

- [ ] Whether formal expert path-order evaluation is required.
- [ ] Required qualifications if expert evaluation is requested.
- [ ] Whether 3-10 authentic illustrative learner cases are required.
- [ ] Whether current claims and contribution scope are sufficient.

## Optional If Requested

- [ ] Distribute the frozen Step 08S package and analyze completed reviews.
- [ ] Run 3-10 authentic complete attempts through the unchanged frozen pipeline.
- [ ] Revise claim wording without altering frozen evidence.

## Required Before Final Manuscript Submission

- [ ] Integrate approved RQ1/RQ2 results into the thesis or paper.
- [ ] Produce final publication figures and tables.
- [ ] Complete discussion and limitations against supervisor decisions.
- [ ] Apply venue/university formatting and reference checks.
- [ ] Record final supervisor approval and evidence branch taken.
"""


def _representative_cases(root: Path) -> str:
    graph = _read_json(root / "final_research/rq2/adjudicated/knowledge_graph_adjudicated.json")
    concepts = {str(node["conceptId"]): str(node["name"]) for node in graph["nodes"]}
    graph_audit = {
        row["learner_id"]: row
        for row in _read_csv(root / "final_research/rq2_synthetic_v2/audit/GRAPH_EFFECT_AUDIT.csv")
    }
    priority_audit = {
        row["learner_id"]: row
        for row in _read_csv(root / "final_research/rq2_synthetic_v2/audit/PRIORITY_EFFECT_AUDIT.csv")
    }
    lines = [
        "# RQ2 Representative Cases",
        "",
        "These are exactly the 10 frozen controlled synthetic profiles. They are",
        "not authentic learners and do not establish pedagogical superiority.",
        "",
    ]
    for case_id in CASE_IDS:
        case = _read_json(
            root / f"final_research/rq2_synthetic_v2/execution/detailed_cases/{case_id}.json"
        )
        state = case["learner_state"]
        weak = list(state["weak_concepts"])
        roots = list(case["root_gap_trace"]["root_gaps"])
        graph_row = graph_audit[case_id]
        priority_row = priority_audit[case_id]
        lines.extend(
            [
                f"## {case_id}",
                "",
                "**Profile summary:** Controlled synthetic post-assessment profile; "
                f"{len(weak)} weak concepts, {len(roots)} root-gap annotations, "
                f"{state['scoring_interaction_count']} scoring interactions.",
                "",
                "### Weak Concepts",
                "",
            ]
        )
        if weak:
            lines.extend(
                f"- `{concept_id}` {concepts[concept_id]}: mastery "
                f"{float(state['concept_mastery'][concept_id]):.4f}"
                for concept_id in weak
            )
        else:
            lines.append("- None. SYN2-041 remains an empty recommendation control.")
        lines.extend(["", "**Root gaps:** " + (
            ", ".join(f"`{concept_id}` {concepts[concept_id]}" for concept_id in roots)
            if roots else "None (N/A)."
        ), ""])
        for method in ("B1", "B3", "P"):
            sequence = case["paths"][method]["path"]
            rendered = " -> ".join(f"{item} {concepts[item]}" for item in sequence)
            lines.append(f"**{method} path ({len(sequence)}):** {rendered or '[empty]'}")
            lines.append("")

        classification = graph_row["classification"]
        if classification == "ACTIVE_CONSTRAINT_CORRECTION":
            graph_change = (
                f"B3 corrected {graph_row['b1_violation_count']} active B1 hard-prerequisite "
                "ordering violation(s)."
            )
        elif classification == "TOPOLOGICAL_TIEBREAK_ONLY":
            graph_change = (
                "B3 changed deterministic order under topological scheduling, but B1 had no "
                "measured active hard-prerequisite violation."
            )
        else:
            graph_change = "B1 and B3 are identical; no Graph ordering effect was observed."
        if priority_row["priority_changed_order"].lower() == "true":
            priority_change = (
                "P reordered topologically eligible concepts relative to B3; this is an "
                "ordering occurrence, not evidence of better pedagogy."
            )
        else:
            priority_change = "B3 and P are identical; no incremental Priority effect was observed."
        lines.extend(
            [
                f"**What changed:** Graph class `{classification}`. {graph_change} {priority_change}",
                "",
                "**Why:** B3 applies the frozen hard-prerequisite DAG before deterministic "
                "tie-breaking. P applies the same hard topology and then its frozen Priority "
                "rule among eligible concepts. Root gaps are annotations only.",
                "",
                "**Safe interpretation:** This case illustrates a reproducible structural "
                "ordering outcome for a simulated profile. It does not demonstrate learning "
                "gain, authentic personalization, or pedagogical superiority.",
                "",
            ]
        )
    return "\n".join(lines)


def _summary() -> str:
    return """# Supervisor Research Summary

## 1. Research Problem

Learner recommendations should account for what a learner appears to know and
for the prerequisite structure of the domain, while remaining reproducible and
auditable. The study evaluates prediction separately from WebDev path structure.

## 2. Proposed Contribution

The proposed contribution is a traceable prerequisite-aware learning-path
construction framework combining estimated learner concept states, an
expert-adjudicated prerequisite graph, and deterministic ordering logic.

## 3. Research Questions

- **RQ1:** How accurately do frozen knowledge-tracing methods predict held-out interactions?
- **RQ2:** How do learner-state, hard prerequisites and Priority change path structure and traceability relative to mastery-only ordering under controlled WebDev profiles?

## 4. Overall Pipeline

```text
responses -> concept mapping -> post-assessment concept state -> weak set
          -> B1 mastery order / B3 hard-graph order / P graph+Priority order
          -> path position traces -> structural audit
```

## 5. RQ1 Method And Final Results

RQ1 is closed and immutable. A learner-disjoint 70/15/15 split was used;
selection used train/validation only, and the held-out test was consumed once.

| Model | AUC | Log loss | Brier | RMSE | Accuracy |
| --- | ---: | ---: | ---: | ---: | ---: |
| Global prior | 0.500000 | 0.654983 | 0.231151 | 0.480782 | 0.637862 |
| Skill prior | 0.621357 | 0.632534 | 0.220814 | 0.469908 | 0.650487 |
| Regularized PFA | 0.684664 | 0.612355 | 0.210390 | 0.458683 | 0.673191 |
| Fitted BKT | 0.700343 | 0.592108 | 0.202578 | 0.450087 | 0.693203 |

The safe RQ1 claim is interaction-level predictive improvement on held-out
ASSISTments learners. It is not true latent mastery recovery, causal learning
improvement, or direct transfer to WebDev learners. Macro learner/skill
heterogeneity remains explicitly reported in the RQ1 closure.

## 6. Instrument And Question Validation

The historical instrument preserves 150 questions. Expert adjudication yields
148 scoring items: Q017 and Q026 are excluded; Q005 maps to C21 and Q125 maps
to C25. Historical content and answer keys remain preserved.

## 7. Knowledge Graph Validation

The frozen WebDev graph has 28 concepts, 29 hard prerequisite edges and 5
support edges. It is a DAG. Support edges are excluded from hard path logic.

## 8. RQ2 Synthetic-V2 Design

The lane contains 100 deterministic controlled synthetic profiles and 14,800
scoring interactions. Generation was independent of the graph and BKT path
pipeline and was frozen before learner-state/path execution. These are not
authentic learners.

## 9. B1, B3 And P

- B1 orders the complete weak set by mastery.
- B3 reorders the same set under hard prerequisites.
- P retains the same set and topology, then uses Priority among eligible nodes.

## 10. RQ2 Computational Findings

- Mean weak concepts: 10.00; mean root gaps: 4.23.
- Mean prerequisite violations: B1 5.37; B3 0; P 0.
- B3 actively corrected B1 violations for 68 profiles, changed only by topology/tie-break for 19, and matched B1 for 13.
- P changed B3 order for 86 profiles and matched it for 14.
- Membership was identical across B1/B3/P for 100/100 profiles.
- Priority added no compliance benefit beyond B3.

## 11. Traceability

All 3,000 emitted concept recommendations have traces linking evidence,
concept state, weak/root annotations, graph scope, ordering rule and final
position. Machine traceability does not by itself prove explanation usefulness.

## 12. Representative Cases

The appendix contains exactly the 10 pre-frozen synthetic cases. SYN2-041 is a
zero-target empty-path control; no fallback recommendation is invented.

## 13. Negative And Null Findings

Graph and Priority do not change membership or path length. Root-gap detection
is annotation-only. Some profiles have no Graph or Priority difference.
Pedagogical superiority and educational effectiveness are not established.

## 14. Current Limitations

External validity is limited by controlled synthetic profiles, one-shot
post-assessment states, absence of learning-gain evidence, and no authentic
learner or formal path-quality evidence in the current closure.

## 15. Expert-Validation Status

The Step 08S blinded package is **AVAILABLE FOR FORMAL VALIDATION IF REQUIRED**.
Expert ratings are not part of the current evidence base and have not been
ingested, analyzed, revealed or fabricated.

## 16. Optional Authentic Learner Extension

If the supervisor requires and supplies suitable data, 3-10 complete authentic
attempts may be processed through the unchanged frozen pipeline as illustrative
cases. This would not establish population significance or causal impact.

## 17. What Is Already Complete

RQ1, instrument and graph adjudication, synthetic-v2 freeze, learner states,
B1/B3/P execution, traceability, semantic/metric audit, representative-case
freeze, Step 08S package and computational closure are complete.

## 18. What Remains

The supervisor must decide whether current evidence is sufficient, whether
formal expert review or authentic illustrative cases are required, and whether
the claim boundary is acceptable. Final manuscript integration is not yet authorized.
"""


def _next_request() -> str:
    return """# Next Request Draft

## Step 10D - Process Supervisor Decision And Branch Final Validation

Status: `DRAFT_ONLY_NOT_AUTHORIZED`.

Prerequisite: actual documented supervisor feedback on the Step 09C package.

Possible branches:

1. **A - Current evidence accepted:** authorize final thesis/paper integration.
2. **B - Formal expert validation required:** distribute the frozen Step 08S package, freeze actual returns, then analyze them under a separate request.
3. **C - Authentic illustrative cases required:** bind 3-10 complete authentic attempts and run the unchanged frozen pipeline under a separate protocol.
4. **D - Both B and C required:** execute both without altering frozen computational evidence.
5. **E - Claim revision only:** revise wording without changing data, methods or results.

Do not infer the supervisor decision. Do not execute any branch until the
decision sheet or equivalent written feedback is provided.

HUMAN VERIFY REQUIRED: YES
SUPERVISOR FEEDBACK AVAILABLE: NO
STEP 10D AUTHORIZED: NO
RQ2 FULLY CLOSED: NO
"""


def _report(zip_hash: str, source_hashes: dict[str, str], git_revision: str) -> str:
    selected = [
        "research_protocol/rq1_protocol.md",
        "final_research/rq1/RQ1_PROTOCOL_FREEZE.md",
        "final_research/rq1/RQ1_CLOSURE.md",
        "final_research/rq2/adjudicated/historical_pack_1_adjudicated.json",
        "final_research/rq2/adjudicated/knowledge_graph_adjudicated.json",
        "final_research/rq2_synthetic_v2/execution/reproducibility_manifest.json",
        "final_research/rq2_synthetic_v2/execution/SELECTED_CASES_FREEZE.json",
        "final_research/rq2_synthetic_v2/audit/RQ2_PATH_SEMANTICS_AUDIT.md",
        "final_research/rq2_synthetic_v2/expert_review/EXPERT_PACKAGE_MANIFEST.json",
    ]
    rows = "\n".join(f"| `{path}` | `{source_hashes[path]}` |" for path in selected)
    return f"""# Step 09C RQ2 Computational Closure And Supervisor Package Report

## Status

`WAITING_HUMAN`

## Requested Task

The current computational RQ2 lane was preliminarily closed and the supervisor
review package was created. Expert ratings were not used, authentic learner
evidence was not added, and final manuscript integration was not performed.

## Inputs Used

Git revision: `{git_revision}`.

| Major frozen input | SHA-256 |
| --- | --- |
{rows}

## Frozen Evidence Integrity

All required RQ1, adjudicated WebDev, synthetic-v2 execution/audit and Step 08S
package hashes passed preflight and remained byte-identical after packaging.
No model, learner state, path, graph, case or metric was rerun or modified.

## RQ2 Computational Closure

RQ2 evaluates how post-assessment learner-state estimates, hard prerequisite
relations and Priority change path structure and traceability relative to
mastery-only ordering. B1/B3/P retained identical membership for 100/100
profiles. B3 removed active B1 ordering violations in 68 profiles; topological
tie-breaking changed 19 more; 13 were unchanged. Priority changed B3 order in
86 profiles and changed neither membership nor structural compliance.

The lane guarantees deterministic all-weak membership, hard compliance for
B3/P and machine traces. Observed distributions and order changes apply only to
the 100 controlled synthetic profiles. Pedagogical superiority, authentic
personalization, learning gain and causal effectiveness are not supported.

## Expert Evidence Status

```text
EXPERT REVIEW PACKAGE: READY
EXPERT RATINGS USED IN CURRENT EVIDENCE: NO
FORMAL EXPERT VALIDATION: PENDING SUPERVISOR DECISION
```

## Authentic Learner Evidence Status

```text
AUTHENTIC LEARNER EVIDENCE USED: NO
OPTIONAL ILLUSTRATIVE CASE EXTENSION: PENDING SUPERVISOR DECISION
```

## Supervisor Package

The distribution contains the research summary, decision sheet, evidence
inventory, key-results table, contribution, limitations, claim matrix,
remaining-work checklist, 10-case appendix and computational closure.

ZIP: `final_research/supervisor_review/distribution/RQ2_SUPERVISOR_REVIEW_PACKAGE.zip`

ZIP SHA-256: `{zip_hash}`

## Research Readiness

```text
COMPUTATIONAL METHOD COMPLETE: YES
CURRENT RQ1 COMPLETE: YES
CURRENT RQ2 COMPUTATIONAL EVIDENCE COMPLETE: YES
FORMAL EXPERT VALIDATION REQUIRED BY CURRENT PROTOCOL: PENDING SUPERVISOR DECISION
REAL LEARNER EXTENSION REQUIRED BY CURRENT PROTOCOL: PENDING SUPERVISOR DECISION
SUPERVISOR REVIEW PACKAGE READY: YES
FINAL MANUSCRIPT READY: NO
```

## Human Verify Required

`YES`

## Human Decision Needed

Verify the computational closure wording, contribution statement, claim
boundary, limitations, representative cases, supervisor decision questions and
overall package readiness.

## Final Gate Status

```text
RQ1 CLOSED: YES
RQ2 COMPUTATIONAL LANE CLOSED: YES
EXPERT EVIDENCE USED: NO
AUTHENTIC LEARNER EVIDENCE USED: NO
SUPERVISOR PACKAGE READY: YES
RQ2 FULLY CLOSED: NO
FINAL PAPER/THESIS INTEGRATION AUTHORIZED: NO
```

## Recommended Next Step

Draft only: `STEP 10D - PROCESS SUPERVISOR DECISION AND BRANCH FINAL VALIDATION`.
No branch is authorized until actual supervisor feedback is received.
"""


def _write_deterministic_zip(distribution: Path) -> Path:
    zip_path = distribution / "RQ2_SUPERVISOR_REVIEW_PACKAGE.zip"
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for name in sorted(DISTRIBUTION_FILES):
            path = distribution / name
            info = zipfile.ZipInfo(name)
            info.date_time = (2026, 9, 2, 0, 0, 0)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            archive.writestr(info, path.read_bytes())
    return zip_path


def build_supervisor_package(
    *,
    root: Path,
    supervisor_dir: Path,
    closure_path: Path,
    report_path: Path,
    next_request_path: Path,
    request_path: Path,
) -> dict[str, Any]:
    root = root.resolve()
    source_before = _preflight(root)
    _derive_results(root)
    if not request_path.is_file():
        raise SupervisorPackageError(f"Step 09C request missing: {request_path}")

    git_revision = _git_revision(root)
    documents = {
        "CURRENT_EVIDENCE_INVENTORY.md": _inventory(),
        "RQ2_KEY_RESULTS_TABLE.md": _key_results(),
        "CONTRIBUTION_STATEMENT.md": _contribution(),
        "CURRENT_LIMITATIONS.md": _limitations(),
        "CLAIM_EVIDENCE_MATRIX.md": _claim_matrix(),
        "SUPERVISOR_RESEARCH_SUMMARY.md": _summary(),
        "SUPERVISOR_DECISION_SHEET.md": _decision_sheet(),
        "REMAINING_WORK_CHECKLIST.md": _remaining_work(),
        "RQ2_REPRESENTATIVE_CASES.md": _representative_cases(root),
    }
    for name, text in documents.items():
        _write_text(supervisor_dir / name, text)
    _write_text(closure_path, _closure())
    _write_text(next_request_path, _next_request())

    distribution = supervisor_dir / "distribution"
    distribution.mkdir(parents=True, exist_ok=True)
    for stale in distribution.iterdir():
        if stale.is_dir():
            raise SupervisorPackageError(f"unexpected directory in distribution: {stale}")
        if stale.name not in set(DISTRIBUTION_FILES) | {"RQ2_SUPERVISOR_REVIEW_PACKAGE.zip"}:
            stale.unlink()
    for name in DISTRIBUTION_FILES:
        source = closure_path if name == "RQ2_COMPUTATIONAL_CLOSURE.md" else supervisor_dir / name
        shutil.copyfile(source, distribution / name)

    forbidden_names = ("blinding", "expert_rating", "expert_return", "personal")
    if any(any(token in name.lower() for token in forbidden_names) for name in DISTRIBUTION_FILES):
        raise SupervisorPackageError("distribution file list includes forbidden expert/private material")
    zip_path = _write_deterministic_zip(distribution)
    with zipfile.ZipFile(zip_path) as archive:
        if set(archive.namelist()) != set(DISTRIBUTION_FILES):
            raise SupervisorPackageError("supervisor ZIP member contract failed")

    source_after = {relative: sha256_file(root / relative) for relative in source_before}
    changed = [path for path in source_before if source_before[path] != source_after[path]]
    if changed:
        raise SupervisorPackageError(f"frozen source changed during Step 09C: {changed}")

    included_hashes = {
        name: sha256_file(distribution / name) for name in sorted(DISTRIBUTION_FILES)
    }
    manifest: dict[str, Any] = {
        "package_version": PACKAGE_VERSION,
        "package_date": PACKAGE_DATE,
        "status": "WAITING_HUMAN",
        "git_revision": git_revision,
        "claim_boundary_version": CLAIM_BOUNDARY_VERSION,
        "request": {"path": str(request_path), "sha256": sha256_file(request_path)},
        "implementation": {
            "generator": {
                "path": "research_plan/final_experiments/rq2_supervisor_package.py",
                "sha256": sha256_file(Path(__file__)),
            },
            "contract_test": {
                "path": "research_plan/final_experiments/test_rq2_supervisor_package.py",
                "sha256": sha256_file(
                    root / "research_plan/final_experiments/test_rq2_supervisor_package.py"
                ),
            },
        },
        "upstream_freeze_references": {
            "rq1_protocol_freeze": source_before["final_research/rq1/RQ1_PROTOCOL_FREEZE.md"],
            "rq1_closure": source_before["final_research/rq1/RQ1_CLOSURE.md"],
            "rq2_instrument": source_before[
                "final_research/rq2/adjudicated/historical_pack_1_adjudicated.json"
            ],
            "rq2_graph": source_before[
                "final_research/rq2/adjudicated/knowledge_graph_adjudicated.json"
            ],
            "rq2_selected_cases": source_before[
                "final_research/rq2_synthetic_v2/execution/SELECTED_CASES_FREEZE.json"
            ],
            "step08s_manifest": source_before[
                "final_research/rq2_synthetic_v2/expert_review/EXPERT_PACKAGE_MANIFEST.json"
            ],
        },
        "source_artifact_hashes_before": source_before,
        "source_artifact_hashes_after": source_after,
        "source_artifacts_unchanged": not changed,
        "included_hashes": included_hashes,
        "distribution_zip": {
            "path": zip_path.relative_to(supervisor_dir).as_posix(),
            "sha256": sha256_file(zip_path),
            "member_count": len(DISTRIBUTION_FILES),
        },
        "rq1_status": "CLOSED_IMMUTABLE",
        "rq2_computational_evidence_status": "PRELIMINARY_CLOSED",
        "expert_package_status": "READY",
        "expert_evidence_status": "NOT_USED",
        "formal_expert_validation_status": "PENDING_SUPERVISOR_DECISION",
        "authentic_learner_evidence_status": "NOT_AVAILABLE_CURRENTLY",
        "authentic_learner_extension_status": "PENDING_SUPERVISOR_DECISION",
        "rq2_fully_closed": False,
        "final_manuscript_integration_authorized": False,
        "human_verify_required": True,
    }
    _write_json(supervisor_dir / "SUPERVISOR_PACKAGE_MANIFEST.json", manifest)
    _write_text(report_path, _report(manifest["distribution_zip"]["sha256"], source_before, git_revision))
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument(
        "--request",
        type=Path,
        default=Path(
            "artifacts/local"
            "STEP_09C_RQ2_COMPUTATIONAL_CLOSURE_AND_SUPERVISOR_PACKAGE_CODEX_REQUEST.md"
        ),
    )
    args = parser.parse_args()
    root = args.root.resolve()
    manifest = build_supervisor_package(
        root=root,
        supervisor_dir=root / "final_research/supervisor_review",
        closure_path=root / "final_research/rq2_synthetic_v2/RQ2_COMPUTATIONAL_CLOSURE.md",
        report_path=root / "STEP_09C_RQ2_COMPUTATIONAL_CLOSURE_AND_SUPERVISOR_PACKAGE_REPORT.md",
        next_request_path=root / "NEXT_REQUEST_DRAFT.md",
        request_path=args.request,
    )
    print(
        json.dumps(
            {
                "status": manifest["status"],
                "source_artifacts_unchanged": manifest["source_artifacts_unchanged"],
                "rq2_computational_evidence_status": manifest[
                    "rq2_computational_evidence_status"
                ],
                "expert_evidence_status": manifest["expert_evidence_status"],
                "zip": manifest["distribution_zip"],
            },
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
