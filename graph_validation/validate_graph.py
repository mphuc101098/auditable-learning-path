# ruff: noqa: E501
# Rationale text and generated Markdown table rows are intentionally kept intact.
from __future__ import annotations

import argparse
import csv
import hashlib
import json
from collections import defaultdict, deque
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SOURCE = Path(r"artifacts/local")
DEFAULT_QUESTION_BANK = Path(r"artifacts/local")
LAST_RUN_GRAPH = ROOT / "local-artifacts/webdev-concept-graph/webdev-concept-graph.json"
LAST_RUN_REPORT = (
    ROOT / "docs/reports/assistments/pipeline-validation/pipeline_validation_report.md"
)
LAST_RUN_MANIFEST = (
    ROOT / "docs/reports/assistments/pipeline-validation/run_manifest.json"
)
LEGACY_PACK = Path(
    r"artifacts/local"
)
GRAPH_VERSION = "webdev-concept-graph-vfinal-candidate-1"
CREATED_DATE = "2026-08-24"


RATIONALES: dict[tuple[int, int], str] = {
    (
        1,
        2,
    ): "Understanding the HTML document hierarchy is needed to place semantic landmarks in valid structural regions.",
    (
        1,
        3,
    ): "A valid HTML document structure provides the containers and nesting rules within which forms are authored.",
    (
        1,
        5,
    ): "Distinguishing the document head from its body is necessary before placing and interpreting metadata correctly.",
    (
        1,
        6,
    ): "HTML validation findings can only be interpreted reliably after understanding required elements and valid nesting.",
    (
        2,
        4,
    ): "Semantic landmarks, headings, and meaningful elements provide the structural basis for accessible page interpretation.",
    (
        3,
        4,
    ): "Accessible forms depend on understanding controls, input types, labels, and their relationships before applying accessibility rules.",
    (
        7,
        8,
    ): "Display and positioning behavior depends on how content, padding, borders, and dimensions form each element box.",
    (
        7,
        9,
    ): "Flex item sizing and spacing are computed from element boxes, so box-model reasoning precedes flex layout behavior.",
    (
        7,
        10,
    ): "Grid tracks contain and size element boxes, making box-model dimensions necessary for predicting grid layout.",
    (
        7,
        13,
    ): "CSS units express box dimensions and spacing, so learners need the box model to interpret sizing effects.",
    (
        8,
        9,
    ): "Flexbox creates a display formatting context, requiring prior understanding of display modes and normal element flow.",
    (
        8,
        10,
    ): "Grid is selected through display behavior and replaces normal flow with a grid formatting context.",
    (
        9,
        11,
    ): "Responsive layouts commonly require flex items to reflow, wrap, and realign across available viewport widths.",
    (
        10,
        11,
    ): "Responsive layouts use adaptable grid tracks and placement rules to reorganize content across viewport widths.",
    (
        12,
        8,
    ): "Computed display and position values cannot be reasoned about reliably until conflicting CSS declarations are resolved by the cascade.",
    (
        14,
        15,
    ): "Data-type and coercion behavior is observed through values bound to identifiers whose availability is controlled by scope.",
    (
        14,
        16,
    ): "Conditions and loops read and update scoped variables, so binding and visibility rules precede control-flow reasoning.",
    (
        14,
        18,
    ): "Arrays and objects are created, referenced, and mutated through variable bindings governed by scope.",
    (
        15,
        16,
    ): "Branching and loop conditions depend on comparisons, truthiness, and coercion of JavaScript values.",
    (
        16,
        17,
    ): "Reasoning about function execution requires following statements, branches, and iteration within function bodies.",
    (
        16,
        19,
    ): "Error handling changes normal execution paths through throwing, catching, recovery, and finally behavior.",
    (
        17,
        20,
    ): "JavaScript modules organize exported functions and encapsulated state, requiring function and scope behavior first.",
    (
        18,
        22,
    ): "DOM APIs expose nodes, collections, and configuration values as objects and array-like structures that must be manipulated safely.",
    (
        21,
        22,
    ): "A learner must locate and traverse target nodes in the DOM tree before changing their content, attributes, or structure.",
    (
        22,
        23,
    ): "Browser events are registered on and propagated through DOM nodes, so node access and manipulation provide the operating context.",
    (
        22,
        24,
    ): "Working with document objects establishes the object-and-method interaction pattern used by broader browser APIs.",
    (
        14,
        21,
    ): "DOM traversal requires storing node references and collections in identifiers with predictable scope and lifetime.",
    (
        25,
        26,
    ): "Promise callbacks are scheduled through the event loop and microtask queue, so scheduling order is needed to predict settlement behavior.",
    (
        17,
        25,
    ): "Event-loop tasks and callbacks are functions whose invocation timing and captured context must be understood.",
    (
        26,
        27,
    ): "Async and await are syntax over promise creation, settlement, chaining, and rejection semantics.",
    (
        27,
        28,
    ): "Fetch returns promises, and async-await provides the selected experimental pattern for consuming its asynchronous result.",
    (
        19,
        28,
    ): "Robust Fetch usage requires handling rejected promises, malformed responses, and application-level HTTP failures.",
}


