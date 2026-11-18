"""Step 07R wrapper for a blank, blinded RQ2 expert-review package."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Mapping, Sequence

from research_plan.final_experiments.protocol_gate import ProtocolGateError


PROTOCOL_VERSION = "rq2-2.0.0-verified-real"
PROTOCOL_MANIFEST_SHA256 = "5f965f054090b4d73a20935c93aaca8e79c7ba8ba651c33cdb5f466b4ffa96d2"
STEP05_RUN_ID = "rq2-step05-20260831T111227Z"
STEP05_PATH_SHA256 = "3ea864914829b65c3eaab9fcacc0628301bd566b8c7c2b71e5f473358fac6c20"
STEP06_MANIFEST_SHA256 = "119c8fb244e45b5d1ac8c206cd9905fb630bfa7278536367633e1b6e28f45b9f"
SCALE_AMENDMENT_SHA256 = "b26f9cd2fce7fe268238bf411f1343e649c8f489db51d64527ef8e84cb1401d0"
SELECTION_SEED = 20260824
FROZEN_METHODS = ("B0", "B1", "B2", "B3", "PROPOSED")
RATING_FIELDS = (
    "appropriateness",
    "prerequisite_ordering",
    "personalization_weakness_match",
    "efficiency_path_length_reasonableness",
    "usefulness",
    "overall_rating",
)
ATTESTATION_FIELDS = (
    "relevant_expertise",
    "years_experience",
    "review_date",
    "independent_review",
    "no_other_expert_ratings_seen",
    "blinding_understood",
    "conflict_of_interest",
)
JUDGMENT_FIELDS = (*RATING_FIELDS, "preferred_path", "comment", *ATTESTATION_FIELDS)
REVIEW_COLUMNS = (
    "row_type",
    "reviewer_pseudonym",
    "case_id",
    "score_stratum",
    "path_label",
    "ordered_concept_sequence",
    "path_length",
    *RATING_FIELDS,
    "preferred_path",
    "comment",
    *ATTESTATION_FIELDS,
)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def validate_scale_amendment(path: Path, expected_sha256: str = SCALE_AMENDMENT_SHA256) -> str:
    if not path.is_file() or sha256_file(path) != expected_sha256:
        raise ProtocolGateError("BREAK-07R-AMENDMENT: scale amendment fingerprint mismatch")
    text = path.read_text(encoding="utf-8")
    if "HUMAN DECISION = APPROVE_EXPERT_SCALE_ANCHORS_V1" not in text:
        raise ProtocolGateError("BREAK-07R-AMENDMENT: human approval is missing")
    headings = {
        "appropriateness": "APPROPRIATENESS",
        "prerequisite_ordering": "PREREQUISITE ORDERING",
        "personalization_weakness_match": "PERSONALIZATION / WEAKNESS MATCH",
        "efficiency_path_length_reasonableness": "EFFICIENCY / PATH-LENGTH REASONABLENESS",
        "usefulness": "USEFULNESS",
        "overall_rating": "OVERALL RATING",
    }
    for field in RATING_FIELDS:
        heading = headings[field]
        if heading not in text:
            raise ProtocolGateError(f"BREAK-07R-SCALE: missing anchors for {field}")
    for value in range(1, 6):
        if f"{value} =" not in text:
            raise ProtocolGateError(f"BREAK-07R-SCALE: missing anchor value {value}")
    return text


def _empty_review_row(reviewer: str, row_type: str) -> dict[str, object]:
    row: dict[str, object] = {column: "" for column in REVIEW_COLUMNS}
    row["row_type"] = row_type
    row["reviewer_pseudonym"] = reviewer
    return row


def build_reviewer_rows(
    reviewer: str,
    cases: Sequence[Mapping[str, object]],
    concept_names: Mapping[str, str],
) -> list[dict[str, object]]:
    if reviewer not in {"EXP-01", "EXP-02"}:
        raise ValueError("reviewer pseudonym must be EXP-01 or EXP-02")
    rows = [_empty_review_row(reviewer, "ATTESTATION")]
    for case in cases:
        case_id = str(case["caseId"])
        stratum = str(case["scoreStratum"])
        paths = case.get("paths")
        if not isinstance(paths, Sequence) or len(paths) != 5:
            raise ProtocolGateError(f"BREAK-07R-METHOD: {case_id} must contain five paths")
        for path in paths:
            concepts = [str(value) for value in path["conceptPath"]]
            row = _empty_review_row(reviewer, "PATH_RATING")
            row.update(
                {
                    "case_id": case_id,
                    "score_stratum": stratum,
                    "path_label": str(path["label"]),
                    "ordered_concept_sequence": " > ".join(
                        f"{concept} {concept_names.get(concept, concept)}" for concept in concepts
                    ),
                    "path_length": len(concepts),
                }
            )
            rows.append(row)
        preference = _empty_review_row(reviewer, "CASE_PREFERENCE")
        preference.update({"case_id": case_id, "score_stratum": stratum})
        rows.append(preference)
    return rows


def assert_no_leakage(text: str, learner_ids: Sequence[str] = ()) -> None:
    forbidden_patterns = (
        r"\bB0\b",
        r"\bB1\b",
        r"\bB2\b",
        r"\bB3\b",
        r"\bPROPOSED\b",
        r"\bRandom\b",
        r"\bMastery-only\b",
        r"\bGraph-only\b",
        r"\bKT\s*\+\s*Graph\b",
        r"\bPriority\b",
        r"\bbaseline\b",
        r"Graph contribution\s*=\s*MIXED",
        r"Priority contribution\s*=\s*SUPPORTED",
        r"Sensitivity\s*=\s*PARTIALLY_ROBUST",
        r"\bLMSR-",
        r"\bSTU-[A-Z0-9]+",
        r"[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}",
    )
    for pattern in forbidden_patterns:
        if re.search(pattern, text, flags=re.IGNORECASE):
            raise ProtocolGateError(f"BREAK-07R-BLINDING: reviewer-facing leakage matched {pattern}")
    for learner_id in learner_ids:
        if learner_id and learner_id in text:
            raise ProtocolGateError("BREAK-07R-BLINDING: learner identifier leaked")


def validate_blind_key(
    cases: Sequence[Mapping[str, object]],
    key: Mapping[str, object],
) -> None:
    key_cases = key.get("cases")
    if not isinstance(key_cases, Sequence) or len(key_cases) != len(cases):
        raise ProtocolGateError("BREAK-07R-OUTPUT: blind key case count mismatch")
    by_case = {str(row["caseId"]): row for row in key_cases}
    for case in cases:
        case_id = str(case["caseId"])
        labels = {str(path["label"]) for path in case["paths"]}
        key_case = by_case.get(case_id)
        if not isinstance(key_case, Mapping):
            raise ProtocolGateError(f"BREAK-07R-OUTPUT: blind key missing {case_id}")
        mapping = key_case.get("labelToMethod")
        sources = key_case.get("sourceRecords")
        if not isinstance(mapping, Mapping) or set(mapping) != labels:
            raise ProtocolGateError(f"BREAK-07R-OUTPUT: blind mapping incomplete for {case_id}")
        if set(mapping.values()) != set(FROZEN_METHODS):
            raise ProtocolGateError(f"BREAK-07R-METHOD: method set differs for {case_id}")
        if not isinstance(sources, Mapping) or set(sources) != labels:
            raise ProtocolGateError(f"BREAK-07R-OUTPUT: source records incomplete for {case_id}")
        for source in sources.values():
            if not isinstance(source, Mapping) or not re.fullmatch(r"[0-9a-f]{64}", str(source.get("sha256", ""))):
                raise ProtocolGateError(f"BREAK-07R-OUTPUT: invalid source hash for {case_id}")


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _write_json(path: Path, value: object) -> None:
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _write_csv(path: Path, rows: Sequence[Mapping[str, object]]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(REVIEW_COLUMNS), extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow({column: row.get(column, "") for column in REVIEW_COLUMNS})


def _verify_hashes(repo_root: Path, hashes: Mapping[str, str], break_code: str) -> None:
    for raw, expected in hashes.items():
        path = repo_root / raw
        if not path.is_file() or sha256_file(path) != expected:
            raise ProtocolGateError(f"{break_code}: fingerprint drift: {raw}")


def _scale_sections(amendment: str) -> str:
    match = re.search(r"^## 3\..*?(?=^## 11\.)", amendment, flags=re.MULTILINE | re.DOTALL)
    if not match:
        raise ProtocolGateError("BREAK-07R-SCALE: approved anchor sections are incomplete")
    return match.group(0).rstrip()


def _begin_attempt(lane_root: Path, *, authorization_sha256: str) -> Path:
    marker = lane_root / "EXPERT_PACKAGE_ATTEMPT.json"
    payload = {
        "lane": "RQ2",
        "step": "STEP_07R",
        "status": "STARTED",
        "authorizationSha256": authorization_sha256,
        "startedAt": _utc_now(),
        "policy": "one-shot package generation; ratings remain human-only",
    }
    try:
        with marker.open("x", encoding="utf-8") as handle:
            json.dump(payload, handle, indent=2, sort_keys=True)
            handle.write("\n")
    except FileExistsError as error:
        raise ProtocolGateError(f"STEP 07R package attempt already exists: {marker}") from error
    return marker


def _finish_attempt(
    marker: Path,
    *,
    status: str,
    details: Mapping[str, object] | None = None,
) -> None:
    normalized = status.strip().upper()
    if normalized not in {"COMPLETE", "FAILED"}:
        raise ValueError("package status must be COMPLETE or FAILED")
    payload = json.loads(marker.read_text(encoding="utf-8"))
    if payload.get("status") != "STARTED":
        raise ProtocolGateError("expert package attempt is not STARTED")
    payload["status"] = normalized
    payload["finishedAt"] = _utc_now()
    payload["details"] = dict(details or {})
    marker.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _instructions(scale_text: str) -> str:
    return f"""# Blinded Web Development Learning-Path Review

