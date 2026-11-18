"""Build the Step 08S blinded review package from frozen Step 07S artifacts."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import subprocess
import zipfile
from collections import Counter
from collections.abc import Mapping, Sequence
from pathlib import Path


PACKAGE_VERSION = "rq2-synthetic-v2-expert-review-1.0.0"
BLINDING_SEED = "20260901-EXPERT-BLIND"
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
METHODS = ("B1", "B3", "P")
PATH_LABELS = ("Path A", "Path B", "Path C")
PUBLIC_FILENAMES = (
    "EXPERT_REVIEW_INSTRUCTIONS.md",
    "EXPERT_RATING_RUBRIC.md",
    "CONCEPT_GLOSSARY.md",
    "DOMAIN_REFERENCE.md",
    "EXPERT_REVIEW_PACKAGE.md",
    "EXPERT_CASES_BLINDED.json",
)
LEAK_PATTERNS = (
    ("B1", re.compile(r"\bB1\b", re.IGNORECASE)),
    ("B3", re.compile(r"\bB3\b", re.IGNORECASE)),
    ("Mastery-only", re.compile(r"mastery[- ]only", re.IGNORECASE)),
    ("Learner State + Graph", re.compile(r"learner\s+state\s*\+\s*graph", re.IGNORECASE)),
    ("Priority", re.compile(r"\bpriority\b", re.IGNORECASE)),
    ("lambda=0.35", re.compile(r"lambda\s*=\s*0\.35", re.IGNORECASE)),
)


class ExpertPackageError(ValueError):
    """Raised when a frozen input or blinding contract is violated."""


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def build_balanced_blinding(case_ids: Sequence[str]) -> dict[str, dict[str, str]]:
    if len(set(case_ids)) != len(case_ids):
        raise ExpertPackageError("case IDs must be unique")
    ranked = sorted(
        case_ids,
        key=lambda case_id: hashlib.sha256(
            f"{BLINDING_SEED}:{case_id}".encode("utf-8")
        ).hexdigest(),
    )
    rotation_by_case = {case_id: index % 3 for index, case_id in enumerate(ranked)}
    assignments: dict[str, dict[str, str]] = {}
    for case_id in case_ids:
        rotation = rotation_by_case[case_id]
        assignments[case_id] = {
            method: PATH_LABELS[(index + rotation) % 3]
            for index, method in enumerate(METHODS)
        }
    return assignments


def scan_text_for_identity_leakage(text: str) -> list[str]:
    return [name for name, pattern in LEAK_PATTERNS if pattern.search(text)]


def build_form_rows(reviewer_code: str, case_ids: Sequence[str]) -> dict[str, list[dict[str, str]]]:
    path_rows = [
        {
            "reviewer_code": reviewer_code,
            "case_id": case_id,
            "path_label": label,
            "appropriateness": "",
            "prerequisite_ordering": "",
            "personalization": "",
            "efficiency": "",
            "usefulness": "",
            "overall_quality": "",
            "trace_clarity": "",
            "trace_sufficiency": "",
            "path_comment": "",
            "trace_comment": "",
        }
        for case_id in case_ids
        for label in PATH_LABELS
    ]
    preference_rows = [
        {
            "reviewer_code": reviewer_code,
            "case_id": case_id,
            "preferred_path": "",
            "preference_confidence": "",
            "no_path_needed": "",
            "case_comment": "",
        }
        for case_id in case_ids
    ]
    attestation_rows = [
        {
            "reviewer_code": reviewer_code,
            "role": "",
            "domain_expertise": "",
            "years_relevant_experience": "",
            "review_date": "",
            "independent_review": "",
            "conflict_of_interest": "",
            "consent_to_anonymized_research_use": "",
        }
    ]
    return {
        "path_ratings": path_rows,
        "case_preferences": preference_rows,
        "attestation": attestation_rows,
    }


def _read_jsonl(path: Path) -> list[dict[str, object]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _write_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _write_csv(path: Path, rows: Sequence[Mapping[str, str]]) -> None:
    if not rows:
        raise ExpertPackageError(f"blank form has no rows: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def _git_revision(root: Path) -> str:
    result = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=root,
        capture_output=True,
        text=True,
        check=True,
    )
    return result.stdout.strip()


def _preflight_sources(root: Path) -> tuple[dict[str, str], dict[str, str]]:
    audit_hash_path = root / "final_research" / "rq2_synthetic_v2" / "audit" / "SOURCE_ARTIFACT_HASH_AUDIT.json"
    audit_hashes = json.loads(audit_hash_path.read_text(encoding="utf-8"))
    if not audit_hashes.get("source_artifacts_byte_identical"):
        raise ExpertPackageError("Step 07A did not close source integrity")
    expected = dict(audit_hashes["after"])
    required = (
        "final_research/rq2_synthetic_v2/execution/SELECTED_CASES_FREEZE.json",
        "final_research/rq2_synthetic_v2/execution/learner_states.jsonl",
        "final_research/rq2_synthetic_v2/execution/student_paths.jsonl",
        "final_research/rq2_synthetic_v2/execution/path_traces.jsonl",
        "final_research/rq2_synthetic_v2/execution/baseline_metrics.csv",
        "final_research/rq2/adjudicated/knowledge_graph_adjudicated.json",
    )
    before: dict[str, str] = {}
    for relative in required:
        actual = sha256_file(root / relative)
        if expected.get(relative) != actual:
            raise ExpertPackageError(f"frozen source hash differs: {relative}")
        before[relative] = actual
    for relative in (
        "final_research/rq2_synthetic_v2/audit/RQ2_METRIC_DICTIONARY.md",
        "final_research/rq2_synthetic_v2/audit/RQ2_PATH_SEMANTICS_AUDIT.md",
        "STEP_07A_RQ2_PATH_SEMANTICS_AND_METRIC_AUDIT_REPORT.md",
    ):
        before[relative] = sha256_file(root / relative)
    before["final_research/rq2_synthetic_v2/audit/SOURCE_ARTIFACT_HASH_AUDIT.json"] = sha256_file(audit_hash_path)
    return before, expected


def _concept_data(graph: Mapping[str, object]) -> tuple[dict[str, dict[str, object]], list[dict[str, object]]]:
    concepts = {str(node["conceptId"]): dict(node) for node in graph["nodes"]}
    if len(concepts) != 28:
        raise ExpertPackageError(f"expected 28 concepts, found {len(concepts)}")
    hard_edges = [dict(edge) for edge in graph["edges"] if edge.get("relation") == "prerequisite"]
    if len(hard_edges) != 29:
        raise ExpertPackageError(f"expected 29 hard prerequisite edges, found {len(hard_edges)}")
    return concepts, hard_edges


def _instructions() -> str:
    return """# Expert Review Instructions