SUPPORT_RATIONALES: dict[tuple[int, int], str] = {
    (
        2,
        21,
    ): "Semantic HTML makes DOM structure and selectors easier to reason about, but DOM traversal does not strictly require it.",
    (
        3,
        23,
    ): "Forms are a common context for browser events, but event propagation also applies to non-form elements.",
    (
        13,
        11,
    ): "Relative and viewport units help implement responsive layouts, but they are not a universal hard prerequisite.",
}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def concept_id(value: int | str) -> str:
    text = str(value)
    return f"C{int(text):02d}" if text.isdigit() else text


def build_candidate_graph(source: dict[str, Any]) -> dict[str, Any]:
    source_payload = json.dumps(
        source, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    )
    nodes = [
        {
            "conceptId": concept_id(node["concept_id"]),
            "sourceConceptId": int(node["concept_id"]),
            "name": node["name"],
            "domain": node["domain"],
            "level": int(node["level"]),
        }
        for node in source["nodes"]
    ]
    edges: list[dict[str, Any]] = []
    prerequisite_index = 0
    supports_index = 0
    for source_edge in source["edges"]:
        pair = (int(source_edge["from"]), int(source_edge["to"]))
        relation = source_edge["relation"]
        if relation == "prerequisite":
            prerequisite_index += 1
            edges.append(
                {
                    "edgeId": f"P{prerequisite_index:03d}",
                    "from": concept_id(pair[0]),
                    "to": concept_id(pair[1]),
                    "relation": relation,
                    "hard_constraint": True,
                    "rationale": RATIONALES[pair],
                    "evidence": [
                        {"type": "internal_rationale_only", "source": "pending"}
                    ],
                    "validation": {
                        "status": "pending_review",
                        "expert_1_decision": None,
                        "expert_2_decision": None,
                    },
                }
            )
        elif relation == "supports":
            supports_index += 1
            edges.append(
                {
                    "edgeId": f"S{supports_index:03d}",
                    "from": concept_id(pair[0]),
                    "to": concept_id(pair[1]),
                    "relation": relation,
                    "hard_constraint": False,
                    "rationale": SUPPORT_RATIONALES[pair],
                    "evidence": [
                        {"type": "internal_rationale_only", "source": "pending"}
                    ],
                    "validation": {"status": "pending_review"},
                }
            )
        else:
            raise ValueError(f"Unsupported relation: {relation}")
    return {
        "schemaVersion": "1.0.0",
        "graphVersion": GRAPH_VERSION,
        "status": "CANDIDATE_NOT_FROZEN",
        "createdAt": CREATED_DATE,
        "sourceSemanticHash": hashlib.sha256(
            source_payload.encode("utf-8")
        ).hexdigest(),
        "relationSemantics": {
            "prerequisite": "Hard ordering constraint used by root-gap and path logic.",
            "supports": "Soft explanatory relation; never a hard ordering constraint.",
        },
        "nodes": nodes,
        "edges": edges,
    }


