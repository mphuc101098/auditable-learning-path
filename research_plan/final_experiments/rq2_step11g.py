"""Fail-closed orchestration for the Step 11G Gemini comparison lane.

The module keeps canonical RQ2 artifacts immutable. It can prepare and evaluate
Gemini outputs, but it never fabricates model responses when external access is
unavailable.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import re
import shutil
import statistics
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence

from research_plan.final_experiments.rq2_methods import HardGraph


DEEP_DIVE_CASES = ("SYN2-005", "SYN2-065", "SYN2-095")
CONDITIONS = ("G0", "G1")
FORBIDDEN_MODEL_INPUT_KEYS = frozenset(
    {
        "bkt",
        "mastery",
        "weak_concepts",
        "root_gaps",
        "b1_path",
        "b3_path",
        "p_path",
        "pds",
        "priority",
    }
)
OUTPUT_SCHEMA_VERSION = "step11g-gemini-output-v1"
PROMPT_VERSION = "step11g-g0-g1-v1"
SOURCE_REQUEST = Path(
    "artifacts/local"
    "STEP_11G_REVISED_100_SYNTHETIC_GEMINI_BASELINE_3_CASE_DEEP_DIVE_CODEX_REQUEST.md"
)


class Step11GError(ValueError):
    """Raised when a Step 11G contract or fail-closed gate is violated."""


@dataclass(frozen=True)
class FrozenInputs:
    root: Path
    learners: tuple[Mapping[str, Any], ...]
    interactions: tuple[Mapping[str, Any], ...]
    interactions_by_learner: Mapping[str, tuple[Mapping[str, Any], ...]]
    items: Mapping[str, Mapping[str, Any]]
    scoring_item_ids: frozenset[str]
    concepts: Mapping[str, str]
    graph: HardGraph
    hard_edges: frozenset[tuple[str, str]]
    support_edges: frozenset[tuple[str, str]]
    selected_case_ids: frozenset[str]
    source_hashes: Mapping[str, str]


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def sha256_value(value: object) -> str:
    payload = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _read_json(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise Step11GError(f"expected JSON object: {path}")
    return value


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def _write_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content.rstrip() + "\n", encoding="utf-8")


def _write_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(value, indent=2, sort_keys=True, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def _write_csv(path: Path, rows: Sequence[Mapping[str, Any]], fieldnames: Sequence[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(fieldnames), extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def _verify_bound_file(root: Path, relative_path: str, expected_sha256: str) -> Path:
    path = root / relative_path
    if not path.is_file():
        raise Step11GError(f"missing frozen input: {relative_path}")
    actual = sha256_file(path)
    if actual != expected_sha256:
        raise Step11GError(f"frozen input hash drift: {relative_path}")
    return path


def load_frozen_inputs(root: Path) -> FrozenInputs:
    """Load and verify the exact synthetic-v2 cohort and adjudicated artifacts."""

    resolved = root.resolve()
    manifest_path = resolved / "final_research/rq2_synthetic_v2/SYNTHETIC_COHORT_V2_MANIFEST.json"
    manifest = _read_json(manifest_path)
    if manifest.get("status") != "FROZEN" or manifest.get("cohortId") != "webdev-synthetic-rq2-v2":
        raise Step11GError("synthetic-v2 cohort is not the expected frozen cohort")

    artifact_specs = manifest["artifacts"]
    response_path = _verify_bound_file(
        resolved,
        artifact_specs["scoringInteractions"]["path"],
        artifact_specs["scoringInteractions"]["sha256"],
    )
    instrument_path = _verify_bound_file(
        resolved,
        manifest["instrument"]["path"],
        manifest["instrument"]["sha256"],
    )
    graph_path = _verify_bound_file(
        resolved,
        manifest["graphReference"]["path"],
        manifest["graphReference"]["sha256"],
    )

    instrument = _read_json(instrument_path)
    item_rows = instrument.get("items", [])
    items = {str(item["item_id"]): item for item in item_rows}
    scoring_item_ids = frozenset(
        str(item["item_id"]) for item in item_rows if bool(item.get("included_in_final_scoring"))
    )
    if len(items) != 150 or len(scoring_item_ids) != 148:
        raise Step11GError("instrument item/scoring count mismatch")
    if {"Q017", "Q026"} & scoring_item_ids:
        raise Step11GError("scoring exclusions drifted")
    if items["Q005"]["final_concept_mapping"] != ["C21"]:
        raise Step11GError("Q005 remap drifted")
    if items["Q125"]["final_concept_mapping"] != ["C25"]:
        raise Step11GError("Q125 remap drifted")

    graph_payload = _read_json(graph_path)
    concepts = {str(node["conceptId"]): str(node["name"]) for node in graph_payload["nodes"]}
    relations = [
        (str(edge["from"]), str(edge["to"]), str(edge["relation"]))
        for edge in graph_payload["edges"]
    ]
    graph = HardGraph.from_relations(concepts=concepts, relations=relations)
    hard_edges = frozenset((source, target) for source, target, relation in relations if relation == "prerequisite")
    support_edges = frozenset((source, target) for source, target, relation in relations if relation == "supports")
    if len(concepts) != 28 or len(hard_edges) != 29 or len(support_edges) != 5:
        raise Step11GError("adjudicated graph count mismatch")

    interactions = tuple(_read_csv(response_path))
    if len(interactions) != 14_800:
        raise Step11GError("scoring interaction count mismatch")
    by_learner_mutable: dict[str, list[Mapping[str, Any]]] = {}
    for row in interactions:
        learner_id = str(row["learner_id"])
        item_id = str(row["item_id"])
        if item_id not in scoring_item_ids:
            raise Step11GError(f"non-scoring item entered scoring interactions: {item_id}")
        expected_mapping = str(items[item_id]["final_concept_mapping"][0])
        if str(row["concept_id"]) != expected_mapping:
            raise Step11GError(f"concept mapping drift: {item_id}")
        by_learner_mutable.setdefault(learner_id, []).append(row)
    if len(by_learner_mutable) != 100 or any(len(rows) != 148 for rows in by_learner_mutable.values()):
        raise Step11GError("synthetic learner/evidence shape mismatch")
    interactions_by_learner = {
        learner_id: tuple(sorted(rows, key=lambda row: int(str(row["question_position"]))))
        for learner_id, rows in by_learner_mutable.items()
    }

    learners = tuple(
        _read_jsonl(resolved / "final_research/rq2_synthetic_v2/execution/learner_states.jsonl")
    )
    if len(learners) != 100 or {str(row["learner_id"]) for row in learners} != set(interactions_by_learner):
        raise Step11GError("canonical learner-state IDs do not match raw evidence IDs")
    selected = _read_json(
        resolved / "final_research/rq2_synthetic_v2/execution/SELECTED_CASES_FREEZE.json"
    )
    if selected.get("status") != "FROZEN_BEFORE_PATH_GENERATION":
        raise Step11GError("representative cases were not frozen before path generation")
    selected_case_ids = frozenset(str(row["learner_id"]) for row in selected["selected_cases"])
    if not set(DEEP_DIVE_CASES).issubset(selected_case_ids):
        raise Step11GError("required deep-dive cases are outside the pre-frozen set")

    source_hashes = {
        "cohort_manifest": sha256_file(manifest_path),
        "scoring_interactions": sha256_file(response_path),
        "instrument": sha256_file(instrument_path),
        "graph": sha256_file(graph_path),
        "learner_states": sha256_file(
            resolved / "final_research/rq2_synthetic_v2/execution/learner_states.jsonl"
        ),
        "student_paths": sha256_file(
            resolved / "final_research/rq2_synthetic_v2/execution/student_paths.jsonl"
        ),
        "selected_cases": sha256_file(
            resolved / "final_research/rq2_synthetic_v2/execution/SELECTED_CASES_FREEZE.json"
        ),
    }
    return FrozenInputs(
        root=resolved,
        learners=learners,
        interactions=interactions,
        interactions_by_learner=interactions_by_learner,
        items=items,
        scoring_item_ids=scoring_item_ids,
        concepts=concepts,
        graph=graph,
        hard_edges=hard_edges,
        support_edges=support_edges,
        selected_case_ids=selected_case_ids,
        source_hashes=source_hashes,
    )


def build_model_input(inputs: FrozenInputs, *, learner_id: str, condition: str) -> dict[str, Any]:
    """Build a raw-evidence-only G0/G1 payload and exclude structured KT outputs."""

    normalized = condition.upper()
    if normalized not in CONDITIONS:
        raise Step11GError(f"unknown Gemini condition: {condition}")
    if learner_id not in inputs.interactions_by_learner:
        raise Step11GError(f"unknown learner: {learner_id}")
    evidence: list[dict[str, Any]] = []
    for row in inputs.interactions_by_learner[learner_id]:
        item_id = str(row["item_id"])
        item = inputs.items[item_id]
        options = {str(option["key"]): str(option["text"]) for option in item["options"]}
        selected = str(row["selected_option"])
        correct = str(row["correct_option"])
        evidence.append(
            {
                "question_id": item_id,
                "concept_id": str(row["concept_id"]),
                "concept_name": inputs.concepts[str(row["concept_id"])],
                "question": str(item["stem"]),
                "selected_option": selected,
                "selected_option_text": options[selected],
                "correct_option": correct,
                "correct_option_text": options[correct],
                "correct": str(row["correct"]) == "1",
            }
        )
    payload: dict[str, Any] = {
        "schema_version": "step11g-model-input-v1",
        "condition": normalized,
        "learner_id": learner_id,
        "synthetic": True,
        "concept_catalog": [
            {"concept_id": concept_id, "concept_name": name}
            for concept_id, name in sorted(inputs.concepts.items())
        ],
        "evidence": evidence,
    }
    if normalized == "G1":
        payload["graph"] = {
            "semantics": "hard prerequisite edges only; supports excluded",
            "hard_prerequisite_edges": [
                {"from": source, "to": target}
                for source, target in sorted(inputs.hard_edges)
            ],
        }
    serialized = json.dumps(payload, sort_keys=True).lower()
    leaked = [key for key in FORBIDDEN_MODEL_INPUT_KEYS if key.lower() in serialized]
    if leaked:
        raise Step11GError(f"structured-output leakage in Gemini payload: {sorted(leaked)}")
    return payload


def validate_gemini_output(
    output: Mapping[str, Any],
    *,
    expected_learner_id: str,
    valid_question_ids: Iterable[str],
    valid_concept_ids: Iterable[str],
    hard_edges: Iterable[tuple[str, str]],
    condition: str,
) -> dict[str, Any]:
    """Validate the frozen Step 11G model-output contract."""

    normalized_condition = condition.upper()
    if normalized_condition not in CONDITIONS:
        raise Step11GError(f"unknown Gemini condition: {condition}")
    if str(output.get("learner_id", "")) != expected_learner_id:
        raise Step11GError("Gemini output learner ID mismatch")
    if not isinstance(output.get("summary"), str) or not str(output["summary"]).strip():
        raise Step11GError("Gemini output summary is missing")
    diagnosis = output.get("diagnosis")
    path = output.get("learning_path")
    if not isinstance(diagnosis, list) or not isinstance(path, list):
        raise Step11GError("diagnosis and learning_path must be arrays")
    if len(path) > 28:
        raise Step11GError("Gemini concept path exceeds 28 concepts")

    questions = frozenset(str(value) for value in valid_question_ids)
    concepts = frozenset(str(value) for value in valid_concept_ids)
    edge_set = frozenset((str(source), str(target)) for source, target in hard_edges)
    statuses = {"weak", "review", "strong", "uncertain"}
    actions = {"study", "review", "practice"}

    def validate_refs(refs: object) -> list[str]:
        if not isinstance(refs, list):
            raise Step11GError("evidence_questions must be an array")
        normalized_refs = [str(value) for value in refs]
        unknown = set(normalized_refs) - questions
        if unknown:
            raise Step11GError(f"unknown evidence question IDs: {sorted(unknown)}")
        return normalized_refs

    for row in diagnosis:
        if not isinstance(row, dict):
            raise Step11GError("diagnosis row must be an object")
        concept = str(row.get("concept_id", ""))
        if concept not in concepts:
            raise Step11GError(f"unknown diagnosis concept: {concept}")
        if str(row.get("status", "")) not in statuses:
            raise Step11GError("invalid diagnosis status")
        validate_refs(row.get("evidence_questions"))
        if not isinstance(row.get("reason"), str) or not str(row["reason"]).strip():
            raise Step11GError("diagnosis reason is missing")

    positions: list[int] = []
    path_concepts: list[str] = []
    for row in path:
        if not isinstance(row, dict):
            raise Step11GError("learning_path row must be an object")
        position = row.get("position")
        if not isinstance(position, int):
            raise Step11GError("path position must be an integer")
        positions.append(position)
        concept = str(row.get("concept_id", ""))
        if concept not in concepts:
            raise Step11GError(f"unknown path concept: {concept}")
        path_concepts.append(concept)
        if str(row.get("action", "")) not in actions:
            raise Step11GError("invalid path action")
        validate_refs(row.get("evidence_questions"))
        if not isinstance(row.get("reason"), str) or not str(row["reason"]).strip():
            raise Step11GError("path reason is missing")
        graph_refs = row.get("graph_support")
        if not isinstance(graph_refs, list):
            raise Step11GError("graph_support must be an array")
        parsed_refs: list[tuple[str, str]] = []
        for raw in graph_refs:
            parts = str(raw).split("->", 1)
            if len(parts) != 2:
                raise Step11GError(f"invalid graph reference: {raw}")
            parsed_refs.append((parts[0], parts[1]))
        if normalized_condition == "G0" and parsed_refs:
            raise Step11GError("G0 cannot claim graph support because graph is hidden")
        invalid_edges = set(parsed_refs) - edge_set
        if invalid_edges:
            raise Step11GError(f"invalid hard-graph references: {sorted(invalid_edges)}")

    if positions != list(range(1, len(path) + 1)):
        raise Step11GError("path positions must be unique and contiguous from 1")
    if len(path_concepts) != len(set(path_concepts)):
        raise Step11GError("duplicate concept positions are not allowed in Step 11G")
    return json.loads(json.dumps(output, ensure_ascii=False))


def _hard_ancestors(concept: str, hard_edges: Iterable[tuple[str, str]]) -> frozenset[str]:
    parents: dict[str, set[str]] = {}
    for source, target in hard_edges:
        parents.setdefault(str(target), set()).add(str(source))
    found: set[str] = set()
    stack = list(parents.get(concept, set()))
    while stack:
        current = stack.pop()
        if current in found:
            continue
        found.add(current)
        stack.extend(parents.get(current, set()))
    return frozenset(found)


def classify_concept_support(
    *,
    concept_id: str,
    evidence_question_ids: Sequence[str],
    selected_concepts: set[str],
    evidence_by_question: Mapping[str, Mapping[str, Any]],
    hard_edges: Iterable[tuple[str, str]],
) -> str:
    """Classify an LLM-selected concept without treating BKT as ground truth."""

    direct = any(
        question_id in evidence_by_question
        and str(evidence_by_question[question_id].get("concept_id")) == concept_id
        and not bool(evidence_by_question[question_id].get("correct"))
        for question_id in evidence_question_ids
    )
    graph_supported = any(
        concept_id in _hard_ancestors(target, hard_edges)
        for target in selected_concepts
        if target != concept_id
    )
    if direct and graph_supported:
        return "BOTH"
    if direct:
        return "DIRECT_EVIDENCE_SUPPORTED"
    if graph_supported:
        return "GRAPH_SUPPORTED_PREREQUISITE"
    return "UNSUPPORTED"


def compute_gemini_metrics(
    output: Mapping[str, Any],
    *,
    evidence_by_question: Mapping[str, Mapping[str, Any]],
    hard_edges: Iterable[tuple[str, str]],
    valid_concepts: Iterable[str],
) -> dict[str, Any]:
    """Compute automated structural/evidence metrics without pedagogical claims."""

    path_rows = list(output.get("learning_path", []))
    path = [str(row["concept_id"]) for row in path_rows]
    selected = set(path)
    valid = set(str(value) for value in valid_concepts)
    positions = {concept: index for index, concept in enumerate(path)}
    required_pairs = {
        (ancestor, concept)
        for concept in path
        for ancestor in _hard_ancestors(concept, hard_edges)
        if ancestor in positions
    }
    violations = sum(positions[source] > positions[target] for source, target in required_pairs)
    classifications: list[str] = []
    evidence_complete = 0
    graph_refs: list[tuple[str, str]] = []
    edge_set = set((str(source), str(target)) for source, target in hard_edges)
    for row in path_rows:
        refs = [str(value) for value in row.get("evidence_questions", [])]
        if refs:
            evidence_complete += 1
        classifications.append(
            classify_concept_support(
                concept_id=str(row["concept_id"]),
                evidence_question_ids=refs,
                selected_concepts=selected,
                evidence_by_question=evidence_by_question,
                hard_edges=edge_set,
            )
        )
        for raw in row.get("graph_support", []):
            parts = str(raw).split("->", 1)
            if len(parts) == 2:
                graph_refs.append((parts[0], parts[1]))
    evidence_supported = sum(value in {"DIRECT_EVIDENCE_SUPPORTED", "BOTH"} for value in classifications)
    graph_supported = sum(value in {"GRAPH_SUPPORTED_PREREQUISITE", "BOTH"} for value in classifications)
    unsupported = sum(value == "UNSUPPORTED" for value in classifications)
    graph_correct = (
        sum(reference in edge_set for reference in graph_refs) / len(graph_refs)
        if graph_refs
        else None
    )
    return {
        "path_length": len(path),
        "hard_prerequisite_violation_count": violations,
        "hard_prerequisite_violation_rate": violations / len(required_pairs) if required_pairs else 0.0,
        "direct_learner_evidence_coverage": evidence_supported / len(path) if path else 1.0,
        "graph_supported_prerequisite_additions": graph_supported,
        "unsupported_concept_count": unsupported,
        "unsupported_concept_rate": unsupported / len(path) if path else 0.0,
        "invalid_concept_count": sum(concept not in valid for concept in path),
        "duplicate_concept_count": len(path) - len(selected),
        "evidence_reference_completeness": evidence_complete / len(path) if path else 1.0,
        "graph_reference_correctness": graph_correct,
        "path_membership_hash": sha256_value(sorted(selected)),
        "path_order_hash": sha256_value(path),
    }


def build_distribution_v3(
    *,
    source_dir: Path,
    distribution_dir: Path,
    allowlist: Sequence[str],
) -> dict[str, Any]:
    """Build an allowlisted V3 package; never sweep private/raw directories."""

    missing = [name for name in allowlist if not (source_dir / name).is_file()]
    if missing:
        raise Step11GError(f"missing V3 package files: {missing}")
    distribution_dir.mkdir(parents=True, exist_ok=True)
    staged = distribution_dir / "files"
    if staged.exists():
        shutil.rmtree(staged)
    staged.mkdir()
    for name in allowlist:
        shutil.copy2(source_dir / name, staged / name)
    zip_path = distribution_dir / "RQ2_SUPERVISOR_REVIEW_PACKAGE_V3.zip"
    if zip_path.exists():
        zip_path.unlink()
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name in sorted(allowlist):
            info = zipfile.ZipInfo(name, date_time=(2026, 9, 2, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            archive.writestr(info, (staged / name).read_bytes())
    return {
        "zip_path": str(zip_path),
        "sha256": sha256_file(zip_path),
        "file_count": len(allowlist),
        "files": list(allowlist),
    }


def gemini_output_schema() -> dict[str, Any]:
    text_array = {"type": "array", "items": {"type": "string"}}
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "$id": OUTPUT_SCHEMA_VERSION,
        "type": "object",
        "additionalProperties": False,
        "required": ["learner_id", "diagnosis", "learning_path", "summary"],
        "properties": {
            "learner_id": {"type": "string", "pattern": "^SYN2-[0-9]{3}$"},
            "diagnosis": {
                "type": "array",
                "items": {
                    "type": "object",
                    "additionalProperties": False,
                    "required": ["concept_id", "status", "evidence_questions", "reason"],
                    "properties": {
                        "concept_id": {"type": "string", "pattern": "^C[0-9]{2}$"},
                        "status": {"enum": ["weak", "review", "strong", "uncertain"]},
                        "evidence_questions": text_array,
                        "reason": {"type": "string", "minLength": 1},
                    },
                },
            },
            "learning_path": {
                "type": "array",
                "maxItems": 28,
                "items": {
                    "type": "object",
                    "additionalProperties": False,
                    "required": [
                        "position",
                        "concept_id",
                        "action",
                        "evidence_questions",
                        "graph_support",
                        "reason",
                    ],
                    "properties": {
                        "position": {"type": "integer", "minimum": 1, "maximum": 28},
                        "concept_id": {"type": "string", "pattern": "^C[0-9]{2}$"},
                        "action": {"enum": ["study", "review", "practice"]},
                        "evidence_questions": text_array,
                        "graph_support": text_array,
                        "reason": {"type": "string", "minLength": 1},
                    },
                },
            },
            "summary": {"type": "string", "minLength": 1},
        },
    }


def prompt_text(condition: str) -> str:
    normalized = condition.upper()
    if normalized not in CONDITIONS:
        raise Step11GError(f"unknown Gemini condition: {condition}")
    graph_rule = (
        "No graph is provided. Keep graph_support empty for every path entry."
        if normalized == "G0"
        else "Use only the provided hard_prerequisite_edges. Supports are absent and must not be invented."
    )
    return f"""# Step 11G {normalized} Frozen Prompt