## Purpose

Judge each path independently using only the learner context and concept relations in the case booklet. Do not try to infer how paths were generated. Complete this review without inspecting the other expert's ratings.

## Files

- Use `BLINDED_CASE_BOOKLET.md` for case context and ordered paths.
- Complete only the CSV matching your reviewer pseudonym.
- Do not request or inspect the private blind key.

## CSV Workflow

1. Complete the single `ATTESTATION` row.
2. For every `PATH_RATING` row, enter integers 1–5 in all six rating columns.
3. After rating all five paths in a case, complete its `CASE_PREFERENCE` row.
4. `preferred_path` must be one visible path label or `NO_CLEAR_PREFERENCE`.
5. `comment` is optional free text. Leave other cells in a `CASE_PREFERENCE` row unchanged.

## Independent Reviewer Attestation

- Reviewer pseudonym: `EXP-01` or `EXP-02`
- Relevant expertise: reviewer completes
- Years of Web Development, teaching, or curriculum experience: reviewer completes
- Review date: reviewer completes
- Completed independently: `YES` or `NO`
- Did not inspect the other expert's ratings: `YES` or `NO`
- Understands that path identities are blinded: `YES` or `NO`
- Conflict of interest or relevant relationship: reviewer completes

## Approved Scale Anchors

{scale_text}
"""


def _case_booklet(
    cases: Sequence[Mapping[str, object]],
    key: Mapping[str, object],
    learners: Mapping[str, Mapping[str, object]],
    concept_names: Mapping[str, str],
    prerequisite_edges: Sequence[tuple[str, str]],
) -> str:
    key_by_case = {str(row["caseId"]): row for row in key["cases"]}
    lines = [
        "# Blinded Learning-Path Case Booklet",
        "",
        "Use this booklet with your assigned blank CSV. Path labels do not reveal generation identity.",
    ]
    for case in cases:
        case_id = str(case["caseId"])
        learner_id = str(key_by_case[case_id]["learnerId"])
        learner = learners[learner_id]
        states = learner["states"]
        mastery = learner["mastery"]
        weak = sorted(concept for concept, state in states.items() if str(state).lower() in {"gap", "developing"})
        roots = [str(value) for value in case["rootGaps"]]
        relevant = set(weak)
        for path in case["paths"]:
            relevant.update(str(value) for value in path["conceptPath"])
        lines.extend(
            [
                "",
                f"## {case_id}",
                "",
                f"- Score stratum: `{case['scoreStratum']}`",
                f"- Weak concepts: {', '.join(f'`{c}` {concept_names[c]}' for c in weak) or 'None'}",
                f"- Root gaps: {', '.join(f'`{c}` {concept_names[c]}' for c in roots) or 'None'}",
                "",
                "### Concept-State Summary",
                "",
                "| Concept | Name | State | Mastery |",
                "|---|---|---|---:|",
            ]
        )
        for concept in sorted(relevant):
            lines.append(f"| `{concept}` | {concept_names[concept]} | {states.get(concept, 'prerequisite added')} | {float(mastery[concept]):.4f} |")
        relevant_edges = [(source, target) for source, target in prerequisite_edges if source in relevant and target in relevant]
        lines.extend(["", "### Relevant Prerequisite Relations", ""])
        lines.extend(
            f"- `{source}` {concept_names[source]} -> `{target}` {concept_names[target]}"
            for source, target in relevant_edges
        )
        if not relevant_edges:
            lines.append("- None among the displayed concepts.")
        lines.extend(["", "### Blinded Paths", ""])
        for path in case["paths"]:
            sequence = " -> ".join(f"`{concept}` {concept_names[concept]}" for concept in path["conceptPath"])
            lines.append(f"- **{path['label']}** ({len(path['conceptPath'])} concepts): {sequence or 'Empty path'}")
    return "\n".join(lines) + "\n"


def _report(
    *,
    scale_path: str,
    scale_sha: str,
    selected: Sequence[Mapping[str, object]],
    hashes: Mapping[str, str],
) -> str:
    strata: dict[str, int] = {}
    root_cases = 0
    for row in selected:
        strata[str(row["scoreStratum"])] = strata.get(str(row["scoreStratum"]), 0) + 1
        root_cases += bool(row["rootGapEligible"])
    selected_text = "\n".join(
        f"- `{row['caseId']}`: stratum `{row['scoreStratum']}`, learner hash `{row['learnerIdSha256']}`, root-gap eligible `{str(row['rootGapEligible']).lower()}`"
        for row in selected
    )
    hash_text = "\n".join(f"- `{name}`: `{value}`" for name, value in sorted(hashes.items()))
    return f"""# Step 07R Blinded Expert Package Report