## Study Task

You will review 10 controlled synthetic Web Development learner profiles. Each
case contains three anonymous candidate concept orderings labelled Path A,
Path B, and Path C. The candidate-generation identities are hidden.

All three paths in a case contain the same weak-concept membership. Your task
is therefore to evaluate ordering quality, not content-selection quantity.

## Independent Review Rules

- Review every case independently.
- Do not attempt to infer the hidden candidate-generation identity.
- Do not discuss ratings with the other expert before submitting your form.
- Judge each path from the displayed learner profile and Web Development domain logic.
- There is no requirement to prefer a path.
- `TIE` and `NONE` are valid preference responses.
- Explain major concerns or advantages in comments.
- Complete the path-quality columns before the traceability columns in each row.
- Do not edit identifiers or row structure in the CSV forms.

## Synthetic Disclosure

Every case is simulated. Mastery values are deterministic post-assessment
estimates from controlled synthetic responses. They are not direct measures of
true knowledge, longitudinal learning, or intervention effectiveness.

## Mastery Scale

- `0.00 <= mastery < 0.50`: weak concept included in the candidate path.
- `0.50 <= mastery < 0.80`: developing, not included in this execution lane.
- `0.80 <= mastery <= 1.00`: strong, not included.

The zero-weak case (`SYN2-041`) legitimately has three empty candidates. Do not
invent a path. Record `preferred_path` as `TIE` or `NONE`, then record
`no_path_needed` as `YES` or `NO`.