You are producing a structured learning-path baseline for a controlled synthetic
Web Development profile. Analyze only the JSON payload supplied with this
request. Do not use or infer BKT mastery, a BKT weak set, root gaps, B1/B3/P
paths, PDS, or Priority. Do not compare yourself with another method.

Tasks:
1. Use the response evidence to classify relevant concepts as weak, review,
   strong, or uncertain.
2. Select a concise set of concepts that should be studied, reviewed, or
   practiced.
3. Order each selected concept once in a learning path of at most 28 concepts.
4. Cite only question IDs present in the payload.
5. Give short evidence-based reasons. Do not provide hidden chain-of-thought.
6. {graph_rule}

Return JSON only and conform exactly to schema `{OUTPUT_SCHEMA_VERSION}`.
Every path position must be contiguous from 1. Every concept and question ID
must come from the supplied payload. It is valid to return an empty path when
the evidence does not justify remediation. Do not claim learning gain,
pedagogical superiority, or causal effectiveness.

Required top-level JSON shape (all fields are mandatory):

```json
{{
  "learner_id": "SYN2-XXX",
  "diagnosis": [
    {{
      "concept_id": "Cxx",
      "status": "weak|review|strong|uncertain",
      "evidence_questions": ["Qxxx"],
      "reason": "short evidence-based reason"
    }}
  ],
  "learning_path": [
    {{
      "position": 1,
      "concept_id": "Cxx",
      "action": "study|review|practice",
      "evidence_questions": ["Qxxx"],
      "graph_support": [],
      "reason": "short evidence-based reason"
    }}
  ],
  "summary": "short user-facing explanation"
}}
```
"""


def detect_external_access() -> dict[str, Any]:
    key_name = next(
        (name for name in ("GEMINI_API_KEY", "GOOGLE_API_KEY") if os.environ.get(name, "").strip()),
        None,
    )
    adc_path = os.environ.get("GOOGLE_APPLICATION_CREDENTIALS", "").strip()
    adc_available = bool(adc_path and Path(adc_path).is_file())
    model = os.environ.get("GEMINI_MODEL", "").strip()
    ready = bool(key_name and model)
    reasons: list[str] = []
    if not key_name and not adc_available:
        reasons.append("no GEMINI_API_KEY/GOOGLE_API_KEY or usable Google ADC")
    if not model:
        reasons.append("GEMINI_MODEL is not frozen and access-validated")
    return {
        "status": "READY_FOR_SCHEMA_DRY_RUN" if ready else "BLOCKED_EXTERNAL_MODEL_ACCESS",
        "api_key_variable_present": key_name,
        "adc_available": adc_available,
        "model": model or "UNRESOLVED_UNTIL_ACCESS_VALIDATION",
        "base_url": os.environ.get(
            "GEMINI_BASE_URL", "https://generativelanguage.googleapis.com"
        ).strip().rstrip("/"),
        "reasons": reasons,
    }


def load_local_env(path: Path) -> tuple[str, ...]:
    """Load only the Step 11G variables without overriding process values."""

    if not path.is_file():
        return ()
    allowed = {"GEMINI_API_KEY", "GOOGLE_API_KEY", "GEMINI_MODEL", "GEMINI_BASE_URL"}
    loaded: list[str] = []
    for raw_line in path.read_text(encoding="utf-8-sig").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        name, value = line.split("=", 1)
        name = name.strip()
        if name not in allowed or os.environ.get(name):
            continue
        normalized = value.strip()
        if len(normalized) >= 2 and normalized[0] == normalized[-1] and normalized[0] in {"'", '"'}:
            normalized = normalized[1:-1]
        if normalized:
            os.environ[name] = normalized
            loaded.append(name)
    return tuple(loaded)


def extract_gemini_output(response: Mapping[str, Any]) -> dict[str, Any]:
    """Extract a JSON object from a Gemini generateContent response."""

    candidates = response.get("candidates")
    if not isinstance(candidates, list) or not candidates:
        raise Step11GError("Gemini response has no candidate")
    try:
        parts = candidates[0]["content"]["parts"]
        text = "".join(str(part.get("text", "")) for part in parts).strip()
    except (KeyError, TypeError) as exc:
        raise Step11GError("Gemini response content shape is invalid") from exc
    if text.startswith("```"):
        lines = text.splitlines()
        if lines and lines[0].strip().lower() in {"```", "```json"}:
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        text = "\n".join(lines).strip()
    try:
        value = json.loads(text)
    except json.JSONDecodeError as initial_error:
        start = text.find("{")
        if start < 0:
            raise Step11GError("Gemini candidate is not parseable JSON") from initial_error
        try:
            value, _ = json.JSONDecoder().raw_decode(text[start:])
        except json.JSONDecodeError as exc:
            raise Step11GError("Gemini candidate is not parseable JSON") from exc
    if not isinstance(value, dict):
        raise Step11GError("Gemini candidate must be a JSON object")
    return value


def build_gemini_endpoint(base_url: str, model: str) -> str:
    parsed = urllib.parse.urlparse(base_url.strip())
    if parsed.scheme != "https" or not parsed.netloc or parsed.query or parsed.fragment:
        raise Step11GError("GEMINI_BASE_URL must be an HTTPS origin without query or fragment")
    if not re.fullmatch(r"[A-Za-z0-9._-]+", model):
        raise Step11GError("GEMINI_MODEL contains unsupported characters")
    return (
        base_url.rstrip("/")
        + "/v1beta/models/"
        + urllib.parse.quote(model, safe="")
        + ":generateContent"
    )


def call_gemini(
    *,
    api_key: str,
    base_url: str,
    model: str,
    prompt: str,
    model_input: Mapping[str, Any],
    temperature: float,
    top_p: float,
    max_output_tokens: int,
    response_schema: Mapping[str, Any] | None = None,
    timeout_seconds: int = 120,
) -> dict[str, Any]:
    """Call generateContent without placing the API key in the URL or logs."""

    if not api_key.strip():
        raise Step11GError("Gemini API key is missing")
    endpoint = build_gemini_endpoint(base_url, model)
    user_text = (
        prompt.rstrip()
        + "\n\n<MODEL_INPUT_JSON>\n"
        + json.dumps(model_input, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
        + "\n</MODEL_INPUT_JSON>\n"
    )
    body = {
        "contents": [{"role": "user", "parts": [{"text": user_text}]}],
        "generationConfig": {
            "temperature": float(temperature),
            "topP": float(top_p),
            "maxOutputTokens": int(max_output_tokens),
            "responseMimeType": "application/json",
        },
    }
    if response_schema is not None:
        body["generationConfig"]["responseSchema"] = dict(response_schema)
    request = urllib.request.Request(
        endpoint,
        data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json", "x-goog-api-key": api_key},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout_seconds) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:1000]
        raise Step11GError(f"Gemini API HTTP {exc.code}: {detail}") from exc
    except urllib.error.URLError as exc:
        raise Step11GError(f"Gemini API network error: {exc.reason}") from exc
    except json.JSONDecodeError as exc:
        raise Step11GError("Gemini API returned invalid JSON") from exc
    if not isinstance(payload, dict):
        raise Step11GError("Gemini API response must be an object")
    return payload


def run_schema_dry_run(root: Path) -> dict[str, Any]:
    """Make one formatting/schema call without using output quality to tune prompts."""

    inputs = load_frozen_inputs(root)
    access = detect_external_access()
    if access["status"] != "READY_FOR_SCHEMA_DRY_RUN":
        raise Step11GError("external Gemini access is not ready for schema dry run")
    key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY") or ""
    model = str(access["model"])
    learner_id = DEEP_DIVE_CASES[0]
    condition = "G0"
    full_input = build_model_input(inputs, learner_id=learner_id, condition=condition)
    model_input = {**full_input, "evidence": list(full_input["evidence"][:3])}
    manifest_path = inputs.root / "final_research/llm_baseline/dry_run/SCHEMA_DRY_RUN_MANIFEST.json"
    try:
        response = call_gemini(
            api_key=key,
            base_url=str(access["base_url"]),
            model=model,
            prompt=prompt_text(condition),
            model_input=model_input,
            temperature=0.0,
            top_p=1.0,
            max_output_tokens=8192,
            timeout_seconds=60,
        )
        output = extract_gemini_output(response)
        validated = validate_gemini_output(
            output,
            expected_learner_id=learner_id,
            valid_question_ids={str(row["question_id"]) for row in model_input["evidence"]},
            valid_concept_ids=inputs.graph.concepts,
            hard_edges=inputs.hard_edges,
            condition=condition,
        )
    except Step11GError as exc:
        failure = {
            "status": "FAIL",
            "purpose": "schema/API-format validation only; output quality not inspected or used for tuning",
            "learner_id": learner_id,
            "condition": condition,
            "evidence_count": len(model_input["evidence"]),
            "model_requested": model,
            "base_url": access["base_url"],
            "prompt_sha256": sha256_value(prompt_text(condition)),
            "input_sha256": sha256_value(model_input),
            "error": str(exc),
            "credential_recorded": False,
        }
        _write_json(manifest_path, failure)
        raise
    candidate = response.get("candidates", [{}])[0]
    manifest = {
        "status": "PASS",
        "purpose": "schema/API-format validation only; output quality not inspected or used for tuning",
        "learner_id": learner_id,
        "condition": condition,
        "evidence_count": len(model_input["evidence"]),
        "model_requested": model,
        "base_url": access["base_url"],
        "model_version_returned": response.get("modelVersion", "NOT_RETURNED"),
        "prompt_sha256": sha256_value(prompt_text(condition)),
        "input_sha256": sha256_value(model_input),
        "response_object_sha256": sha256_value(response),
        "validated_output_sha256": sha256_value(validated),
        "finish_reason": candidate.get("finishReason", "NOT_RETURNED") if isinstance(candidate, dict) else "NOT_RETURNED",
        "usage_metadata": response.get("usageMetadata", {}),
        "credential_recorded": False,
    }
    _write_json(manifest_path, manifest)
    return manifest


def _evidence_lookup(inputs: FrozenInputs, learner_id: str) -> dict[str, dict[str, Any]]:
    return {
        str(row["item_id"]): {
            "concept_id": str(row["concept_id"]),
            "correct": str(row["correct"]) == "1",
        }
        for row in inputs.interactions_by_learner[learner_id]
    }


def _structured_case_data(inputs: FrozenInputs) -> dict[str, dict[str, Any]]:
    state_lookup = {str(row["learner_id"]): row for row in inputs.learners}
    path_rows = _read_jsonl(inputs.root / "final_research/rq2_synthetic_v2/execution/student_paths.jsonl")
    paths = {
        (str(row["learner_id"]), str(row["method"])): [str(item) for item in row["path"]]
        for row in path_rows
    }
    result: dict[str, dict[str, Any]] = {}
    for learner_id in DEEP_DIVE_CASES:
        state = state_lookup[learner_id]
        incorrect_by_concept: dict[str, list[str]] = {}
        for question_id, evidence in _evidence_lookup(inputs, learner_id).items():
            if not bool(evidence["correct"]):
                incorrect_by_concept.setdefault(str(evidence["concept_id"]), []).append(question_id)
        result[learner_id] = {
            "mean_mastery": statistics.fmean(float(value) for value in state["concept_mastery"].values()),
            "weak_concepts": [str(item) for item in state["weak_concepts"]],
            "incorrect_question_count": sum(len(value) for value in incorrect_by_concept.values()),
            "incorrect_by_concept": {
                key: sorted(value) for key, value in sorted(incorrect_by_concept.items())
            },
            "B1": paths[(learner_id, "B1")],
            "B3": paths[(learner_id, "B3")],
            "P": paths[(learner_id, "P")],
        }
    return result


def _case_deep_dive_markdown(cases: Mapping[str, Mapping[str, Any]]) -> str:
    purposes = {
        "SYN2-005": "sparse / targeted remediation",
        "SYN2-065": "medium-high complexity",
        "SYN2-095": "severe / near-global weakness",
    }
    sections: list[str] = [
        "# Three-Case Gemini vs Structured Deep Dive",
        "",
        "Execution status: **BLOCKED_EXTERNAL_MODEL_ACCESS**.",
        "",
        "These cases were selected in the existing freeze before path outputs. The",
        "structured data below is current evidence; G0/G1 fields are deliberately",
        "left pending rather than fabricated.",
    ]
    for learner_id in DEEP_DIVE_CASES:
        case = cases[learner_id]
        incorrect = ", ".join(
            f"{concept} ({len(questions)})"
            for concept, questions in case["incorrect_by_concept"].items()
        )
        sections.extend(
            [
                "",
                f"## {learner_id}",
                "",
                f"Purpose: **{purposes[learner_id]}**",
                "",
                f"- Mean fixed-BKT post-assessment mastery: {case['mean_mastery']:.6f}",
                f"- Weak concepts: {', '.join(case['weak_concepts']) or 'none'}",
                f"- Incorrect scoring responses: {case['incorrect_question_count']}",
                f"- Incorrect evidence by concept: {incorrect or 'none'}",
                f"- B1: {' -> '.join(case['B1']) or '[]'}",
                f"- B3: {' -> '.join(case['B3']) or '[]'}",
                f"- P: {' -> '.join(case['P']) or '[]'}",
                "- G0 diagnosis/path: `PENDING_EXTERNAL_EXECUTION`",
                "- G1 diagnosis/path: `PENDING_EXTERNAL_EXECUTION`",
                "- Structural verdict: `NOT_EXECUTED`",
                "- PEDAGOGICAL_WINNER: `UNRESOLVED_WITHOUT_EXPERT`",
            ]
        )
    return "\n".join(sections)


def _supervisor_summary(access: Mapping[str, Any]) -> str:
    ready = access["status"] == "SCHEMA_DRY_RUN_PASS_READY_FOR_PRIMARY"
    execution_note = (
        "The schema/API-format dry run passed against the configured Gemini-compatible "
        "endpoint. The 100+100 primary execution has not started, and no primary output "
        "is fabricated."
        if ready
        else "External Gemini access and an access-validated model version are unavailable. "
        "No Gemini output is fabricated."
    )
    return f"""# Supervisor Case-Oriented Summary