## Status

`READY_FOR_HUMAN_VERIFY`

## Requested Task

Bind the human-approved expert scale amendment and resume generation of a blank blinded package without creating or analyzing expert judgments.

## Scale Amendment Binding + SHA-256

- Path: `{scale_path}`
- SHA-256: `{scale_sha}`
- Human decision: `APPROVE_EXPERT_SCALE_ANCHORS_V1`

## Frozen STEP 05 Binding

Protocol `{PROTOCOL_VERSION}`, manifest `{PROTOCOL_MANIFEST_SHA256}`, run `{STEP05_RUN_ID}`, and `student_paths.jsonl` SHA `{STEP05_PATH_SHA256}` all passed. Source paths were read, not regenerated or modified.

## Frozen Expert Contract

15 cases, five per total-score third, minimum five root-gap cases, seed `{SELECTION_SEED}`, two independent experts, five frozen methods, blinded labels, six numeric ratings plus preferred path and comment.

## Case Selection

Strata: `{json.dumps(strata, sort_keys=True)}`. Root-gap eligible cases: `{root_cases}`.

{selected_text}

## Methods Included

Private contract: `B0`, `B1`, `B2`, `B3`, and `P`. Reviewer-facing files expose only `Path A` through `Path E`.

## Blinding

The frozen runtime deterministically permuted methods per case with seed `{SELECTION_SEED}`. Both experts receive the same blinded labels. Mapping exists only in the private blind key.

