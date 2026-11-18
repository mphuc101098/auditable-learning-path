"""Run the clean three-case C* graph ablation and close the case experiment."""

from __future__ import annotations

import argparse
import csv
import json
import os
import shutil
import zipfile
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence

from research_plan.final_experiments.rq2_step11g import (
    FrozenInputs,
    _read_json,
    _replace_marked_section,
    _write_csv,
    _write_json,
    _write_text,
    detect_external_access,
    load_frozen_inputs,
    load_local_env,
    sha256_file,
    sha256_value,
    validate_gemini_output,
)
from research_plan.final_experiments.rq2_step11h import (
    SPECIAL_CASES,
    _call_with_exact_retry,
    _option_artifact_is_reusable,
    _provider_record,
    build_structured_case,
    compare_paths,
)
from research_plan.final_experiments.rq2_step11i import (
    OPTION_D_MAX_OUTPUT_TOKENS,
    _abc_path,
    _diagnosed_non_strong,
    _explanation,
    _explanation_audit,
    _path,
    _support_counts,
    _support_rows,
    build_option_d_input,
    snapshot_existing_abc,
)


SOURCE_REQUEST = Path(
    "artifacts/local"
    "STEP_11J_CLEAN_GRAPH_ABLATION_AND_CASE_EXPERIMENT_CLOSURE_CODEX_REQUEST.md"
)
OUTPUT_SCHEMA_VERSION = "step11j-cstar-v1"


class Step11JError(ValueError):
    """Raised when the clean graph-ablation contract is violated."""


def _d_dir(root: Path) -> Path:
    return root / "final_research/llm_baseline/four_option_case_execution"


def _d_path(root: Path, case_id: str) -> Path:
    return _d_dir(root) / f"{case_id}_option_D_gemini_raw_only.json"


def recover_frozen_d_contract(root: Path) -> dict[str, Any]:
    """Recover and verify the exact materialized D contract."""

    directory = _d_dir(root)
    config = _read_json(directory / "STEP11I_FROZEN_CONFIG.json")
    prompt = (directory / "OPTION_D_FROZEN_G0_PROMPT.md").read_text(encoding="utf-8")
    schema = _read_json(directory / "OPTION_D_RESPONSE_SCHEMA.json")
    if sha256_value(prompt) != config.get("prompt_sha256"):
        raise Step11JError("materialized D prompt hash mismatch")
    if sha256_value(schema) != config.get("response_schema_sha256"):
        raise Step11JError("materialized D response-schema hash mismatch")
    required = {
        "model": config.get("model"),
        "base_url": config.get("base_url"),
        "temperature": config.get("temperature"),
        "top_p": config.get("top_p"),
        "max_output_tokens": config.get("max_output_tokens"),
    }
    if required != {
        "model": "gemini-3.5-flash",
        "base_url": "https://api.shopaikey.com",
        "temperature": 0.0,
        "top_p": 1.0,
        "max_output_tokens": OPTION_D_MAX_OUTPUT_TOKENS,
    }:
        raise Step11JError(f"unexpected frozen D model configuration: {required}")
    return {
        **required,
        "prompt": prompt,
        "prompt_sha256": config["prompt_sha256"],
        "response_schema": schema,
        "response_schema_sha256": config["response_schema_sha256"],
        "payload_schema": config["option_d_frozen_input_schema"],
        "config_sha256": sha256_file(directory / "STEP11I_FROZEN_CONFIG.json"),
    }


def build_cstar_input(inputs: FrozenInputs, learner_id: str) -> dict[str, Any]:
    """Clone the exact D payload and append only the frozen hard graph."""

    payload = json.loads(json.dumps(build_option_d_input(inputs, learner_id)))
    payload["graph"] = {
        "semantics": "hard prerequisite edges only; supports excluded",
        "hard_prerequisite_edges": [
            {"from": source, "to": target} for source, target in sorted(inputs.hard_edges)
        ],
    }
    without_graph = dict(payload)
    without_graph.pop("graph")
    if without_graph != build_option_d_input(inputs, learner_id):
        raise Step11JError("C* differs from D beyond the graph field")
    serialized = json.dumps(without_graph, sort_keys=True).lower()
    forbidden = ("mastery", "weak_concepts", "root_gaps", "p_path", "priority", "pds", "bkt")
    leaked = [value for value in forbidden if value in serialized]
    if leaked:
        raise Step11JError(f"C* structured-decision leakage: {leaked}")
    return payload


def snapshot_frozen_abcd(root: Path) -> dict[str, str]:
    snapshot = snapshot_existing_abc(root)
    for case_id in SPECIAL_CASES:
        path = _d_path(root, case_id)
        if not path.is_file():
            raise Step11JError(f"missing frozen D artifact: {case_id}")
        snapshot[f"{case_id}_option_D"] = sha256_file(path)
    return snapshot


def _violation_rate(count: int, pairs: int) -> float:
    return count / pairs if pairs else 0.0