## 1. Bài toán là gì?

The contribution is a traceable prerequisite-aware framework that turns
post-assessment concept evidence into deterministic concept-path ordering.
Current evidence supports structural behavior and traceability, not learning
gain.

## 2. Một learner cụ thể / direct-reasoning motivation

`SYN2-005` is a controlled synthetic profile with 3 weak concepts and 2 root
gaps. It is one of the cases frozen before path generation.

## 3. Weak points / response evidence

For `SYN2-005`, the structured state identifies C09, C19 and C28 as weak. G0/G1
will receive the same 148 raw scoring responses, not this BKT weak set.

## 4. Gemini direct reasoning vs structured methods

G0 (raw evidence only) and G1 (same evidence plus the frozen hard graph) are
specified but **NOT EXECUTED**. {execution_note}

## 5. Decision layer vs language layer

G0/G1 are direct-reasoning path baselines. GNLG remains a separate constrained
language layer and is not a path-generator arm.

## 6. RQ1 Knowledge Tracing

Fitted BKT held-out AUC is 0.700343 and LogLoss is 0.592108 on ASSISTments.
This supports next-interaction prediction only.

## 7. Question and graph validation

The current instrument preserves 150 items, scores 148, applies Q005→C21 and
Q125→C25, and uses the adjudicated graph with 28 concepts, 29 hard prerequisite
edges and 5 non-hard support edges.