def _is_dag(node_ids: set[str], edges: list[dict[str, Any]]) -> bool:
    downstream: dict[str, set[str]] = defaultdict(set)
    indegree = {node_id: 0 for node_id in node_ids}
    for edge in edges:
        if edge["relation"] != "prerequisite":
            continue
        source = edge["from"]
        target = edge["to"]
        if target not in downstream[source]:
            downstream[source].add(target)
            indegree[target] += 1
    queue = deque(sorted(node for node, degree in indegree.items() if degree == 0))
    visited = 0
    while queue:
        current = queue.popleft()
        visited += 1
        for target in sorted(downstream[current]):
            indegree[target] -= 1
            if indegree[target] == 0:
                queue.append(target)
    return visited == len(node_ids)


def audit_graph(
    candidate: dict[str, Any], question_bank: dict[str, Any]
) -> dict[str, Any]:
    nodes = candidate["nodes"]
    edges = candidate["edges"]
    node_ids = [node["conceptId"] for node in nodes]
    node_set = set(node_ids)
    triples = [(edge["from"], edge["to"], edge["relation"]) for edge in edges]
    pair_relations: dict[tuple[str, str], set[str]] = defaultdict(set)
    for source, target, relation in triples:
        pair_relations[(source, target)].add(relation)
    bank_names = {
        concept_id(concept["concept_id"]): concept["name"]
        for concept in question_bank["concepts"]
    }
    level_by_id = {node["conceptId"]: node["level"] for node in nodes}
    same_level = [
        edge["edgeId"]
        for edge in edges
        if edge["relation"] == "prerequisite"
        and level_by_id[edge["from"]] == level_by_id[edge["to"]]
    ]
    reversed_level = [
        edge["edgeId"]
        for edge in edges
        if edge["relation"] == "prerequisite"
        and level_by_id[edge["from"]] > level_by_id[edge["to"]]
    ]
    return {
        "graphVersion": candidate["graphVersion"],
        "status": candidate["status"],
        "nodes": len(nodes),
        "unique_nodes": len(node_set),
        "prerequisite_edges": sum(edge["relation"] == "prerequisite" for edge in edges),
        "supports_edges": sum(edge["relation"] == "supports" for edge in edges),
        "total_relations": len(edges),
        "missing_endpoints": [
            edge["edgeId"]
            for edge in edges
            if edge["from"] not in node_set or edge["to"] not in node_set
        ],
        "self_loops": [edge["edgeId"] for edge in edges if edge["from"] == edge["to"]],
        "duplicate_edges": sorted(
            {triple for triple in triples if triples.count(triple) > 1}
        ),
        "contradictory_relations": sorted(
            pair for pair, relations in pair_relations.items() if len(relations) > 1
        ),
        "prerequisite_is_dag": _is_dag(node_set, edges),
        "name_mismatches": [
            {
                "conceptId": node["conceptId"],
                "graphName": node["name"],
                "questionBankName": bank_names.get(node["conceptId"]),
            }
            for node in nodes
            if bank_names.get(node["conceptId"]) != node["name"]
        ],
        "same_level_prerequisite_edges": same_level,
        "reversed_level_prerequisite_edges": reversed_level,
    }