def _graph_verdict(metrics: Mapping[str, Any]) -> str:
    cstar_bad = int(metrics["cstar_hard_prerequisite_violation_count"]) + int(
        metrics.get("cstar_unsupported_concept_count", 0)
    )
    d_bad = int(metrics["d_hard_prerequisite_violation_count"]) + int(
        metrics.get("d_unsupported_concept_count", 0)
    )
    if cstar_bad < d_bad:
        return "GRAPH_HELPED_DIRECT_GEMINI"
    if cstar_bad > d_bad:
        return "GRAPH_HURT_DIRECT_GEMINI"
    changed = (
        float(metrics["path_membership_jaccard"]) < 1.0
        or int(metrics["path_order_difference_count"]) > 0
        or int(metrics["cstar_path_length"]) != int(metrics["d_path_length"])
    )
    return "MIXED_GRAPH_EFFECT" if changed else "NO_CLEAR_GRAPH_EFFECT"


def compare_cstar_and_d(
    *,
    cstar_output: Mapping[str, Any],
    d_output: Mapping[str, Any],
    hard_edges: Iterable[tuple[str, str]],
    valid_concept_ids: Iterable[str] | None = None,
) -> dict[str, Any]:
    frozen_edges = tuple(hard_edges)
    cstar_path = _path(cstar_output)
    d_path = _path(d_output)
    comparison = compare_paths(
        structured_path=cstar_path,
        direct_path=d_path,
        hard_edges=frozen_edges,
    )
    cstar_diagnosed = _diagnosed_non_strong(cstar_output)
    d_diagnosed = _diagnosed_non_strong(d_output)
    valid = set(str(value) for value in valid_concept_ids) if valid_concept_ids else set(cstar_path + d_path)
    metrics = {
        "diagnosis_overlap_count": len(cstar_diagnosed & d_diagnosed),
        "diagnosis_overlap": sorted(cstar_diagnosed & d_diagnosed),
        "cstar_only_diagnosed_concepts": sorted(cstar_diagnosed - d_diagnosed),
        "d_only_diagnosed_concepts": sorted(d_diagnosed - cstar_diagnosed),
        "cstar_path_length": len(cstar_path),
        "d_path_length": len(d_path),
        "path_length_difference_cstar_minus_d": len(cstar_path) - len(d_path),
        "path_membership_overlap_count": comparison["membership_overlap_count"],
        "path_membership_jaccard": comparison["membership_jaccard"],
        "cstar_additions_relative_to_d": sorted(set(cstar_path) - set(d_path)),
        "cstar_removals_relative_to_d": sorted(set(d_path) - set(cstar_path)),
        "path_order_difference_count": comparison["path_order_difference_count"],
        "shared_pair_count": comparison["shared_pair_count"],
        "cstar_hard_prerequisite_violation_count": comparison[
            "structured_hard_prerequisite_violation_count"
        ],
        "d_hard_prerequisite_violation_count": comparison[
            "hard_prerequisite_violation_count"
        ],
        "cstar_hard_pair_count": comparison["structured_hard_pair_count"],
        "d_hard_pair_count": comparison["hard_pair_count"],
        "cstar_invalid_concept_count": sum(value not in valid for value in cstar_path),
        "d_invalid_concept_count": sum(value not in valid for value in d_path),
        "cstar_duplicate_concept_count": len(cstar_path) - len(set(cstar_path)),
        "d_duplicate_concept_count": len(d_path) - len(set(d_path)),
    }
    metrics["cstar_hard_prerequisite_violation_rate"] = _violation_rate(
        metrics["cstar_hard_prerequisite_violation_count"], metrics["cstar_hard_pair_count"]
    )
    metrics["d_hard_prerequisite_violation_rate"] = _violation_rate(
        metrics["d_hard_prerequisite_violation_count"], metrics["d_hard_pair_count"]
    )
    metrics["graph_effect_verdict"] = _graph_verdict(metrics)
    return metrics


def _case_specific_answers(case_id: str, metrics: Mapping[str, Any]) -> str:
    if case_id == "SYN2-041":
        return (
            f"C* returned {metrics['cstar_path_length']} concepts versus D's "
            f"{metrics['d_path_length']}; C* minus D length="
            f"{metrics['path_length_difference_cstar_minus_d']:+d}. Membership "
            f"Jaccard={metrics['path_membership_jaccard']:.3f}, ordering differences="
            f"{metrics['path_order_difference_count']}, and C*/D hard violations="
            f"{metrics['cstar_hard_prerequisite_violation_count']}/"
            f"{metrics['d_hard_prerequisite_violation_count']}. The direct methods may "
            "still recommend broad review despite the structured threshold producing no path."
        )
    if case_id == "SYN2-005":
        return (
            f"C*/D paths contain {metrics['cstar_path_length']}/"
            f"{metrics['d_path_length']} concepts. C* additions relative to D are "
            f"{', '.join(metrics['cstar_additions_relative_to_d']) or 'none'}; removals are "
            f"{', '.join(metrics['cstar_removals_relative_to_d']) or 'none'}. C*/D hard "
            f"violations={metrics['cstar_hard_prerequisite_violation_count']}/"
            f"{metrics['d_hard_prerequisite_violation_count']}."
        )
    return (
        f"C*/D paths contain {metrics['cstar_path_length']}/"
        f"{metrics['d_path_length']} concepts with membership Jaccard "
        f"{metrics['path_membership_jaccard']:.3f}. C*/D hard violations="
        f"{metrics['cstar_hard_prerequisite_violation_count']}/"
        f"{metrics['d_hard_prerequisite_violation_count']}; a null effect is retained as valid."
    )