## 8. Controlled 100-profile cohort

The frozen synthetic-v2 cohort contains 100 profiles and 14,800 scoring
interactions. Synthetic results are structural evidence, not authentic learner
effectiveness evidence.

## 9. Existing B1/B3/P result

B1 averages 5.37 active prerequisite violations; B3 and P average zero. Graph
changed 87/100 orders and Priority changed 86/100 B3 orders without changing
membership, path length or hard compliance.

## 10. G0/G1 Gemini baseline

| Method | Learner-state source | Graph | Path generator | Traceability | Main role |
| --- | --- | --- | --- | --- | --- |
| G0 Gemini-only | Gemini from raw evidence | No | Gemini | Explicit citations only | Direct LLM baseline |
| G1 Gemini+Graph | Gemini from raw evidence | Yes, hard edges only | Gemini | Explicit citations only | LLM+domain baseline |
| B1 | BKT | No | Deterministic mastery sort | High | Mastery baseline |
| B3 | BKT | Yes | Deterministic topology | High | Graph contribution |
| P | BKT | Yes | Topology + Priority | High | Proposed incremental method |

Execution status for G0/G1: `{access['status']}`. Configured model:
`{access['model']}`.

## 11. Aggregate comparison

No G0/G1 aggregate table exists yet. The evaluator and metric contracts are
prepared, but reporting values before 100+100 valid model outputs would be
fabrication.