def _write_review_csv(path: Path, candidate: dict[str, Any]) -> None:
    names = {node["conceptId"]: node["name"] for node in candidate["nodes"]}
    fields = [
        "edge_id",
        "from_concept_id",
        "from_concept_name",
        "to_concept_id",
        "to_concept_name",
        "relation",
        "current_rationale",
        "proposed_rationale",
        "source_type",
        "source_reference",
        "expert_1_decision",
        "expert_1_comment",
        "expert_2_decision",
        "expert_2_comment",
        "final_status",
        "notes",
    ]
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for edge in candidate["edges"]:
            if edge["relation"] != "prerequisite":
                continue
            writer.writerow(
                {
                    "edge_id": edge["edgeId"],
                    "from_concept_id": edge["from"],
                    "from_concept_name": names[edge["from"]],
                    "to_concept_id": edge["to"],
                    "to_concept_name": names[edge["to"]],
                    "relation": edge["relation"],
                    "current_rationale": "not present in source graph",
                    "proposed_rationale": edge["rationale"],
                    "source_type": edge["evidence"][0]["type"],
                    "source_reference": edge["evidence"][0]["source"],
                    "expert_1_decision": "",
                    "expert_1_comment": "",
                    "expert_2_decision": "",
                    "expert_2_comment": "",
                    "final_status": "pending_review",
                    "notes": "Independent review required before freeze.",
                }
            )


def _expert_form(candidate: dict[str, Any]) -> str:
    names = {node["conceptId"]: node["name"] for node in candidate["nodes"]}
    lines = [
        "# Independent Web Development Graph Review Form",
        "",
        f"Candidate graph: `{candidate['graphVersion']}`",
        "",
        "Reviewer name: ____________________  Date: ____________________",
        "",
        "For each prerequisite choose Yes, Partially/context-dependent, or No; then",
        "record confidence from 1 to 5. Do not infer missing answers as acceptance.",
        "",
        "## Hard Prerequisite Edges",
        "",
    ]
    for edge in candidate["edges"]:
        if edge["relation"] != "prerequisite":
            continue
        lines.extend(
            [
                f"### {edge['edgeId']}: {names[edge['from']]} -> {names[edge['to']]}",
                "",
                f"Proposed rationale: {edge['rationale']}",
                "",
                "1. Necessary prerequisite: [ ] Yes  [ ] Partially/context-dependent  [ ] No",
                "2. Confidence (1-5): ____",
                "3. Suggested revision: ______________________________________________",
                "4. Comment: __________________________________________________________",
                "",
            ]
        )
    lines.extend(
        [
            "## Soft Supports Relations",
            "",
            "These are not hard ordering constraints. Review whether each relation is",
            "helpful and accurately described.",
            "",
        ]
    )
    for edge in candidate["edges"]:
        if edge["relation"] != "supports":
            continue
        lines.extend(
            [
                f"### {edge['edgeId']}: {names[edge['from']]} -> {names[edge['to']]}",
                "",
                f"Rationale: {edge['rationale']}",
                "",
                "Helpful relation: [ ] Yes  [ ] Partially/context-dependent  [ ] No",
                "Confidence (1-5): ____  Comment: _________________________________",
                "",
            ]
        )
    lines.extend(
        [
            "## Agreement Analysis Plan",
            "",
            "After two completed reviews, report exact agreement, both-reviewer acceptance,",
            "and disputed percentages. Calculate Cohen's kappa for the three-category",
            "decision only when both reviewers rated every prerequisite edge. No agreement",
            "statistic is reported before ratings exist.",
            "",
        ]
    )
    return "\n".join(lines)


def _claims_document() -> str:
    return """# Graph Claims Boundary

## Allowed Now

The candidate prerequisite graph is internally consistent, acyclic, aligned to
the 28-concept question bank, and reproducibly fingerprinted. Its relations are
still proposals awaiting independent review.

## Allowed After Independent Review

The proposed prerequisite relations were independently reviewed by Web
Development experts, with agreement and disputed edges reported transparently.

## Not Allowed Without Stronger Evidence

- The graph is the objectively correct Web Development curriculum.
- Every accepted edge is universally necessary for all learners and courses.
- Acyclicity proves educational validity.
- Better RQ2 metrics validate an edge or justify changing the graph.

The graph is an experimental input. It must not be tuned against test outcomes.
"""