def _case_section(result: Mapping[str, Any]) -> str:
    case = result["case"]
    a, b, cstar, d = (result[key] for key in ("A", "B", "Cstar", "D"))
    metrics = result["metrics"]
    return f"""## {case['learner_id']}

- Evidence: {case['correct_count']}/{case['scoring_evidence_count']} correct
- Structured weak concepts: {', '.join(case['weak_concepts']) or 'none'}
- Structured P path: {' -> '.join(case['p_path']) or '[]'}

### A - BKT decides, Template explains

- Path: {' -> '.join(_path(a)) or '[]'}
- Explanation: "{_explanation(a)}"

### B - BKT decides, Gemini explains

- Path: {' -> '.join(_path(b)) or '[]'}
- Explanation: "{_explanation(b)}"

### C* - Gemini decides with Graph

- Path: {' -> '.join(_path(cstar)) or '[]'}
- Explanation: "{_explanation(cstar)}"

### D - Gemini decides without Graph

- Path: {' -> '.join(_path(d)) or '[]'}
- Explanation: "{_explanation(d)}"

### Clean C* vs D

- Diagnosis overlap: {metrics['diagnosis_overlap_count']}
- Path Jaccard: {metrics['path_membership_jaccard']:.3f}
- C* additions/removals: {', '.join(metrics['cstar_additions_relative_to_d']) or 'none'} / {', '.join(metrics['cstar_removals_relative_to_d']) or 'none'}
- Ordering differences: {metrics['path_order_difference_count']}
- C*/D hard violation count: {metrics['cstar_hard_prerequisite_violation_count']}/{metrics['d_hard_prerequisite_violation_count']}
- C*/D hard violation rate: {metrics['cstar_hard_prerequisite_violation_rate']:.3f}/{metrics['d_hard_prerequisite_violation_rate']:.3f}
- C*/D unsupported concepts: {metrics['cstar_unsupported_concept_count']}/{metrics['d_unsupported_concept_count']}
- C*/D explanation characters: {result['audits']['Cstar']['explanation_character_count']}/{result['audits']['D']['explanation_character_count']}
- Verdict: `{metrics['graph_effect_verdict']}`

{_case_specific_answers(str(case['learner_id']), metrics)}
"""


def _why_not_just_gemini() -> str:
    return """## If an LLM can already generate a plausible learning path, what does the structured framework add?

The three cases show that a direct LLM can inspect assessment evidence, form a
qualitative diagnosis, propose a path, and write a natural explanation. That does
not make Knowledge Tracing redundant. The systems expose different artifacts and
controls:

- **Explicit learner state:** LLM diagnosis is a semantic judgment from evidence.
  KT state is an estimated numerical model state per concept that can be stored,
  updated, thresholded, compared, and audited. It is not "true mastery."
- **Sequential update semantics:** KT defines response -> state update -> diagnosis
  -> path. The current WebDev case study is post-assessment, so this is a framework
  capability, not longitudinal-effectiveness evidence from this experiment.
- **Explicit policy:** mastery threshold, weak-set rule, hard edges, Priority and
  stable tie-breaking remain visible and inspectable.
- **Traceability:** the structured chain is response -> mapping -> estimated
  mastery -> weak decision -> graph relation -> Priority/order -> path. Direct
  Gemini can cite evidence, but hidden reasoning is neither requested nor treated
  as an equivalent machine trace.
- **Controllability:** educators can change thresholds, hard edges, expansion and
  ordering policy explicitly instead of relying on an implicit model policy.
- **Reproducibility and drift:** frozen structured logic is deterministic. Direct
  outputs remain dependent on model, provider, prompt and decoding; this study did
  not run repeated-generation stability tests.
- **Where Gemini helps:** natural explanations, flexible synthesis, domain prior
  knowledge, plausible curriculum ordering, and useful review expansion beyond a
  deliberately conservative weak-set policy.

| Question | Direct Gemini | Structured BKT + Graph + Priority |
| --- | --- | --- |
| Can inspect quiz evidence and propose a path? | Yes, shown in cases | Yes |
| Explicit numerical learner state? | Not inherently | Yes |
| Formal sequential state update? | Not inherently | Yes |
| Explicit prerequisite policy? | Only if supplied/encoded | Yes |
| Deterministic same-input decision? | Not guaranteed | Yes |
| Machine trace from state to path? | Partial via explicit citations | Yes |
| Natural explanation? | Strong | Template weak; constrained Gemini strong |
| Flexible prerequisite/review expansion? | Strong | Canonical P intentionally controlled |
| Easy to audit/change recommendation policy? | Harder | Strong |
| Learning effectiveness proven here? | No | No |
"""