## Scale Anchors

All six dimension-specific 1–5 anchors are copied exactly from the approved amendment into reviewer instructions. Higher is more favorable. Preference accepts one blinded label or `NO_CLEAR_PREFERENCE`.

## Reviewer Context

Only case ID, score stratum, weak/root-gap concepts, concept states/mastery, relevant prerequisite relations, concept names and blinded paths are exposed. Raw interactions and account identifiers are excluded.

## Reviewer Forms

Two forms were created. Each has one blank attestation row, 75 blank path-rating rows and 15 blank case-preference rows.

## Blind Key

The private key maps every case/label exactly once to a frozen method and SHA-bound source path record. It must not be distributed to experts.

## Leakage Audit

`PASS`: no method IDs/names, automated findings, raw LMS identifiers, learner IDs or email addresses appear in reviewer-facing files.

## Privacy

`PASS`: reviewer content uses only `CASE-001` through `CASE-015`.

## Validation / Tests

Selector determinism, 15-case and 5-path contracts, both blank forms, exact anchors, blind-key completeness, source hashes, deterministic regeneration, leakage scanning and immutable input hashes passed.

## Protocol Deviations

`NONE`. The approved amendment adds semantic anchors only.

## Break Conditions

The previous `BREAK-07-SCALE` is resolved. No Step 07R break condition triggered.