## Reviewer Attestation

Complete the attestation form with reviewer code, role, domain expertise,
years of relevant experience, review date, independent-review confirmation,
conflict-of-interest declaration, and consent to anonymized research use.
Public identity is not required unless your institution requires it.

Raw returned forms will be preserved byte-for-byte and hashed before later analysis.
"""


def _rubric() -> str:
    return """# Expert Rating Rubric

Rate each dimension from 1 to 5 for every candidate path.

| Score | Anchor |
| ---: | --- |
| 1 | Very poor / clearly inappropriate |
| 2 | Poor / major concerns |
| 3 | Acceptable / mixed |
| 4 | Good / minor concerns |
| 5 | Very good / highly appropriate |

## Dimensions

1. **Appropriateness:** Does the ordered path make sense for the presented learner-state profile?
2. **Prerequisite ordering:** Are foundational concepts placed before concepts that depend on them when needed?
3. **Personalization:** Does the ordering reflect the learner's stronger/weaker concept profile rather than appearing generic?
4. **Efficiency:** Does the ordering avoid unnecessary sequencing detours, given identical weak-concept membership?
5. **Usefulness:** Would this ordering be useful as a practical concept-level study sequence?
6. **Overall quality:** Overall judgment of the candidate learning-path ordering.

For each case also record `preferred_path` as `A`, `B`, `C`, `TIE`, or `NONE`,
preference confidence from 1 to 5, `no_path_needed` as `YES` or `NO` for
`SYN2-041` (blank for other cases), and a case comment. Preference is not forced.

## Separate Traceability Ratings

After completing path-quality ratings, use the traceability columns in the same
path-rating row to rate the displayed common evidence trace:

- `trace_clarity`: 1 to 5.
- `trace_sufficiency`: 1 to 5.