def _update_protocol_csv(path: Path) -> None:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        rows = [dict(row) for row in reader]
        fields = list(reader.fieldnames or [])
    row = {
        "RQ": "RQ2-CASE-CLOSURE",
        "Research question": "What do graph context and structured learner-state policy add beyond direct LLM path generation?",
        "Dataset": "Three preselected synthetic-v2 WebDev cases",
        "Dataset role": "Controlled case demonstration and clean C* versus D graph ablation",
        "Preprocessing": "Frozen 148-item evidence; same D payload/prompt/config; C* adds only frozen hard graph",
        "Experimental unit": "One preselected synthetic learner profile",
        "Split/design": "Same three cases; exactly one C* generation per case; descriptive only",
        "Input": "D full raw evidence contract; C* differs only by graph data",
        "Output": "Schema-validated diagnosis, path, explanation and post-hoc structural audit",
        "Baselines": "A structured template; B constrained Gemini; D direct raw-only",
        "Proposed method": "C* direct Gemini with clean graph addition",
        "Primary metrics": "Hard violations; path overlap; order; evidence and graph support",
        "Secondary metrics": "Path length; diagnosis overlap; explanation length/focus",
        "Statistical analysis": "Three-case descriptive comparison; no population inference",
        "Sensitivity": "No prompt tuning or extra cases",
        "Expert evaluation": "Not used; human artifact verification required",
        "Allowed claim": "Case-level structural and traceability observations",
        "Forbidden claim": "Pedagogical superiority; learning gain; replacement of KT; population effect",
        "Current status": "CLOSED",
    }
    rows = [existing for existing in rows if existing.get("RQ") != row["RQ"]] + [row]
    _write_csv(path, rows, fields)