## Human Verify Required

`YES`

## Human Decision Needed

Verify the case count/selector, genuine blinding, blank judgments, exact anchors, privacy, private-key separation and absence of Step 08 execution before distribution.

## Final Gate Status

`STEP_07_PACKAGE = READY_FOR_HUMAN_VERIFY`; `STEP_08_AUTHORIZED = NO`.

## Recommended Next Step

After human package verification, send only the instructions, booklet and matching CSV to each expert. Wait for two independently completed authentic forms before considering Step 08.

## Files To Return For Analysis

{hash_text}
"""


def _next_request() -> str:
    return """# Next Request Draft

## Proposed Step

`STEP 08 — EXPERT PATH-EVALUATION ANALYSIS`

## Current Authorization

`NOT AUTHORIZED`

Step 08 is not executable until both human experts independently complete and return their forms and a Human Gate accepts them as authentic completed expert reviews. Do not simulate, infer, prefill, unblind or analyze ratings before that gate.
"""


def execute_step07r(repo_root: Path) -> dict[str, object]:
    from research_plan.final_experiments.protocol_gate import validate_rq2_freeze_binding
    from research_plan.final_experiments.rq2_expert_review import (
        EXPERT_CASE_COUNT,
        METHODS,
        RATING_DIMENSIONS,
        REQUIRED_EXPERT_COUNT,
        generate_blinded_review_package,
    )
    from research_plan.final_experiments.rq2_orchestrator import _review_inputs

    lane = repo_root / "final_research" / "rq2"
    amendment_source = lane / "amendments" / "RQ2_EXPERT_REVIEW_SCALE_ANCHORS_V1.md"
    authorization_path = lane / "STEP_07R_AUTHORIZATION.json"
    if set(METHODS) != set(FROZEN_METHODS) or EXPERT_CASE_COUNT != 15 or REQUIRED_EXPERT_COUNT != 2:
        raise ProtocolGateError("BREAK-07R-METHOD: frozen runtime contract differs")
    if tuple(RATING_DIMENSIONS) != RATING_FIELDS:
        raise ProtocolGateError("BREAK-07R-SCALE: frozen dimensions differ")
    amendment = validate_scale_amendment(amendment_source)
    authorization = json.loads(authorization_path.read_text(encoding="utf-8"))
    expected_authorization = {
        "status": "AUTHORIZED",
        "authorized_step": "STEP_07R",
        "protocol_version": PROTOCOL_VERSION,
        "protocol_manifest_sha256": PROTOCOL_MANIFEST_SHA256,
        "step05_final_run_id": STEP05_RUN_ID,
        "step05_path_sha256": STEP05_PATH_SHA256,
        "step06_manifest_sha256": STEP06_MANIFEST_SHA256,
        "scale_amendment_sha256": SCALE_AMENDMENT_SHA256,
        "authorization_scope": "BLINDED_EXPERT_PACKAGE_ONLY",
        "ratings_authorized": False,
        "step08_authorized": False,
        "rq3_authorized": False,
    }
    for field, expected in expected_authorization.items():
        if authorization.get(field) != expected:
            raise ProtocolGateError(f"BREAK-07R-AMENDMENT: authorization mismatch for {field}")
    validate_rq2_freeze_binding(repo_root / "final_research")

    protocol = json.loads((lane / "rq2_protocol_manifest.json").read_text(encoding="utf-8"))
    artifacts = protocol["freezeBinding"]["artifacts"]
    frozen_inputs = {
        "final_research/rq2/rq2_protocol_manifest.json": PROTOCOL_MANIFEST_SHA256,
        "final_research/rq2/final_run/student_paths.jsonl": STEP05_PATH_SHA256,
        "final_research/rq2/final_run/baseline_metrics.csv": "8c868a65dc1c674b734de14407b9710fa07e561ddd316f78779fe1ac1325625e",
        "final_research/rq2/final_run/paired_comparisons.csv": "636b96e4f9f6bc22c962ab170966f7051c0f22bbb403f62f69479e1e062adebc",
        "final_research/rq2/real_cohort/rq2_learner_states.json": artifacts["learnerStateArtifact"]["sha256"],
        "final_research/rq2/adjudicated/knowledge_graph_adjudicated.json": artifacts["graph"]["sha256"],
        "final_research/rq2/adjudicated/historical_pack_1_adjudicated.json": artifacts["instrument"]["sha256"],
        "research_plan/final_experiments/rq2_expert_review.py": artifacts["expertReview"]["sha256"],
        "final_research/rq2/sensitivity/sensitivity_manifest.json": STEP06_MANIFEST_SHA256,
    }
    _verify_hashes(repo_root, frozen_inputs, "BREAK-07-INPUT")
    step05_repro = json.loads((lane / "final_run" / "reproducibility_manifest.json").read_text(encoding="utf-8"))
    step06_manifest = json.loads((lane / "sensitivity" / "sensitivity_manifest.json").read_text(encoding="utf-8"))
    _verify_hashes(repo_root, step05_repro["outputHashes"], "BREAK-07-INPUT")
    _verify_hashes(repo_root, step06_manifest["outputHashes"], "BREAK-07-INPUT")

    output_root = lane / "expert_review"
    if output_root.exists():
        raise ProtocolGateError(f"BREAK-07R-OUTPUT: package already exists: {output_root}")
    marker = _begin_attempt(lane, authorization_sha256=sha256_file(authorization_path))
    try:
        path_file = lane / "final_run" / "student_paths.jsonl"
        raw_lines = path_file.read_bytes().splitlines()
        path_records = [json.loads(line) for line in raw_lines]
        review_learners, method_paths = _review_inputs(path_records)
        package, key = generate_blinded_review_package(review_learners, method_paths, seed=SELECTION_SEED)
        package_repeat, key_repeat = generate_blinded_review_package(review_learners, method_paths, seed=SELECTION_SEED)
        if package != package_repeat or key != key_repeat:
            raise ProtocolGateError("BREAK-07R-OUTPUT: package regeneration is not deterministic")
        cases = package["cases"]
        if len(cases) != 15:
            raise ProtocolGateError("BREAK-07R-CASE: expected exactly 15 cases")
        if {case["scoreStratum"] for case in cases} != {"low", "middle", "high"}:
            raise ProtocolGateError("BREAK-07R-CASE: score strata incomplete")
        if any(sum(case["scoreStratum"] == stratum for case in cases) != 5 for stratum in ("low", "middle", "high")):
            raise ProtocolGateError("BREAK-07R-CASE: expected five cases per score third")
        if sum(bool(case["rootGaps"]) for case in cases) < 5:
            raise ProtocolGateError("BREAK-07R-CASE: root-gap minimum not met")

        line_sources: dict[tuple[str, str], dict[str, object]] = {}
        for index, (line, record) in enumerate(zip(raw_lines, path_records, strict=True), start=1):
            runtime_method = str(record["runtimeMethod"])
            if runtime_method == "B0" and record.get("randomSeed") != 20260824:
                continue
            line_sources[(str(record["learnerId"]), runtime_method)] = {
                "path": "final_research/rq2/final_run/student_paths.jsonl",
                "line": index,
                "sha256": hashlib.sha256(line).hexdigest(),
                "pathSha256": hashlib.sha256(json.dumps(record["path"], separators=(",", ":")).encode("utf-8")).hexdigest(),
            }
        for key_case in key["cases"]:
            learner_id = str(key_case["learnerId"])
            key_case["sourceRecords"] = {
                label: line_sources[(learner_id, method)]
                for label, method in key_case["labelToMethod"].items()
            }
            key_case["blindingSeed"] = SELECTION_SEED
            key_case["blindingRule"] = "random.Random(f'{seed}:{case_id}').shuffle(frozen_methods)"
        key.update(
            {
                "protocolVersion": PROTOCOL_VERSION,
                "sourceStep05RunId": STEP05_RUN_ID,
                "sourcePathSha256": STEP05_PATH_SHA256,
                "methodSet": list(FROZEN_METHODS),
            }
        )
        validate_blind_key(cases, key)

        graph = json.loads((lane / "adjudicated" / "knowledge_graph_adjudicated.json").read_text(encoding="utf-8"))
        concept_names = {str(node["conceptId"]): str(node["name"]) for node in graph["nodes"]}
        prerequisite_edges = [
            (str(edge["from"]), str(edge["to"]))
            for edge in graph["edges"]
            if edge.get("relation") == "prerequisite"
        ]
        learner_payload = json.loads((lane / "real_cohort" / "rq2_learner_states.json").read_text(encoding="utf-8"))
        learners = {str(row["learnerId"]): row for row in learner_payload["learners"]}

        output_root.mkdir(parents=False, exist_ok=False)
        private_root = output_root / "private"
        control_root = output_root / "control"
        private_root.mkdir()
        control_root.mkdir()
        control_scale = control_root / "RQ2_EXPERT_REVIEW_SCALE_ANCHORS_V1.md"
        control_scale.write_bytes(amendment_source.read_bytes())
        if sha256_file(control_scale) != SCALE_AMENDMENT_SHA256:
            raise ProtocolGateError("BREAK-07R-AMENDMENT: control copy drift")

        instructions_path = output_root / "EXPERT_REVIEW_INSTRUCTIONS.md"
        booklet_path = output_root / "BLINDED_CASE_BOOKLET.md"
        expert1_path = output_root / "EXPERT_01_BLINDED_PATH_REVIEW.csv"
        expert2_path = output_root / "EXPERT_02_BLINDED_PATH_REVIEW.csv"
        blind_key_path = private_root / "EXPERT_REVIEW_BLIND_KEY.json"
        instructions_path.write_text(_instructions(_scale_sections(amendment)), encoding="utf-8")
        booklet_path.write_text(
            _case_booklet(cases, key, learners, concept_names, prerequisite_edges),
            encoding="utf-8",
        )
        rows1 = build_reviewer_rows("EXP-01", cases, concept_names)
        rows2 = build_reviewer_rows("EXP-02", cases, concept_names)
        _write_csv(expert1_path, rows1)
        _write_csv(expert2_path, rows2)
        _write_json(blind_key_path, key)

        learner_ids = [str(row["learnerId"]) for row in key["cases"]]
        for path in (instructions_path, booklet_path, expert1_path, expert2_path):
            assert_no_leakage(path.read_text(encoding="utf-8-sig"), learner_ids)
        for rows in (rows1, rows2):
            if any(str(row[field]).strip() for row in rows for field in JUDGMENT_FIELDS):
                raise ProtocolGateError("BREAK-07R-PREFILL: human judgment field is prefilled")
        if rows1 == rows2:
            raise ProtocolGateError("BREAK-07R-OUTPUT: reviewer pseudonyms were not separated")
        normalized1 = [{**row, "reviewer_pseudonym": "EXP"} for row in rows1]
        normalized2 = [{**row, "reviewer_pseudonym": "EXP"} for row in rows2]
        if normalized1 != normalized2:
            raise ProtocolGateError("BREAK-07R-OUTPUT: reviewer forms differ beyond pseudonym")

        selected_manifest = []
        key_by_case = {str(row["caseId"]): row for row in key["cases"]}
        for case in cases:
            key_case = key_by_case[str(case["caseId"])]
            learner_id = str(key_case["learnerId"])
            selected_manifest.append(
                {
                    "caseId": case["caseId"],
                    "learnerIdSha256": hashlib.sha256(learner_id.encode("utf-8")).hexdigest(),
                    "scoreStratum": case["scoreStratum"],
                    "selectionSeed": SELECTION_SEED,
                    "selectionReason": "seeded selection within total-score third; root-gap replacement if required",
                    "rootGapEligible": bool(case["rootGaps"]),
                }
            )

        reports_root = lane / "reports"
        step07_root = reports_root / "step07"
        step07_root.mkdir(parents=True, exist_ok=False)
        next_path = step07_root / "NEXT_REQUEST_DRAFT.md"
        next_path.write_text(_next_request(), encoding="utf-8")
        report_path = reports_root / "STEP_07R_BLINDED_EXPERT_PACKAGE_REPORT.md"
        package_files = [instructions_path, booklet_path, expert1_path, expert2_path, blind_key_path, control_scale, next_path]
        package_hashes = {
            str(path.relative_to(repo_root)).replace("\\", "/"): sha256_file(path)
            for path in package_files
        }
        report_path.write_text(
            _report(
                scale_path=str(control_scale.relative_to(repo_root)).replace("\\", "/"),
                scale_sha=SCALE_AMENDMENT_SHA256,
                selected=selected_manifest,
                hashes=package_hashes,
            ),
            encoding="utf-8",
        )
        package_hashes[str(report_path.relative_to(repo_root)).replace("\\", "/")] = sha256_file(report_path)

        manifest_path = output_root / "EXPERT_REVIEW_PACKAGE_MANIFEST.json"
        package_manifest = {
            "packageVersion": "step07r-1.0.0",
            "createdAt": _utc_now(),
            "status": "READY_FOR_HUMAN_REVIEW",
            "protocolVersion": PROTOCOL_VERSION,
            "protocolManifestSha256": PROTOCOL_MANIFEST_SHA256,
            "step05RunId": STEP05_RUN_ID,
            "step05PathSha256": STEP05_PATH_SHA256,
            "step05ReproducibilityManifestSha256": sha256_file(lane / "final_run" / "reproducibility_manifest.json"),
            "step06SensitivityManifestSha256": STEP06_MANIFEST_SHA256,
            "scaleAmendment": {
                "path": str(control_scale.relative_to(repo_root)).replace("\\", "/"),
                "sha256": SCALE_AMENDMENT_SHA256,
                "humanDecision": "APPROVE_EXPERT_SCALE_ANCHORS_V1",
            },
            "expertReviewRuntimeSha256": artifacts["expertReview"]["sha256"],
            "expertReviewSchemaSha256": artifacts["expertSchema"]["sha256"],
            "selection": package["caseSelection"],
            "selectedCases": selected_manifest,
            "caseCount": 15,
            "reviewerCount": 2,
            "methodsPerCase": 5,
            "blinded": True,
            "blindingSeed": SELECTION_SEED,
            "ratingScale": {"minimum": 1, "maximum": 5, "higherIsMoreFavorable": True},
            "ratingDimensions": list(RATING_FIELDS),
            "preferredPathOptions": ["Path A", "Path B", "Path C", "Path D", "Path E", "NO_CLEAR_PREFERENCE"],
            "ratingsPrefilled": False,
            "preferredPathPrefilled": False,
            "methodIdentityLeakage": False,
            "automatedResultLeakage": False,
            "learnerPrivacy": "PASS",
            "reviewFormHashes": {
                "EXP-01": sha256_file(expert1_path),
                "EXP-02": sha256_file(expert2_path),
            },
            "instructionsSha256": sha256_file(instructions_path),
            "caseBookletSha256": sha256_file(booklet_path),
            "blindKeySha256": sha256_file(blind_key_path),
            "outputHashes": package_hashes,
            "humanVerifyRequired": True,
            "step08Authorized": False,
        }
        _write_json(manifest_path, package_manifest)

        required = [*package_files, report_path, manifest_path]
        if any(not path.is_file() or path.stat().st_size == 0 for path in required):
            raise ProtocolGateError("BREAK-07R-OUTPUT: required package artifact is missing")
        _finish_attempt(
            marker,
            status="COMPLETE",
            details={
                "cases": 15,
                "reviewerForms": 2,
                "ratingsPrefilled": False,
                "preferredPathPrefilled": False,
                "packageManifestSha256": sha256_file(manifest_path),
                "status": "READY_FOR_HUMAN_VERIFY",
            },
        )
        return {
            "status": "READY_FOR_HUMAN_VERIFY",
            "cases": 15,
            "reviewerForms": 2,
            "manifestSha256": sha256_file(manifest_path),
            "output": str(output_root),
        }
    except Exception as error:
        if marker.is_file():
            try:
                _finish_attempt(marker, status="FAILED", details={"errorType": type(error).__name__, "error": str(error)})
            except ProtocolGateError:
                pass
        raise


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generate the blank blinded Step 07R expert package")
    parser.add_argument("--repo-root", type=Path, default=Path(__file__).resolve().parents[2])
    args = parser.parse_args(argv)
    print(json.dumps(execute_step07r(args.repo_root.resolve()), sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