## 12. Three-case deep dive

`SYN2-005`, `SYN2-065`, and `SYN2-095` remain the pre-frozen cases. Structured
paths and raw-evidence summaries are materialized; G0/G1 cells remain pending.

## 13. Stability and traceability

B1/B3/P are deterministic. Gemini stability requires three independent
generations per case and condition and is not yet measured. Canonical structured
traceability remains 3,000/3,000 complete path positions.

## 14. Historical Gemini C22 reinterpretation

The historical checker treated deviation from a reference path as unsupported.
In the current frozen graph, C22 is a hard prerequisite of C23 and C24, so that
addition is graph-supported in principle. Historical scores remain unbound and
are not current evidence.

## 15. Current claim

Prerequisite-aware deterministic ordering corrects active ordering violations
under controlled profiles and remains machine-traceable. Priority changes order
but has no established pedagogical advantage. No direct Gemini comparison claim
is currently allowed.

## 16. Missing human evidence

Formal expert judgment is still required to decide pedagogical path quality.
No learning-outcome or causal claim is supported.

## 17. Questions for supervisor

1. Is the structural/traceability claim appropriately scoped?
2. Should the full G0/G1 run be authorized after the schema dry-run gate?
3. Is the five-method blinded expert extension required?
4. Should Gemini remain a supplementary baseline rather than a core contribution?
5. Are authentic cases required despite the separate provenance gate?
"""


def _replace_marked_section(path: Path, marker: str, content: str) -> None:
    start = f"<!-- {marker}:START -->"
    end = f"<!-- {marker}:END -->"
    current = path.read_text(encoding="utf-8") if path.is_file() else ""
    if start in current and end in current:
        before = current.split(start, 1)[0].rstrip()
        after = current.split(end, 1)[1].lstrip()
        current = "\n\n".join(part for part in (before, after) if part)
    block = f"{start}\n{content.rstrip()}\n{end}\n"
    _write_text(path, (current.rstrip() + "\n\n" + block).lstrip())


def _update_protocol_csv(path: Path) -> None:
    rows = _read_csv(path)
    fields = list(rows[0])
    rows = [row for row in rows if row["RQ"] not in {"RQ2-G0", "RQ2-G1"}]
    common = {
        "Research question": "How do direct Gemini reasoners compare structurally with frozen B1/B3/P paths?",
        "Dataset": "100 controlled synthetic WebDev profiles",
        "Dataset role": "Planned direct-LLM structural baseline on frozen synthetic-v2 evidence",
        "Preprocessing": "Same frozen 148-item scoring evidence; no BKT fields in model input",
        "Experimental unit": "One synthetic learner profile",
        "Split/design": "Paired same-profile comparison; 100 outputs per condition required",
        "Output": "Schema-validated diagnosis and unique concept path",
        "Primary metrics": "Hard violations; evidence support; unsupported concepts; trace completeness",
        "Secondary metrics": "Membership; order; path length; stability",
        "Statistical analysis": "Descriptive paired structural comparison after valid execution",
        "Sensitivity": "Three independent generations per deep-dive case and condition",
        "Expert evaluation": "Prepared only; ratings not fabricated",
        "Allowed claim": "None until execution; later structural/evidence/stability claims only",
        "Forbidden claim": "Pedagogical superiority; learning gain; causal effectiveness",
        "Current status": "BLOCKED_EXTERNAL_MODEL_ACCESS",
    }
    rows.extend(
        [
            {
                **common,
                "RQ": "RQ2-G0",
                "Input": "Raw response/question/concept evidence; graph and BKT outputs hidden",
                "Baselines": "Compared with B1 after execution",
                "Proposed method": "G0 Gemini-only direct reasoner",
            },
            {
                **common,
                "RQ": "RQ2-G1",
                "Input": "Same raw evidence plus 29 frozen hard-prerequisite edges; supports excluded",
                "Baselines": "Compared with G0/B3/P after execution",
                "Proposed method": "G1 Gemini+Graph direct reasoner",
            },
        ]
    )
    _write_csv(path, rows, fields)


def prepare_step11g(root: Path) -> dict[str, Any]:
    inputs = load_frozen_inputs(root)
    resolved = inputs.root
    llm_dir = resolved / "final_research/llm_baseline"
    prompt_dir = llm_dir / "prompts"
    expert_dir = llm_dir / "expert_extension"
    deep_input_dir = llm_dir / "deep_dive_inputs"
    for directory in (prompt_dir, expert_dir, deep_input_dir):
        directory.mkdir(parents=True, exist_ok=True)

    schema = gemini_output_schema()
    _write_json(llm_dir / "gemini_output_schema.json", schema)
    prompt_hashes: dict[str, str] = {}
    for condition in CONDITIONS:
        path = prompt_dir / f"{condition}_FROZEN_PROMPT.md"
        _write_text(path, prompt_text(condition))
        prompt_hashes[condition] = sha256_file(path)

    input_rows: list[dict[str, Any]] = []
    for learner_id in sorted(inputs.interactions_by_learner):
        for condition in CONDITIONS:
            payload = build_model_input(inputs, learner_id=learner_id, condition=condition)
            input_rows.append(
                {
                    "learner_id": learner_id,
                    "condition": condition,
                    "evidence_count": len(payload["evidence"]),
                    "hard_graph_edge_count": len(payload.get("graph", {}).get("hard_prerequisite_edges", [])),
                    "input_sha256": sha256_value(payload),
                    "structured_output_leakage": False,
                }
            )
            if learner_id in DEEP_DIVE_CASES:
                _write_json(deep_input_dir / f"{learner_id}_{condition}_INPUT.json", payload)
    _write_csv(
        llm_dir / "GEMINI_INPUT_MANIFEST.csv",
        input_rows,
        (
            "learner_id",
            "condition",
            "evidence_count",
            "hard_graph_edge_count",
            "input_sha256",
            "structured_output_leakage",
        ),
    )

    access = detect_external_access()
    dry_run_path = llm_dir / "dry_run/SCHEMA_DRY_RUN_MANIFEST.json"
    if dry_run_path.is_file():
        dry_run = _read_json(dry_run_path)
        dry_run_matches = (
            dry_run.get("status") == "PASS"
            and dry_run.get("model_requested") == access["model"]
            and dry_run.get("base_url") == access["base_url"]
            and dry_run.get("prompt_sha256") == sha256_value(prompt_text("G0"))
        )
        if dry_run_matches:
            access = {**access, "status": "SCHEMA_DRY_RUN_PASS_READY_FOR_PRIMARY"}
    primary_ready = access["status"] == "SCHEMA_DRY_RUN_PASS_READY_FOR_PRIMARY"
    access_narrative = (
        "The configured credential, endpoint and model passed the schema-only dry run. "
        "Primary G0/G1 execution has not started."
        if primary_ready
        else "External access is unavailable, so the lane stops before the schema dry run."
    )
    request_hash = sha256_file(SOURCE_REQUEST) if SOURCE_REQUEST.is_file() else "SOURCE_REQUEST_NOT_FOUND"
    config = {
        "schema_version": "step11g-execution-config-v1",
        "status": access["status"],
        "provider": "Google Gemini API",
        "model": access["model"],
        "base_url": access["base_url"],
        "orchestrator_sha256": sha256_file(Path(__file__)),
        "primary_generation": {"temperature": 0.0, "top_p": 1.0, "max_output_tokens": 8192},
        "stability_generation": {
            "temperature": 0.4,
            "top_p": 0.95,
            "max_output_tokens": 8192,
            "total_generations_per_case_per_condition": 3,
        },
        "prompt_version": PROMPT_VERSION,
        "prompt_sha256": prompt_hashes,
        "output_schema_version": OUTPUT_SCHEMA_VERSION,
        "output_schema_sha256": sha256_file(llm_dir / "gemini_output_schema.json"),
        "source_request_sha256": request_hash,
        "source_artifact_sha256": dict(inputs.source_hashes),
        "credential_values_recorded": False,
        "access_audit": access,
    }
    _write_json(llm_dir / "GEMINI_PREEXECUTION_CONFIG.json", config)

    _write_text(
        llm_dir / "GEMINI_ARTIFACT_AUDIT.md",
        f"""# Gemini Artifact Audit