def _write_reports(
    root: Path,
    *,
    results: Mapping[str, Mapping[str, Any]],
    contract: Mapping[str, Any],
) -> dict[str, Path]:
    llm = root / "final_research/llm_baseline"
    sections = [_case_section(results[case_id]) for case_id in SPECIAL_CASES]
    recorded_provider_attempts = sum(
        int(results[case_id]["Cstar"]["provenance"]["attempt_count"])
        for case_id in SPECIAL_CASES
    )
    recorded_exact_retries = recorded_provider_attempts - len(SPECIAL_CASES)
    examples = llm / "THREE_SPECIAL_CASES_FOUR_OPTIONS_FULL_EXAMPLES.md"
    _write_text(
        examples,
        """# Three Special Cases - Closed Four-Option Examples

A uses structured P plus a template. B preserves P and changes only wording.
C* uses the exact D prompt/evidence/config plus the frozen hard graph. D uses the
same contract without graph. Historical Step 11H C remains immutable but is not
the clean graph-ablation condition.

"""
        + "\n\n".join(sections)
        + "\n\n`PEDAGOGICAL_SUPERIORITY = NOT ESTABLISHED`.\n",
    )

    rows: list[dict[str, Any]] = []
    for case_id in SPECIAL_CASES:
        metrics = dict(results[case_id]["metrics"])
        for field in (
            "diagnosis_overlap",
            "cstar_only_diagnosed_concepts",
            "d_only_diagnosed_concepts",
            "cstar_additions_relative_to_d",
            "cstar_removals_relative_to_d",
        ):
            metrics[field] = "|".join(metrics[field])
        rows.append({"learner_id": case_id, **metrics})
    metrics_csv = llm / "CSTAR_VS_D_CLEAN_GRAPH_ABLATION.csv"
    _write_csv(metrics_csv, rows, tuple(rows[0]))

    ablation = llm / "CSTAR_VS_D_CLEAN_GRAPH_ABLATION.md"
    _write_text(
        ablation,
        """# C* vs D Clean Graph Ablation

C* and D use the same preselected learner, evidence order and representation,
prompt text, model, decoding parameters and response schema. The only input-data
difference is the frozen hard prerequisite graph appended to C*. The unchanged
D prompt states that graph_support remains empty, so graph influence is evaluated
through output membership/order and post-hoc graph checks rather than citations.

"""
        + "\n\n".join(
            f"- {case_id}: C*/D length={results[case_id]['metrics']['cstar_path_length']}/"
            f"{results[case_id]['metrics']['d_path_length']}, Jaccard="
            f"{results[case_id]['metrics']['path_membership_jaccard']:.3f}, hard violations="
            f"{results[case_id]['metrics']['cstar_hard_prerequisite_violation_count']}/"
            f"{results[case_id]['metrics']['d_hard_prerequisite_violation_count']}, verdict="
            f"`{results[case_id]['metrics']['graph_effect_verdict']}`."
            for case_id in SPECIAL_CASES
        )
        + "\n\nThis is a three-case descriptive ablation, not population evidence.\n",
    )

    why = _why_not_just_gemini()
    closure = llm / "FOUR_OPTION_CASE_EXPERIMENT_CLOSURE.md"
    _write_text(
        closure,
        f"""# Four-Option Case Experiment Closure

## 1. Why this experiment exists

Test what an LLM can already do from quiz evidence and what explicit learner
state, graph constraints, deterministic policy and traceability still add.

## 2. The four options

A: BKT decides/template explains. B: BKT decides/Gemini explains. C*: Gemini
decides with graph. . Gemini decides without graph.

## 3. Why C* was required

Historical C and D differed in prompt and evidence representation. C* recovers
the exact D contract and adds only graph data; historical C remains unchanged.

## 4. Case SYN2-041

{sections[0]}

## 5. Case SYN2-005

{sections[1]}

## 6. Case SYN2-095

{sections[2]}

## 7. Clean C* vs D graph ablation

See `CSTAR_VS_D_CLEAN_GRAPH_ABLATION.md` and `.csv`.

## 8. What Gemini already solves

The direct conditions produce schema-valid diagnosis, paths, evidence citations
and natural explanations for the three bounded cases.

## 9. What BKT/Graph/P still adds

{why}

## 10. What constrained Gemini adds

B improves language while preserving the exact deterministic A/P decision.

## 11. Strengths and weaknesses

A is traceable but formulaic; B separates decision from communication; C* tests
explicit graph context without KT; D tests model prior plus evidence. None is a
preselected pedagogical winner.

## 12. Claim boundary

No learning gain, causal effectiveness, population effect, or pedagogical
superiority is established. Mastery values are estimates, not true mastery.

## 13. Experiment closure

`FOUR-OPTION CASE EXPERIMENT = CLOSED`. No 100-profile Gemini run, prompt tuning,
new case selection, model comparison or formal expert rating was started.
""",
    )

    report = root / "STEP_11J_CLEAN_GRAPH_ABLATION_AND_CASE_EXPERIMENT_CLOSURE_REPORT.md"
    _write_text(
        report,
        f"""# Step 11J - Clean Graph Ablation and Case Experiment Closure

## 1. Status
`PASS_CSTAR_3_CASES_EXPERIMENT_CLOSED`

## 2. Requested Task
Run exactly three C* calls, compare cleanly with D, close the case experiment.

## 3. Frozen D Contract Recovered
Prompt `{contract['prompt_sha256']}`, schema `{contract['response_schema_sha256']}`,
model `{contract['model']}`, temperature 0, top-p 1, max tokens 32768.

## 4. C* Construction
Each C* payload equals the verified D payload plus only the frozen hard graph.
Prompt wording and all generation settings are unchanged; no coaching was added.

## 5. C* Execution Completion
All three outputs passed the frozen schema. The frozen artifacts record exactly
3 primary calls and {recorded_exact_retries} exact retry. Historical A/B/C/D SHA
values are unchanged; later report/package rebuilds make no provider calls.

## 6. SYN2-041 C* vs D
{sections[0]}

## 7. SYN2-005 C* vs D
{sections[1]}

## 8. SYN2-095 C* vs D
{sections[2]}

## 9. Clean Graph Effect Summary
See `final_research/llm_baseline/CSTAR_VS_D_CLEAN_GRAPH_ABLATION.md`.

## 10. What Gemini Already Solves
Direct Gemini produced diagnosis, paths and explanations from evidence in all three cases.

## 11. What BKT Adds
An explicit estimated numerical learner state and defined update semantics; this
post-assessment study does not establish longitudinal effectiveness.

## 12. What Graph Adds
Observed case-level membership/order effects are reported without universal claims.

## 13. What Priority Adds
An inspectable deterministic ordering policy and stable tie-breaking.

## 14. What Constrained Gemini Adds
Natural wording without changing the structured decision.

## 15. Why Not Just Gemini?
{why}

## 16. Four-Option Strengths / Weaknesses
See the closure artifact; no winner is preselected.

## 17. Claim Boundary
`PEDAGOGICAL_SUPERIORITY = NOT ESTABLISHED`.

## 18. Supervisor Report Integration
Summary, claim matrix and protocol tables are updated for the closed case experiment.

## 19. Experiment Closure
`FOUR-OPTION CASE EXPERIMENT = CLOSED`; 100-profile benchmark not run or required.

## 20. Human Verify Required
YES.

## 21. Final Gate
C* CALLS COMPLETE: YES
C* RECEIVED BKT/P: NO
C* MINUS D INPUT DIFFERENCE: GRAPH ONLY
A/B/HISTORICAL-C/D PRESERVED: YES
FULL 100-PROFILE RUN: NO
PEDAGOGICAL SUPERIORITY: NOT ESTABLISHED
HUMAN VERIFY REQUIRED: YES
""",
    )

    supervisor = root / "final_research/supervisor_review"
    _replace_marked_section(
        supervisor / "SUPERVISOR_CASE_ORIENTED_SUMMARY.md",
        "STEP11J",
        """## Closed Four-Option Case Experiment

A means BKT decides and Template explains; B means BKT decides and Gemini
explains; C* means Gemini decides with Graph; D means Gemini decides without
Graph. The purpose is not to show one method always wins. These cases ask what
direct LLM reasoning already provides and what explicit learner-state estimation,
graph constraints, decision policy, reproducibility and traceability contribute.

"""
        + "\n\n".join(sections)
        + "\n\n"
        + why,
    )
    _replace_marked_section(
        supervisor / "CLAIM_EVIDENCE_MATRIX.md",
        "STEP11J",
        """## Step 11J Closed Case-Experiment Claims

| Claim | Evidence | Status | Boundary |
| --- | --- | --- | --- |
| Direct Gemini can produce diagnosis/path from raw quiz evidence. | Three D outputs | CASE_LEVEL_OBSERVED | No population or effectiveness inference. |
| C* vs D isolates graph as the only input-data difference. | Frozen prompt/config and payload-diff hashes | CLEAN_3_CASE_ABLATION | One generation per case; descriptive only. |
| Structured P exposes an estimated state and machine trace. | Frozen learner states and P traces | CONFIRMED_ARTIFACT_PROPERTY | Mastery is estimated, not truth. |
| Constrained Gemini changes wording without changing P. | B validators and hashes | CONFIRMED | Language layer only. |
| Graph always improves direct Gemini. | Three cases | NOT_SUPPORTED | Null and negative effects must be retained. |
| Either method is pedagogically superior. | No learning outcome or expert comparison | NOT_ESTABLISHED | Claim prohibited. |
""",
    )
    _replace_marked_section(
        supervisor / "FINAL_EXPERIMENTAL_PROTOCOL_TABLE.md",
        "STEP11J",
        """## Closed Three-Case LLM Demonstration

| Field | Contract |
| --- | --- |
| Cases | SYN2-041; SYN2-005; SYN2-095 |
| Clean ablation | D exact contract versus C* exact contract plus hard graph only |
| Calls | Exactly three new C* primary calls; exact failure retries only |
| 100-profile benchmark | NOT RUN / NOT REQUIRED FOR CURRENT SUPERVISOR PACKAGE |
| Formal expert pedagogical comparison | NOT USED |
| Allowed claim | Case-level structural, evidence, policy and traceability observations |
| Forbidden claim | Pedagogical superiority; learning gain; population effect; KT replacement |
| Status | CLOSED |
""",
    )
    protocol_csv = supervisor / "final_experimental_protocol_table.csv"
    _update_protocol_csv(protocol_csv)
    _replace_marked_section(
        root / "PIPELINE_PROGRESS.md",
        "STEP11J",
        """## Step 11J Clean Graph Ablation and Closure

COMPLETE. Exactly three C* outputs were generated for the preselected cases by
adding only the frozen hard graph to the exact D contract. Historical A/B/C/D
hashes remain unchanged. The clean C* versus D comparison and V6 supervisor
package are materialized. The four-option case experiment is CLOSED. The
100-profile Gemini benchmark was not run and formal expert comparison was not
used. `PEDAGOGICAL_SUPERIORITY = NOT ESTABLISHED`. Human verification required.
""",
    )
    next_request = root / "NEXT_REQUEST_DRAFT.md"
    _write_text(
        next_request,
        """# STEP 12G - Process Actual Supervisor Feedback on Closed Case Experiment

Status: `DRAFT_ONLY_NOT_AUTHORIZED`.

Process only actual supervisor feedback on the closed four-option case experiment.
Do not reopen cases, tune prompts, run the 100-profile benchmark, compare another
model or begin expert rating without explicit authorization.

HUMAN VERIFY REQUIRED: YES
STEP 12G AUTHORIZED: NO
""",
    )
    return {
        "report": report,
        "closure": closure,
        "examples": examples,
        "ablation_md": ablation,
        "ablation_csv": metrics_csv,
        "supervisor_summary": supervisor / "SUPERVISOR_CASE_ORIENTED_SUMMARY.md",
        "claim_matrix": supervisor / "CLAIM_EVIDENCE_MATRIX.md",
        "protocol_md": supervisor / "FINAL_EXPERIMENTAL_PROTOCOL_TABLE.md",
        "protocol_csv": protocol_csv,
        "pipeline": root / "PIPELINE_PROGRESS.md",
        "next_request": next_request,
    }