The trace shows the same evidence fields for every candidate. It intentionally
does not disclose candidate-generation identity or private ordering rationale.
"""


def _glossary(concepts: Mapping[str, Mapping[str, object]]) -> str:
    lines = [
        "# Concept Glossary",
        "",
        "The frozen graph contains canonical names, domains, and levels but no",
        "separate prose definitions. To avoid introducing post-freeze semantics,",
        "`short_definition` repeats the canonical frozen concept name.",
        "",
        "| concept_id | concept_name | short_definition | domain | level |",
        "| --- | --- | --- | --- | ---: |",
    ]
    for concept_id in sorted(concepts):
        node = concepts[concept_id]
        lines.append(
            f"| {concept_id} | {node['name']} | {node['name']} | {node['domain']} | {node['level']} |"
        )
    return "\n".join(lines) + "\n"


def _domain_reference(
    concepts: Mapping[str, Mapping[str, object]],
    hard_edges: Sequence[Mapping[str, object]],
) -> str:
    lines = [
        "# Domain Reference",
        "",
        "> This reference is the adjudicated hard-prerequisite domain model frozen for this study. Candidate path-generation identities remain hidden.",
        "",
        "Only the 29 frozen `prerequisite` relations are shown. Descriptive",
        "supports relations are intentionally excluded from hard-order judgment.",
        "",
        "| Edge | Prerequisite | Dependent concept | Frozen rationale |",
        "| --- | --- | --- | --- |",
    ]
    for edge in sorted(hard_edges, key=lambda item: str(item["edgeId"])):
        source, target = str(edge["from"]), str(edge["to"])
        rationale = str(edge.get("rationale", "")).replace("|", "\\|")
        lines.append(
            f"| {edge['edgeId']} | {source} - {concepts[source]['name']} | "
            f"{target} - {concepts[target]['name']} | {rationale} |"
        )
    return "\n".join(lines) + "\n"


def _public_cases(
    learners: Sequence[Mapping[str, object]],
    paths: Sequence[Mapping[str, object]],
    concepts: Mapping[str, Mapping[str, object]],
    assignments: Mapping[str, Mapping[str, str]],
) -> dict[str, object]:
    learner_lookup = {str(row["learner_id"]): row for row in learners}
    path_lookup = {
        (str(row["learner_id"]), str(row["method"])): list(row["path"])
        for row in paths
    }
    cases: list[dict[str, object]] = []
    for case_id in CASE_IDS:
        learner = learner_lookup[case_id]
        mastery = {str(key): float(value) for key, value in learner["concept_mastery"].items()}
        evidence = {str(key): int(value) for key, value in learner["concept_evidence_counts"].items()}
        weak = [str(item) for item in learner["weak_concepts"]]
        root_gaps = {
            str(item)
            for row in paths
            if row["learner_id"] == case_id
            for item in row["root_gaps"]
        }
        weak_records = [
            {
                "concept_id": concept_id,
                "concept_name": concepts[concept_id]["name"],
                "mastery": mastery[concept_id],
                "evidence_count": evidence[concept_id],
                "root_gap": concept_id in root_gaps,
            }
            for concept_id in weak
        ]
        anonymous_paths: list[dict[str, object]] = []
        for method in METHODS:
            label = assignments[case_id][method]
            sequence = path_lookup[(case_id, method)]
            ordered = [
                {
                    "position": position,
                    "concept_id": concept_id,
                    "concept_name": concepts[concept_id]["name"],
                    "mastery": mastery[concept_id],
                    "evidence_count": evidence[concept_id],
                    "weak": True,
                    "root_gap": concept_id in root_gaps,
                }
                for position, concept_id in enumerate(sequence, start=1)
            ]
            anonymous_paths.append(
                {
                    "path_label": label,
                    "path_length": len(sequence),
                    "ordered_concepts": ordered,
                    "common_trace_sample": ordered[:3],
                }
            )
        anonymous_paths.sort(key=lambda item: str(item["path_label"]))
        cases.append(
            {
                "case_id": case_id,
                "synthetic": True,
                "disclosure": "Controlled simulated learner profile; not a real learner outcome.",
                "weak_threshold": "mastery < 0.50",
                "weak_concepts": weak_records,
                "root_gap_concept_ids": sorted(root_gaps),
                "same_membership_across_paths": True,
                "null_empty_path_control": case_id == "SYN2-041",
                "allowed_preference_for_empty_control": ["TIE", "NONE"] if case_id == "SYN2-041" else None,
                "no_path_needed_response": "YES/NO" if case_id == "SYN2-041" else None,
                "candidate_paths": anonymous_paths,
            }
        )
    return {
        "package_version": PACKAGE_VERSION,
        "evidence_class": "CONTROLLED_SYNTHETIC_ALGORITHMIC_EVIDENCE",
        "case_count": len(cases),
        "paths_per_case": 3,
        "total_candidate_paths": len(cases) * 3,
        "mastery_scale": {
            "weak": "0.00 <= mastery < 0.50",
            "developing": "0.50 <= mastery < 0.80",
            "strong": "0.80 <= mastery <= 1.00",
        },
        "cases": cases,
    }


def _package_markdown(public_data: Mapping[str, object]) -> str:
    lines = [
        "# RQ2 Synthetic V2 Expert Review Package",
        "",
        "## Purpose",
        "",
        "Assess the plausibility and practical quality of anonymous concept",
        "orderings for controlled synthetic Web Development learner profiles.",
        "All candidates within a case contain the same weak concepts.",
        "",
        "## Required Reading",
        "",
        "1. `EXPERT_REVIEW_INSTRUCTIONS.md`",
        "2. `EXPERT_RATING_RUBRIC.md`",
        "3. `CONCEPT_GLOSSARY.md`",
        "4. `DOMAIN_REFERENCE.md`",
        "",
        "Complete the CSV forms in `expert_forms/`. In each path-rating row,",
        "rate path quality first and traceability afterward.",
        "",
    ]
    for case in public_data["cases"]:
        lines.extend(
            [
                f"## Case {case['case_id']}",
                "",
                "**Controlled simulated learner profile. This is not a real learner outcome.**",
                "",
                "Mastery below 0.50 is treated as weak. All candidate paths contain",
                "the same weak-concept membership; judge their ordering.",
                "",
                "### Weak Concepts",
                "",
                "| Concept | Mastery | Evidence count | Root-gap annotation |",
                "| --- | ---: | ---: | --- |",
            ]
        )
        if case["weak_concepts"]:
            for item in case["weak_concepts"]:
                lines.append(
                    f"| {item['concept_id']} - {item['concept_name']} | {item['mastery']:.4f} | "
                    f"{item['evidence_count']} | {'Yes' if item['root_gap'] else 'No'} |"
                )
        else:
            lines.append("| None | n/a | n/a | n/a |")
        lines.append("")
        for candidate in case["candidate_paths"]:
            lines.extend(
                [
                    f"### {candidate['path_label']}",
                    "",
                    f"Path length: **{candidate['path_length']}**",
                    "",
                ]
            )
            if candidate["ordered_concepts"]:
                for item in candidate["ordered_concepts"]:
                    lines.append(f"{item['position']}. {item['concept_id']} - {item['concept_name']}")
            else:
                lines.append("_Empty path: no concept met the weak threshold._")
            lines.extend(
                [
                    "",
                    "Ratings (1-5): Appropriateness ___ | Prerequisite ordering ___ | Personalization ___ | Efficiency ___ | Usefulness ___ | Overall quality ___",
                    "",
                    "Path comment: ________________________________________________",
                    "",
                ]
            )
        lines.extend(
            [
                "### Case Preference",
                "",
                "Preferred path (A/B/C/TIE/NONE): ___  Confidence (1-5): ___",
                "",
                "For SYN2-041 only - no path needed (YES/NO): ___",
                "",
                "Case comment: _________________________________________________",
                "",
                "### Separate Traceability Review",
                "",
                "Complete only after path-quality ratings. The sample uses common",
                "fields: synthetic response evidence count, mastery estimate, weak/root",
                "annotation, and final position. Private ordering rationale is withheld",
                "to preserve anonymity.",
                "",
            ]
        )
        for candidate in case["candidate_paths"]:
            lines.append(f"**{candidate['path_label']} trace sample**")
            lines.append("")
            if candidate["common_trace_sample"]:
                lines.append("| Position | Concept | Mastery | Evidence | Weak | Root gap |")
                lines.append("| ---: | --- | ---: | ---: | --- | --- |")
                for item in candidate["common_trace_sample"]:
                    lines.append(
                        f"| {item['position']} | {item['concept_id']} - {item['concept_name']} | "
                        f"{item['mastery']:.4f} | {item['evidence_count']} | Yes | "
                        f"{'Yes' if item['root_gap'] else 'No'} |"
                    )
            else:
                lines.append("No recommendation trace exists because the path is empty.")
            lines.extend(
                [
                    "",
                    "Trace clarity (1-5): ___  Trace sufficiency (1-5): ___",
                    "",
                    "Trace comment: _______________________________________________",
                    "",
                ]
            )
    return "\n".join(lines) + "\n"


def _raw_return_policy() -> str:
    return """# Raw Expert Return Policy