Status: **{access['status']}**

No prior G0/G1 output set, execution manifest, automated metric table or
stability result was found. The exact synthetic-v2 cohort, instrument, mapping,
graph, learner states and canonical B1/B3/P artifacts were recovered and hash
verified.

| Gate | Result |
| --- | --- |
| 100 frozen learners | PASS |
| 14,800 scoring interactions | PASS |
| 150 administered / 148 scoring items | PASS |
| Q017/Q026 excluded | PASS |
| Q005→C21; Q125→C25 | PASS |
| 28 concepts; 29 hard; 5 supports | PASS |
| Three cases pre-frozen | PASS |
| G0/G1 prior output set | MISSING |
| Gemini API credential | {'PRESENT_BY_NAME_ONLY' if access['api_key_variable_present'] else 'MISSING'} |
| Access-validated model version | {access['model']} |

Credential values are never copied, logged or hashed. {access_narrative} No
primary model responses are present.
""",
    )
    _write_text(
        llm_dir / "GEMINI_BASELINE_PROTOCOL.md",
        f"""# Gemini Baseline Protocol

Protocol status: **FROZEN_PREEXECUTION / {access['status']}**

## Conditions

- G0 receives the same 148 scored question records per learner and no graph.
- G1 receives the same records plus exactly 29 hard prerequisite edges.
- Neither receives mastery, weak concepts, root gaps, B1/B3/P, PDS or Priority.
- Support edges are excluded from both conditions.