def _build_package(
    root: Path,
    *,
    reports: Mapping[str, Path],
    execution_dir: Path,
) -> dict[str, Any]:
    distribution = root / "final_research/supervisor_review/distribution_v6_case_closure"
    stage = distribution / "files"
    if stage.exists():
        shutil.rmtree(stage)
    stage.mkdir(parents=True)
    sources: dict[str, Path] = {
        f"main/{path.name}": path for path in reports.values()
    }
    for name in (
        "CSTAR_EXECUTION_MANIFEST.json",
        "STEP11J_FROZEN_CONFIG.json",
        "CSTAR_EXACT_D_PROMPT.md",
        "CSTAR_RESPONSE_SCHEMA.json",
    ):
        sources[f"appendix/contracts/{name}"] = execution_dir / name
    for case_id in SPECIAL_CASES:
        sources[f"appendix/cstar/{case_id}_option_Cstar_same_prompt_plus_graph.json"] = (
            execution_dir / f"{case_id}_option_Cstar_same_prompt_plus_graph.json"
        )
        sources[f"appendix/d/{_d_path(root, case_id).name}"] = _d_path(root, case_id)
        for option in ("A", "B", "C"):
            source = _abc_path(root, case_id, option)
            sources[f"appendix/historical_abc/{source.name}"] = source
    for name, source in sources.items():
        if not source.is_file():
            raise Step11JError(f"package source missing: {source}")
        target = stage / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
    zip_path = distribution / "RQ2_SUPERVISOR_CASE_EXPERIMENT_CLOSURE_PACKAGE.zip"
    if zip_path.exists():
        zip_path.unlink()
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name in sorted(sources):
            info = zipfile.ZipInfo(name, date_time=(2026, 9, 2, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            archive.writestr(info, (stage / name).read_bytes())
    return {
        "path": str(zip_path),
        "sha256": sha256_file(zip_path),
        "file_count": len(sources),
        "files": sorted(sources),
    }


def execute_step11j(root: Path) -> dict[str, Any]:
    resolved = root.resolve()
    inputs = load_frozen_inputs(resolved)
    contract = recover_frozen_d_contract(resolved)
    frozen_before = snapshot_frozen_abcd(resolved)
    access = detect_external_access()
    if access["status"] != "READY_FOR_SCHEMA_DRY_RUN":
        raise Step11JError(f"BLOCKED_EXTERNAL_MODEL_ACCESS: {access['reasons']}")
    if access["model"] != contract["model"] or access["base_url"] != contract["base_url"]:
        raise Step11JError("current provider/model differs from the exact frozen D contract")
    key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY") or ""
    execution_dir = resolved / "final_research/llm_baseline/clean_graph_ablation"
    execution_dir.mkdir(parents=True, exist_ok=True)
    _write_text(execution_dir / "CSTAR_EXACT_D_PROMPT.md", str(contract["prompt"]))
    _write_json(execution_dir / "CSTAR_RESPONSE_SCHEMA.json", contract["response_schema"])

    case_contracts: dict[str, dict[str, str]] = {}
    for case_id in SPECIAL_CASES:
        d_input = build_option_d_input(inputs, case_id)
        d_artifact = _read_json(_d_path(resolved, case_id))
        d_input_sha = sha256_value(d_input)
        if d_artifact["provenance"]["input_sha256"] != d_input_sha:
            raise Step11JError(f"reconstructed D payload hash mismatch: {case_id}")
        cstar_input = build_cstar_input(inputs, case_id)
        stripped = dict(cstar_input)
        graph = stripped.pop("graph")
        if stripped != d_input:
            raise Step11JError(f"C* has a non-graph payload difference: {case_id}")
        case_contracts[case_id] = {
            "d_input_sha256": d_input_sha,
            "cstar_input_sha256": sha256_value(cstar_input),
            "added_graph_sha256": sha256_value(graph),
            "non_graph_payload_sha256": sha256_value(stripped),
        }
    config = {
        "schema_version": "step11j-config-v1",
        "status": "FROZEN_BEFORE_CSTAR_CALLS",
        "cases": list(SPECIAL_CASES),
        "expected_primary_calls": 3,
        "maximum_exact_retries_per_call": 1,
        "model": contract["model"],
        "base_url": contract["base_url"],
        "temperature": contract["temperature"],
        "top_p": contract["top_p"],
        "max_output_tokens": contract["max_output_tokens"],
        "prompt_sha256": contract["prompt_sha256"],
        "response_schema_sha256": contract["response_schema_sha256"],
        "d_config_sha256": contract["config_sha256"],
        "case_contracts": case_contracts,
        "only_intended_input_difference": "frozen_hard_prerequisite_graph",
        "prompt_retuned": False,
        "bkt_or_p_in_input": False,
        "historical_abcd_sha256_before": frozen_before,
        "orchestrator_sha256": sha256_file(Path(__file__)),
        "source_request_sha256": sha256_file(SOURCE_REQUEST)
        if SOURCE_REQUEST.is_file()
        else "SOURCE_REQUEST_NOT_FOUND",
        "credential_recorded": False,
    }
    _write_json(execution_dir / "STEP11J_FROZEN_CONFIG.json", config)

    primary_calls = 0
    retries = 0
    for case_id in SPECIAL_CASES:
        model_input = build_cstar_input(inputs, case_id)
        input_sha = sha256_value(model_input)
        output_path = execution_dir / f"{case_id}_option_Cstar_same_prompt_plus_graph.json"
        if _option_artifact_is_reusable(
            output_path,
            input_sha=input_sha,
            prompt_sha=str(contract["prompt_sha256"]),
        ):
            validate_gemini_output(
                _read_json(output_path),
                expected_learner_id=case_id,
                valid_question_ids={str(row["question_id"]) for row in model_input["evidence"]},
                valid_concept_ids=inputs.concepts,
                hard_edges=inputs.hard_edges,
                condition="G0",
            )
            continue
        validated, response, attempts = _call_with_exact_retry(
            api_key=key,
            base_url=str(contract["base_url"]),
            model=str(contract["model"]),
            prompt=str(contract["prompt"]),
            model_input=model_input,
            response_schema=contract["response_schema"],
            max_output_tokens=int(contract["max_output_tokens"]),
            validator=lambda value, case_id=case_id, model_input=model_input: validate_gemini_output(
                value,
                expected_learner_id=case_id,
                valid_question_ids={str(row["question_id"]) for row in model_input["evidence"]},
                valid_concept_ids=inputs.concepts,
                hard_edges=inputs.hard_edges,
                condition="G0",
            ),
        )
        primary_calls += 1
        retries += attempts - 1
        artifact = {
            "schema_version": OUTPUT_SCHEMA_VERSION,
            "option": "CSTAR_DIRECT_GEMINI_SAME_D_CONTRACT_PLUS_GRAPH",
            "execution_status": "PASS",
            **validated,
            "explanation": validated["summary"],
            "decision_source": "exact_D_contract_plus_frozen_hard_graph",
            "provenance": {
                "input_sha256": input_sha,
                "prompt_sha256": contract["prompt_sha256"],
                "d_input_sha256": case_contracts[case_id]["d_input_sha256"],
                "added_graph_sha256": case_contracts[case_id]["added_graph_sha256"],
                "only_input_difference_from_d": "graph",
                "graph_in_input": True,
                "structured_decision_leakage": False,
                "prompt_retuned": False,
                **_provider_record(
                    response,
                    access=access,
                    attempts=attempts,
                    max_output_tokens=int(contract["max_output_tokens"]),
                ),
            },
        }
        _write_json(output_path, artifact)

    frozen_after = snapshot_frozen_abcd(resolved)
    if frozen_after != frozen_before:
        raise Step11JError("historical A/B/C/D hash changed during Step 11J")

    results: dict[str, dict[str, Any]] = {}
    for case_id in SPECIAL_CASES:
        case = build_structured_case(inputs, case_id)
        a = _read_json(_abc_path(resolved, case_id, "A"))
        b = _read_json(_abc_path(resolved, case_id, "B"))
        d = _read_json(_d_path(resolved, case_id))
        cstar = _read_json(
            execution_dir / f"{case_id}_option_Cstar_same_prompt_plus_graph.json"
        )
        evidence_lookup = {
            str(row["item_id"]): {
                "concept_id": str(row["concept_id"]),
                "correct": str(row["correct"]) == "1",
            }
            for row in inputs.interactions_by_learner[case_id]
        }
        cstar_support = _support_rows(
            output=cstar, evidence_lookup=evidence_lookup, hard_edges=inputs.hard_edges
        )
        d_support = _support_rows(
            output=d, evidence_lookup=evidence_lookup, hard_edges=inputs.hard_edges
        )
        cstar_counts = _support_counts(cstar_support)
        d_counts = _support_counts(d_support)
        metrics = compare_cstar_and_d(
            cstar_output=cstar,
            d_output=d,
            hard_edges=inputs.hard_edges,
            valid_concept_ids=inputs.concepts,
        )
        metrics.update(
            {
                "cstar_evidence_supported_concept_count": cstar_counts["direct_evidence_supported"],
                "d_evidence_supported_concept_count": d_counts["direct_evidence_supported"],
                "cstar_graph_supported_prerequisite_count": cstar_counts[
                    "graph_supported_prerequisite"
                ],
                "d_graph_supported_prerequisite_count_posthoc": d_counts[
                    "graph_supported_prerequisite"
                ],
                "cstar_unsupported_concept_count": cstar_counts["unsupported"],
                "d_unsupported_concept_count": d_counts["unsupported"],
            }
        )
        metrics["graph_effect_verdict"] = _graph_verdict(metrics)
        audits = {
            "Cstar": _explanation_audit(
                cstar, evidence_lookup=evidence_lookup, graph_was_input=True
            ),
            "D": _explanation_audit(d, evidence_lookup=evidence_lookup, graph_was_input=False),
        }
        results[case_id] = {
            "case": case,
            "A": a,
            "B": b,
            "Cstar": cstar,
            "D": d,
            "metrics": metrics,
            "audits": audits,
        }

    existing_manifest = execution_dir / "CSTAR_EXECUTION_MANIFEST.json"
    previous = _read_json(existing_manifest) if existing_manifest.is_file() else {}
    cstar_paths = sorted(execution_dir.glob("SYN2-*_option_Cstar_same_prompt_plus_graph.json"))
    recorded_attempts = sum(
        int(_read_json(path)["provenance"]["attempt_count"]) for path in cstar_paths
    )
    manifest = {
        "schema_version": "step11j-cstar-execution-manifest-v1",
        "status": "PASS_CSTAR_3_CASES_EXPERIMENT_CLOSED",
        "cases": list(SPECIAL_CASES),
        "primary_call_contract": 3,
        "primary_calls_made_this_run": primary_calls,
        "exact_retries_made_this_run": retries,
        "cumulative_primary_calls": max(primary_calls, int(previous.get("cumulative_primary_calls", 0))),
        "cumulative_exact_retries": max(retries, int(previous.get("cumulative_exact_retries", 0))),
        "frozen_output_primary_call_count": len(cstar_paths),
        "frozen_output_total_provider_attempt_count": recorded_attempts,
        "frozen_output_exact_retry_count": recorded_attempts - len(cstar_paths),
        "same_prompt_as_d": True,
        "same_non_graph_payload_as_d": True,
        "same_model_and_decoding_as_d": True,
        "only_input_difference_from_d": "frozen_hard_prerequisite_graph",
        "cstar_received_bkt_or_p": False,
        "prompt_retuned": False,
        "historical_abcd_sha256_before": frozen_before,
        "historical_abcd_sha256_after": frozen_after,
        "historical_abcd_preserved": frozen_before == frozen_after,
        "cstar_sha256": {path.name: sha256_file(path) for path in cstar_paths},
        "config_sha256": sha256_file(execution_dir / "STEP11J_FROZEN_CONFIG.json"),
        "full_100_profile_benchmark_run": False,
        "formal_expert_comparison_used": False,
        "pedagogical_superiority_established": False,
        "experiment_closed": True,
        "credential_recorded": False,
        "human_verify_required": True,
    }
    _write_json(existing_manifest, manifest)
    reports = _write_reports(resolved, results=results, contract=contract)
    package = _build_package(resolved, reports=reports, execution_dir=execution_dir)
    run_result = {
        "status": manifest["status"],
        "cases": list(SPECIAL_CASES),
        "primary_calls_made_this_run": primary_calls,
        "exact_retries_made_this_run": retries,
        "historical_abcd_preserved": True,
        "manifest": str(existing_manifest),
        "report": str(reports["report"]),
        "package": package,
        "experiment_closed": True,
        "pedagogical_superiority": "NOT_ESTABLISHED",
        "human_verify_required": True,
    }
    _write_json(execution_dir / "STEP11J_RUN_RESULT.json", run_result)
    return run_result


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--execute", action="store_true")
    args = parser.parse_args(argv)
    if not args.execute:
        parser.error("--execute is required")
    load_local_env(args.root / ".env.local")
    print(json.dumps(execute_step11j(args.root), indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