- Completed files become immutable immediately upon receipt.
- Hash every original returned file before inspection or transformation.
- Never clean, normalize, rename fields, or fill blanks in place.
- Create separate analysis copies and retain a source-to-copy manifest.
- Reviewer identities may remain pseudonymous.
- No rating may be invented or completed by Codex, an LLM, or another person.
- Missing values and reviewer disagreements must remain visible.
- Keep the private blinding key closed until both raw returns are frozen and completeness validation passes.
- If reviewer qualification is later judged insufficient, preserve the return as `PILOT` evidence instead of deleting it.
- Any later exclusion or correction requires a documented, versioned decision without modifying the raw return.
"""


def _write_forms(base: Path) -> dict[str, int]:
    counts: dict[str, int] = {}
    expected_names: set[str] = set()
    for reviewer in ("EXP-01", "EXP-02"):
        rows = build_form_rows(reviewer, CASE_IDS)
        for form_name, form_rows in rows.items():
            path = base / f"{reviewer}_{form_name}.csv"
            _write_csv(path, form_rows)
            counts[path.name] = len(form_rows)
            expected_names.add(path.name)
    for stale in base.glob("*.csv"):
        if stale.name not in expected_names:
            stale.unlink()
    return counts


def _copy_public_files(source: Path, distribution: Path) -> None:
    distribution.mkdir(parents=True, exist_ok=True)
    unexpected = [
        path for path in distribution.rglob("*")
        if path.is_file() and path.name != "RQ2_SYNTHETIC_V2_EXPERT_REVIEW_PACKAGE.zip"
        and path.relative_to(distribution).as_posix()
        not in set(PUBLIC_FILENAMES)
        and not path.relative_to(distribution).as_posix().startswith("expert_forms/")
    ]
    if unexpected:
        raise ExpertPackageError(f"unexpected stale distribution files: {unexpected}")
    for name in PUBLIC_FILENAMES:
        (distribution / name).write_bytes((source / name).read_bytes())
    source_forms = source / "expert_forms"
    target_forms = distribution / "expert_forms"
    target_forms.mkdir(parents=True, exist_ok=True)
    source_names = {path.name for path in source_forms.glob("*.csv")}
    for stale in target_forms.glob("*.csv"):
        if stale.name not in source_names:
            stale.unlink()
    for path in sorted(source_forms.glob("*.csv")):
        (target_forms / path.name).write_bytes(path.read_bytes())


def _scan_distribution(distribution: Path) -> dict[str, object]:
    findings: list[dict[str, str]] = []
    private_markers: list[dict[str, str]] = []
    files = [
        path for path in distribution.rglob("*")
        if path.is_file() and path.suffix.lower() != ".zip"
    ]
    for path in files:
        text = path.read_text(encoding="utf-8")
        for token in scan_text_for_identity_leakage(text):
            findings.append({"file": path.relative_to(distribution).as_posix(), "token": token})
        for marker in ("BLINDING_KEY", "method_to_label", "label_to_method"):
            if marker in text:
                private_markers.append({"file": path.relative_to(distribution).as_posix(), "marker": marker})
    return {
        "scanned_file_count": len(files),
        "method_identity_leakage_count": len(findings),
        "unblinded_method_token_count": len(findings),
        "blinding_key_leakage_count": len(private_markers),
        "method_identity_findings": findings,
        "blinding_key_findings": private_markers,
    }


def _write_deterministic_zip(distribution: Path) -> Path:
    zip_path = distribution / "RQ2_SYNTHETIC_V2_EXPERT_REVIEW_PACKAGE.zip"
    members = sorted(
        path for path in distribution.rglob("*")
        if path.is_file() and path != zip_path
    )
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for path in members:
            info = zipfile.ZipInfo(path.relative_to(distribution).as_posix())
            info.date_time = (2026, 9, 1, 0, 0, 0)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            archive.writestr(info, path.read_bytes())
    return zip_path


def build_package(root: Path, output: Path) -> dict[str, object]:
    source_before, audited_expected = _preflight_sources(root)
    execution = root / "final_research" / "rq2_synthetic_v2" / "execution"
    learners = _read_jsonl(execution / "learner_states.jsonl")
    paths = _read_jsonl(execution / "student_paths.jsonl")
    graph = json.loads(
        (root / "final_research" / "rq2" / "adjudicated" / "knowledge_graph_adjudicated.json").read_text(encoding="utf-8")
    )
    concepts, hard_edges = _concept_data(graph)

    selected = json.loads((execution / "SELECTED_CASES_FREEZE.json").read_text(encoding="utf-8"))
    selected_ids = tuple(
        str(item["learner_id"]) if isinstance(item, Mapping) else str(item)
        for item in selected["selected_cases"]
    )
    if selected_ids != CASE_IDS:
        raise ExpertPackageError(f"selected cases differ from frozen order: {selected_ids}")

    path_lookup = {
        (str(row["learner_id"]), str(row["method"])): list(row["path"])
        for row in paths
    }
    for case_id in CASE_IDS:
        memberships = [set(path_lookup[(case_id, method)]) for method in METHODS]
        if not memberships[0] == memberships[1] == memberships[2]:
            raise ExpertPackageError(f"candidate membership differs for {case_id}")

    assignments = build_balanced_blinding(CASE_IDS)
    private_dir = output / "private"
    private_dir.mkdir(parents=True, exist_ok=True)
    key_payload = {
        "package_version": PACKAGE_VERSION,
        "private": True,
        "blinding_seed": BLINDING_SEED,
        "assignments": {
            case_id: {
                "method_to_label": assignments[case_id],
                "label_to_method": {label: method for method, label in assignments[case_id].items()},
            }
            for case_id in CASE_IDS
        },
    }
    key_path = private_dir / "BLINDING_KEY.json"
    _write_json(key_path, key_payload)
    key_hash = sha256_file(key_path)

    public_data = _public_cases(learners, paths, concepts, assignments)
    output.mkdir(parents=True, exist_ok=True)
    public_contents = {
        "EXPERT_REVIEW_INSTRUCTIONS.md": _instructions(),
        "EXPERT_RATING_RUBRIC.md": _rubric(),
        "CONCEPT_GLOSSARY.md": _glossary(concepts),
        "DOMAIN_REFERENCE.md": _domain_reference(concepts, hard_edges),
        "EXPERT_REVIEW_PACKAGE.md": _package_markdown(public_data),
    }
    for filename, content in public_contents.items():
        (output / filename).write_text(content, encoding="utf-8")
    _write_json(output / "EXPERT_CASES_BLINDED.json", public_data)
    (output / "RAW_EXPERT_RETURN_POLICY.md").write_text(_raw_return_policy(), encoding="utf-8")
    form_counts = _write_forms(output / "expert_forms")

    distribution = output / "distribution"
    _copy_public_files(output, distribution)
    leakage = _scan_distribution(distribution)
    if leakage["method_identity_leakage_count"] or leakage["blinding_key_leakage_count"]:
        raise ExpertPackageError(f"public distribution leaks private identity: {leakage}")

    zip_path = _write_deterministic_zip(distribution)
    with zipfile.ZipFile(zip_path, "r") as archive:
        zip_names = archive.namelist()
        if any("private" in name.lower() or "blinding_key" in name.lower() for name in zip_names):
            raise ExpertPackageError("distribution ZIP contains a private path")

    public_json = json.loads((distribution / "EXPERT_CASES_BLINDED.json").read_text(encoding="utf-8"))
    case_count = len(public_json["cases"])
    path_count = sum(len(case["candidate_paths"]) for case in public_json["cases"])
    if case_count != 10 or path_count != 30 or any(len(case["candidate_paths"]) != 3 for case in public_json["cases"]):
        raise ExpertPackageError("public case/path count contract failed")

    balance = {
        method: dict(
            Counter(assignments[case_id][method] for case_id in CASE_IDS)
        )
        for method in METHODS
    }
    for method, counts in balance.items():
        values = [counts.get(label, 0) for label in PATH_LABELS]
        if max(values) - min(values) > 1:
            raise ExpertPackageError(f"unbalanced labels for {method}: {counts}")

    source_after = {relative: sha256_file(root / relative) for relative in source_before}
    changed_sources = [relative for relative in source_before if source_before[relative] != source_after[relative]]
    if changed_sources:
        raise ExpertPackageError(f"Step 07S/07A source changed during package build: {changed_sources}")

    distribution_files = [
        path for path in distribution.rglob("*")
        if path.is_file() and path != zip_path
    ]
    public_hashes = {
        path.relative_to(distribution).as_posix(): sha256_file(path)
        for path in sorted(distribution_files, key=lambda item: item.as_posix())
    }
    form_hashes = {
        path.relative_to(output).as_posix(): sha256_file(path)
        for path in sorted((output / "expert_forms").glob("*.csv"))
    }
    request_path = Path(
        "artifacts/local"
        "STEP_08S_BUILD_BLINDED_EXPERT_REVIEW_PACKAGE_FAST_FINISH_CODEX_REQUEST.md"
    )
    manifest = {
        "package_version": PACKAGE_VERSION,
        "status": "WAITING_HUMAN",
        "evidence_class": "CONTROLLED_SYNTHETIC_ALGORITHMIC_EVIDENCE",
        "git_revision": _git_revision(root),
        "request": {"path": str(request_path), "sha256": sha256_file(request_path)},
        "implementation": {
            "generator": {
                "path": "research_plan/final_experiments/rq2_expert_review_package.py",
                "sha256": sha256_file(Path(__file__)),
            },
            "contract_test": {
                "path": "research_plan/final_experiments/test_rq2_expert_review_package.py",
                "sha256": sha256_file(
                    root / "research_plan" / "final_experiments" / "test_rq2_expert_review_package.py"
                ),
            },
        },
        "source_artifact_hashes_before": source_before,
        "source_artifact_hashes_after": source_after,
        "source_artifacts_unchanged": not changed_sources,
        "selected_case_freeze_hash": source_before[
            "final_research/rq2_synthetic_v2/execution/SELECTED_CASES_FREEZE.json"
        ],
        "step07a_audit_report": {
            "path": "STEP_07A_RQ2_PATH_SEMANTICS_AND_METRIC_AUDIT_REPORT.md",
            "sha256": source_before["STEP_07A_RQ2_PATH_SEMANTICS_AND_METRIC_AUDIT_REPORT.md"],
            "outcome": "VALID_BUT_METRIC_LABELS_MISLEADING",
        },
        "blinding": {
            "seed": BLINDING_SEED,
            "key_sha256": key_hash,
            "private_key_path": "private/BLINDING_KEY.json",
            "method_label_balance": balance,
            "maximum_imbalance_per_method": 1,
            "actual_mapping_exposed_publicly": False,
        },
        "public_package_file_hashes": public_hashes,
        "expert_form_hashes": form_hashes,
        "form_row_counts": form_counts,
        "case_count": case_count,
        "paths_per_case": 3,
        "total_candidate_paths": path_count,
        "expert_count": 2,
        "fabricated_rating_count": 0,
        "leakage_scan": leakage,
        "distribution_zip": {
            "path": zip_path.relative_to(output).as_posix(),
            "sha256": sha256_file(zip_path),
            "member_count": len(zip_names),
        },
        "authorization": {
            "human_verify_required": True,
            "expert_distribution_authorized": False,
            "expert_ratings_collected": False,
            "expert_analysis_authorized": False,
            "rq2_closed": False,
        },
        "audited_expected_hash_count": len(audited_expected),
    }
    _write_json(output / "EXPERT_PACKAGE_MANIFEST.json", manifest)
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("final_research/rq2_synthetic_v2/expert_review"),
    )
    args = parser.parse_args()
    root = args.root.resolve()
    output = args.output if args.output.is_absolute() else root / args.output
    manifest = build_package(root, output)
    print(
        json.dumps(
            {
                "status": manifest["status"],
                "case_count": manifest["case_count"],
                "path_count": manifest["total_candidate_paths"],
                "form_row_counts": manifest["form_row_counts"],
                "method_label_balance": manifest["blinding"]["method_label_balance"],
                "leakage_scan": manifest["leakage_scan"],
                "zip": manifest["distribution_zip"],
            },
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