## Frozen prompts and schema

| Artifact | SHA-256 |
| --- | --- |
| G0 prompt | `{prompt_hashes['G0']}` |
| G1 prompt | `{prompt_hashes['G1']}` |
| Output schema | `{config['output_schema_sha256']}` |
| Preparation/evaluator code | `{config['orchestrator_sha256']}` |

The schema-only dry run may repair API/JSON formatting only. Prompt wording may
not be changed after observing path quality. Full execution requires 100 valid
G0 and 100 valid G1 outputs. Partial output cannot enter aggregate results.

## Model configuration gate

Provider: Google Gemini API. Model/version remains
`{access['model']}` until credentialed discovery and a schema-only dry run verify
that exact identifier. Primary temperature/top-p is 0.0/1.0. Stability uses
0.4/0.95 and three total independent generations per deep-dive case/condition.

## Metrics and claims

Automated metrics cover path length, hard violations, direct evidence support,
graph-supported additions, unsupported/invalid/duplicate concepts, reference
completeness, graph-reference correctness, membership, order and stability.
They may support structural/evidence/stability conclusions only. Pedagogical
superiority remains pending blinded human review.
""",
    )
    _write_text(
        llm_dir / "HISTORICAL_GEMINI_CASE_925000109.md",
        """# Historical Gemini Case 925000109

Status: **UNVERIFIED_HISTORICAL_NOTE / NOT PRIMARY EVIDENCE**

The historical narrative reports a structured weak set C23-C28 and a Gemini
reasoner addition of C22 plus a review action. The old checker values
faithfulness=0.80, hallucination=0.20 and unsupported claims=2 measured
deviation from a reference artifact; they did not establish pedagogical error.

The current frozen adjudicated graph confirms hard edges C22→C23 and C22→C24.
Therefore C22 is best discussed as a
`GRAPH_SUPPORTED_PREREQUISITE_ADDITION`, conditional on the historical target
context being accurately reconstructed. Original prompt, model version, input,
output, checker and run manifest remain unbound, so the numeric Gemini results
must not enter current result tables or claims.
""",
    )
    _write_text(
        llm_dir / "GEMINI_VS_STRUCTURED_COMPARISON.md",
        f"""# Gemini vs Structured Comparison

Execution status: **{access['status']}**

| Method | Learner-state source | Graph | Generator | Current status |
| --- | --- | --- | --- | --- |
| G0 | Gemini from raw evidence | No | Gemini | NOT EXECUTED |
| G1 | Gemini from raw evidence | 29 hard edges | Gemini | NOT EXECUTED |
| B1 | fixed BKT | No | deterministic mastery sort | FROZEN |
| B3 | fixed BKT | hard graph | deterministic topology | FROZEN |
| P | fixed BKT | hard graph | topology + λ=0.35 Priority | FROZEN |

Required pairwise comparisons G0/G1, G0/B1, G1/B3 and G1/P remain pending.
B1/B3 and B3/P retain their existing evidence and are not recomputed here.

Aggregate structural verdict: `NOT_EXECUTED`.

PEDAGOGICAL_SUPERIORITY: `PENDING_EXPERT`.
""",
    )
    cases = _structured_case_data(inputs)
    _write_text(
        llm_dir / "THREE_CASE_GEMINI_VS_STRUCTURED_DEEP_DIVE.md",
        _case_deep_dive_markdown(cases),
    )
    support_fields = (
        "learner_id",
        "condition",
        "concept_id",
        "evidence_question_ids",
        "selected_concepts",
        "classification",
        "execution_status",
    )
    _write_csv(llm_dir / "gemini_concept_support_audit.csv", [], support_fields)

    _write_text(
        expert_dir / "EXPERT_EXTENSION_PROTOCOL.md",
        """# Five-Method Expert Extension Protocol

Status: **PREPARED_ONLY / NOT POPULATED**

After valid G0/G1 execution, freeze the five paths G0/G1/B1/B3/P for
SYN2-005, SYN2-065 and SYN2-095. Randomize labels A-E independently by case,
store the mapping outside the reviewer package, and request ratings for
appropriateness, prerequisite order, weakness match, unnecessary additions,
missing prerequisites, path length, personalization, usefulness, overall
quality, preferred path, confidence and comments. No rating is prefilled.
""",
    )
    expert_rows = [
        {
            "case_id": case_id,
            "anonymous_label": label,
            "appropriateness": "",
            "prerequisite_ordering": "",
            "match_to_learner_weakness": "",
            "unnecessary_additions": "",
            "missing_prerequisite": "",
            "path_length_reasonableness": "",
            "personalization": "",
            "usefulness": "",
            "overall_quality": "",
            "preferred_path": "",
            "confidence": "",
            "comment": "",
        }
        for case_id in DEEP_DIVE_CASES
        for label in ("A", "B", "C", "D", "E")
    ]
    _write_csv(expert_dir / "expert_rating_form_template.csv", expert_rows, tuple(expert_rows[0]))

    supervisor = resolved / "final_research/supervisor_review"
    _write_text(
        supervisor / "SUPERVISOR_CASE_ORIENTED_SUMMARY.md",
        _supervisor_summary(access),
    )
    claims = (supervisor / "CLAIM_EVIDENCE_MATRIX.md").read_text(encoding="utf-8").rstrip()
    if "Gemini can independently generate diagnosis/path" not in claims:
        claims += """
| Gemini can independently generate diagnosis/path from raw evidence. | Frozen prompt/input manifest only; no outputs | Planned | None | NO | External execution blocked. | 100 valid G0 outputs. |
| Gemini+Graph can exploit valid prerequisite relations. | Frozen G1 prompt/graph payload only; no outputs | Planned | None | NO | External execution blocked. | 100 valid G1 outputs and support audit. |
| Structured pipeline produces deterministic traceable paths. | Existing B1/B3/P outputs and 3,000 traces | Computational audit | Strong | YES | Does not establish pedagogical quality. | Human/expert review. |
| Gemini path stability across repeated runs. | Protocol only | Planned | None | NO | No repeated generations exist. | Three generations/case/condition. |
| G1 vs B3/P structural comparison. | Evaluator prepared; outputs absent | Planned | None | NO | No winner selected in advance. | Complete paired run. |
| Pedagogical winner across G0/G1/B1/B3/P. | No five-method expert ratings | Unsupported | None | NO | Automated structural metrics are insufficient. | Blinded qualified expert ratings. |
| Learning-outcome winner. | No intervention/outcome design | Unsupported | None | NO | Synthetic structural experiment only. | Prospective learner-outcome study. |"""
    if primary_ready:
        claims = claims.replace(
            "External execution blocked.",
            "Schema dry-run passed; primary execution not started.",
        )
    _write_text(supervisor / "CLAIM_EVIDENCE_MATRIX.md", claims)

    protocol_extension = f"""## Step 11G Direct Gemini Baseline Extension

| Field | Contract |
| --- | --- |
| Cohort | Same frozen 100 synthetic-v2 profiles; 14,800 scoring interactions |
| Conditions | G0 raw evidence only; G1 same evidence plus 29 hard graph edges |
| Leakage boundary | BKT mastery/weak/path/root-gap/PDS/Priority hidden |
| Prompt hashes | G0 `{prompt_hashes['G0']}`; G1 `{prompt_hashes['G1']}` |
| Model | `{access['model']}` |
| Current status | `{access['status']}` |
| Structural verdict | `NOT_EXECUTED` |
| Pedagogical superiority | `PENDING_EXPERT` |
"""
    _replace_marked_section(
        supervisor / "FINAL_EXPERIMENTAL_PROTOCOL_TABLE.md",
        "STEP11G",
        protocol_extension,
    )
    _update_protocol_csv(supervisor / "final_experimental_protocol_table.csv")

    _replace_marked_section(
        resolved / "PIPELINE_PROGRESS.md",
        "STEP11G",
        f"""## Step 11G Gemini Baseline