def _version_alignment(
    candidate: dict[str, Any], candidate_hash: str, audit: dict[str, Any]
) -> str:
    source_hash = sha256(DEFAULT_SOURCE)
    last_hash = sha256(LAST_RUN_GRAPH)
    report_hash = sha256(LAST_RUN_REPORT)
    manifest_hash = sha256(LAST_RUN_MANIFEST)
    legacy_hash = sha256(LEGACY_PACK) if LEGACY_PACK.exists() else "missing"
    return f"""# Graph Version Alignment

## Verdict

The graph used by the last pipeline-validation run is not the current 32+3
knowledge graph. The historical run used the 33-edge LMS export identified by
SHA-256 `{last_hash}`. Its report is internally consistent with that input, but
it must not be described as an experiment over the candidate graph.

`{GRAPH_VERSION}` is the sole review candidate. It is **not frozen** and must not
be used to rerun the main RQ2 experiment until independent review is complete.

## Alignment Matrix

| Artifact | Graph version/hash | Nodes | Prerequisite | Supports | Total | Consistent? |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| Current `knowledge_graph.json` | no declared version / `{source_hash}` | 28 | 32 | 3 | 35 | YES with candidate semantics |
| Candidate graph | `{GRAPH_VERSION}` / `{candidate_hash}` | {audit['nodes']} | {audit['prerequisite_edges']} | {audit['supports_edges']} | {audit['total_relations']} | YES; pending review |
| Historical pipeline graph | LMS export / `{last_hash}` | 28 | 33 proposed-as-hard | 0 | 33 | NO; different edge set |
| Historical report | file hash `{report_hash}` | 28 | 33 proposed-as-hard | 0 | 33 | YES only with historical graph |
| Historical manifest | file hash `{manifest_hash}`; graph hash absent | 28 | 33 | 0 | 33 | PARTIAL; path exists, fingerprint absent |
| Legacy quiz-pack embedded graph | pack 1.0.0 / `{legacy_hash}` | 28 | 41 | 0 | 41 | NO; legacy graph |
| Path adapter/config | no pinned graph version/hash | input-dependent | filters proposed/prerequisite | excluded | input-dependent | PARTIAL; must pin candidate after freeze |

## Mismatch Source

The current source graph, the LMS-exported graph, and the legacy quiz-pack graph
were curated independently. The historical validation manifest points to the LMS
export, and `adapt_webdev_graph` converted all 33 `proposed_prerequisite` edges
to hard `prerequisite` edges. Therefore the old report's count of 33 is a truthful
description of that run, not the count of the current candidate.

No historical report or migration was rewritten, and RQ2 was not rerun.

## Supports Usage Audit

1. Supports edges may enter the EIS input list, but `_normalize_graph` skips them.
2. They are not mixed into the prerequisite adjacency maps.
3. They are excluded from topological sorting.
4. They are excluded from root-gap detection.
5. They are excluded from hard prerequisite coverage calculations.
6. They are excluded from prerequisite-deficiency priority scoring.
7. Core EIS currently ignores them; they remain optional UI/explanation metadata.

The validation runner also imports only `prerequisite` or historical
`proposed_prerequisite` edges. A regression test now verifies the actual EIS
loader returns empty prerequisite/downstream maps for a supports-only graph.

## Structural Audit

- Unique nodes: {audit['unique_nodes']} of {audit['nodes']}.
- Missing endpoints: {len(audit['missing_endpoints'])}.
- Self-loops: {len(audit['self_loops'])}.
- Duplicate edges: {len(audit['duplicate_edges'])}.
- Contradictory relations: {len(audit['contradictory_relations'])}.
- Prerequisite DAG: {str(audit['prerequisite_is_dag']).upper()}.
- Question-bank name mismatches: {len(audit['name_mismatches'])}.
- Same-level prerequisite edges requiring descriptive review: {', '.join(audit['same_level_prerequisite_edges'])}.
- Reversed-level prerequisite edges: {len(audit['reversed_level_prerequisite_edges'])}.

Equal level values do not invalidate an edge; reviewers should inspect those six
relations. No edge was removed or changed based on level or experimental output.

## RQ2 Use

`learner mastery + weak concepts + prerequisite graph -> root gaps -> candidate
learning concepts -> priority -> topologically ordered learning path`.

Only `prerequisite` participates in hard structure. `supports` remains soft,
optional information and cannot create roots, mandatory insertions, violations,
or topological constraints.

## Freeze Blockers

1. Two independent reviewers have not completed the 32 prerequisite decisions.
2. All evidence references remain `internal_rationale_only: pending`.
3. Disputes, exact agreement, both-acceptance rate, and Cohen's kappa are unavailable.
4. Code/config and the next run manifest do not yet pin the candidate hash.

`GRAPH_FREEZE.md` is intentionally not created while these blockers remain.
"""