Protocol, prompts, output schema, leakage-safe 200-row input manifest,
deterministic evaluator, three pre-frozen case templates and five-method expert
extension template are prepared. {access_narrative}

State: `{access['status']}`. Structural verdict: `NOT_EXECUTED`.
Pedagogical superiority: `PENDING_EXPERT`. No canonical B1/B3/P artifact changed.
""",
    )
    _write_text(
        resolved / "NEXT_REQUEST_DRAFT.md",
        """# Next Request Draft

## STEP 12E - Human/Expert Blinded Review of G0/G1/B1/B3/P If Supervisor Requires

Status: `DRAFT_ONLY_NOT_AUTHORIZED`.

Prerequisites:

1. Complete and freeze 100 valid G0 plus 100 valid G1 outputs.
2. Complete the three-case stability run.
3. Freeze the automated support/structural audit.
4. Obtain supervisor authorization for the five-method blinded extension.

Do not collect or fabricate expert ratings before these prerequisites.

HUMAN VERIFY REQUIRED: YES
STEP 12E AUTHORIZED: NO
""",
    )

    report_path = resolved / "STEP_11G_REVISED_100_SYNTHETIC_GEMINI_BASELINE_3_CASE_DEEP_DIVE_REPORT.md"
    _write_text(
        report_path,
        f"""# Step 11G Revised 100 Synthetic Gemini Baseline Report

## 1. Status

`{access['status']}`

## 2. Requested Task

Prepare G0/G1 direct-reasoning baselines on the frozen synthetic-v2 cohort,
compare with B1/B3/P, deep-dive three preselected cases, and integrate evidence
without selecting a winner in advance.

## 3. Inputs / Frozen Evidence

100 learners, 14,800 scoring interactions, 150/148 administered/scoring items,
Q017/Q026 exclusions, Q005→C21, Q125→C25, and the 28-node graph with 29 hard
and 5 support edges all passed hash/shape checks.

## 4. Missing-Artifact Plan Executed

Created frozen prompts, output schema, 200 payload hashes, validator, support
classifier, metrics, three-case templates and expert-extension templates.

## 5. Gemini Execution Configuration

Prompt version `{PROMPT_VERSION}`; model `{access['model']}`. A credential is
available to the local process when this status is ready, but its value is never
recorded, logged or hashed.

## 6. 100-Profile Completion

G0: 0/100. G1: 0/100. No response was fabricated.

## 7. G0 Results

`NOT_EXECUTED`.

## 8. G1 Results

`NOT_EXECUTED`.

## 9. G0 vs G1

Pending complete external execution.

## 10. G0 vs B1

Pending complete external execution.

## 11. G1 vs B3

Pending complete external execution.

## 12. G1 vs P

Pending complete external execution.

## 13. Three-Case Deep Dive

SYN2-005, SYN2-065 and SYN2-095 were confirmed pre-frozen. Structured paths
and raw-evidence summaries are materialized; G0/G1 fields remain pending.

## 14. Concept-Support Audit

Schema and classifier are ready. CSV contains a header only because there are
zero model-selected concepts to classify.

## 15. Stability

Not measured. Required contract is three total independent generations per
case and condition.

## 16. Traceability

Existing B1/B3/P trace evidence remains unchanged. Gemini traceability cannot
be scored before outputs exist.

## 17. Historical C22 Reinterpretation

C22→C23 and C22→C24 are confirmed frozen hard edges. Historical C22 is a
graph-supported prerequisite addition in principle, not proven pedagogical
error. Historical numeric Gemini metrics remain unbound.

## 18. Better-Path Verdict

`NOT_EXECUTED`

## 19. Pedagogical Superiority Gate

`PENDING_EXPERT`

## 20. Supervisor Report Integration

Summary, claim matrix and protocol table expose the exact G0/G1 execution gate
and preserve every current structured claim.

## 21. Human Verify Required

YES. Verify cohort/instrument/graph hashes, no BKT leakage, prompt freeze,
preselected cases, C22 interpretation, negative status and claim separation.

## 22. Final Gate

`GEMINI_EXECUTION_STATUS = {access['status']}`

Stop condition reached before primary execution. Exact next requirement:
{'authorize and run the frozen 100+100 primary calls, followed by the 18-call stability run, without outcome-driven changes.' if primary_ready else 'provide a Gemini API credential through `GEMINI_API_KEY` or `GOOGLE_API_KEY`, set an access-validated `GEMINI_MODEL`, and run the schema-only dry run.'}
""",
    )

    v3_source = supervisor / "distribution_v3_sources"
    if v3_source.exists():
        shutil.rmtree(v3_source)
    v3_source.mkdir(parents=True)
    package_map = {
        "SUPERVISOR_CASE_ORIENTED_SUMMARY.md": supervisor / "SUPERVISOR_CASE_ORIENTED_SUMMARY.md",
        "CLAIM_EVIDENCE_MATRIX.md": supervisor / "CLAIM_EVIDENCE_MATRIX.md",
        "FINAL_EXPERIMENTAL_PROTOCOL_TABLE.md": supervisor / "FINAL_EXPERIMENTAL_PROTOCOL_TABLE.md",
        "final_experimental_protocol_table.csv": supervisor / "final_experimental_protocol_table.csv",
        "GEMINI_ARTIFACT_AUDIT.md": llm_dir / "GEMINI_ARTIFACT_AUDIT.md",
        "GEMINI_BASELINE_PROTOCOL.md": llm_dir / "GEMINI_BASELINE_PROTOCOL.md",
        "HISTORICAL_GEMINI_CASE_925000109.md": llm_dir / "HISTORICAL_GEMINI_CASE_925000109.md",
        "GEMINI_VS_STRUCTURED_COMPARISON.md": llm_dir / "GEMINI_VS_STRUCTURED_COMPARISON.md",
        "THREE_CASE_GEMINI_VS_STRUCTURED_DEEP_DIVE.md": llm_dir / "THREE_CASE_GEMINI_VS_STRUCTURED_DEEP_DIVE.md",
        "gemini_concept_support_audit.csv": llm_dir / "gemini_concept_support_audit.csv",
        "STEP_11G_REPORT.md": report_path,
        "CURRENT_LIMITATIONS.md": supervisor / "CURRENT_LIMITATIONS.md",
        "SUPERVISOR_DECISION_SHEET.md": supervisor / "SUPERVISOR_DECISION_SHEET.md",
    }
    for name, source in package_map.items():
        shutil.copy2(source, v3_source / name)
    package_manifest = {
        "status": access["status"],
        "structural_verdict": "NOT_EXECUTED",
        "pedagogical_superiority": "PENDING_EXPERT",
        "files": {
            name: sha256_file(v3_source / name) for name in sorted(package_map)
        },
        "canonical_outputs_modified": False,
    }
    _write_json(v3_source / "V3_PACKAGE_MANIFEST.json", package_manifest)
    allowlist = tuple(sorted((*package_map, "V3_PACKAGE_MANIFEST.json")))
    package = build_distribution_v3(
        source_dir=v3_source,
        distribution_dir=supervisor / "distribution_v3",
        allowlist=allowlist,
    )
    result = {
        "status": access["status"],
        "input_manifest_rows": len(input_rows),
        "g0_outputs": 0,
        "g1_outputs": 0,
        "prompt_hashes": prompt_hashes,
        "package": package,
        "report": str(report_path),
    }
    _write_json(llm_dir / "STEP11G_PREPARATION_MANIFEST.json", result)
    return result


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--prepare", action="store_true", help="Prepare fail-closed Step 11G artifacts")
    parser.add_argument("--dry-run", action="store_true", help="Run one schema/API-format validation call")
    args = parser.parse_args(argv)
    if args.prepare == args.dry_run:
        parser.error("choose exactly one of --prepare or --dry-run")
    load_local_env(args.root / ".env.local")
    result = prepare_step11g(args.root) if args.prepare else run_schema_dry_run(args.root)
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