def _readme(candidate_hash: str) -> str:
    return f"""# Web Development Graph Validation

Candidate: `{GRAPH_VERSION}`  
SHA-256: `{candidate_hash}`  
Status: **CANDIDATE_NOT_FROZEN**

## Files

- `knowledge_graph_vFinal_candidate.json`: normalized review candidate.
- `prerequisite_edge_review.csv`: one row per hard prerequisite edge.
- `expert_graph_review_form.md`: independent-review questionnaire.
- `version_alignment.md`: version/count/code-use audit and freeze blockers.
- `graph_claims.md`: allowed and prohibited claims.
- `structural_audit.json`: machine-readable structural validation result.

Do not run the main RQ2 experiment with this candidate until review is completed
and a separate `GRAPH_FREEZE.md` records the final immutable fingerprint.
"""


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, default=DEFAULT_SOURCE)
    parser.add_argument("--question-bank", type=Path, default=DEFAULT_QUESTION_BANK)
    parser.add_argument(
        "--output-dir", type=Path, default=Path(__file__).resolve().parent
    )
    args = parser.parse_args()

    source = json.loads(args.source.read_text(encoding="utf-8-sig"))
    question_bank = json.loads(args.question_bank.read_text(encoding="utf-8-sig"))
    candidate = build_candidate_graph(source)
    audit = audit_graph(candidate, question_bank)
    if not (
        audit["nodes"] == audit["unique_nodes"] == 28
        and audit["prerequisite_edges"] == 32
        and audit["supports_edges"] == 3
        and audit["prerequisite_is_dag"]
        and not audit["missing_endpoints"]
        and not audit["self_loops"]
        and not audit["duplicate_edges"]
        and not audit["contradictory_relations"]
        and not audit["name_mismatches"]
    ):
        raise SystemExit(
            "Graph validation failed; candidate artifacts were not promoted"
        )

    args.output_dir.mkdir(parents=True, exist_ok=True)
    candidate_path = args.output_dir / "knowledge_graph_vFinal_candidate.json"
    candidate_path.write_text(
        json.dumps(candidate, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    candidate_hash = sha256(candidate_path)
    audit["candidate_sha256"] = candidate_hash
    (args.output_dir / "structural_audit.json").write_text(
        json.dumps(audit, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    _write_review_csv(args.output_dir / "prerequisite_edge_review.csv", candidate)
    (args.output_dir / "expert_graph_review_form.md").write_text(
        _expert_form(candidate), encoding="utf-8"
    )
    (args.output_dir / "graph_claims.md").write_text(
        _claims_document(), encoding="utf-8"
    )
    (args.output_dir / "version_alignment.md").write_text(
        _version_alignment(candidate, candidate_hash, audit), encoding="utf-8"
    )
    (args.output_dir / "README.md").write_text(
        _readme(candidate_hash), encoding="utf-8"
    )
    print(
        json.dumps(
            {
                "status": "candidate_generated_not_frozen",
                "graphVersion": GRAPH_VERSION,
                "sha256": candidate_hash,
                "nodes": audit["nodes"],
                "prerequisite": audit["prerequisite_edges"],
                "supports": audit["supports_edges"],
                "total": audit["total_relations"],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
