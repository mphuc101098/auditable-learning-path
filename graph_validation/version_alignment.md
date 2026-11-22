# Graph Version Alignment

## Verdict

The graph used by the last pipeline-validation run is not the current 32+3
knowledge graph. The historical run used the 33-edge LMS export identified by
SHA-256 `966196a9b95862d1524b67080642e65a7329de5c3414dd517a42479ecda583f5`. Its report is internally consistent with that input, but
it must not be described as an experiment over the candidate graph.

`webdev-concept-graph-vfinal-candidate-1` is the sole review candidate. It is **not frozen** and must not
be used to rerun the main RQ2 experiment until independent review is complete.

## Alignment Matrix

| Artifact | Graph version/hash | Nodes | Prerequisite | Supports | Total | Consistent? |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| Current `knowledge_graph.json` | no declared version / `d39f4f7632b08e5336971e624d176e2dee50a5b8d4bc3d338997f724d41cab29` | 28 | 32 | 3 | 35 | YES with candidate semantics |
| Candidate graph | `webdev-concept-graph-vfinal-candidate-1` / `7ac83d1bc625705dd8b9de5e5294dc666cad156897abfbe021ab17c6a928cf1b` | 28 | 32 | 3 | 35 | YES; pending review |
| Historical pipeline graph | LMS export / `966196a9b95862d1524b67080642e65a7329de5c3414dd517a42479ecda583f5` | 28 | 33 proposed-as-hard | 0 | 33 | NO; different edge set |
| Historical report | file hash `fbd2b16cc842ab201968f1131bc730f9619b446d8c220ead48dde3f024d9a9c1` | 28 | 33 proposed-as-hard | 0 | 33 | YES only with historical graph |
| Historical manifest | file hash `32f4c897af6cfca1b9c7d30d00b2832c37499f45343634a4c211ab0ce363fdcd`; graph hash absent | 28 | 33 | 0 | 33 | PARTIAL; path exists, fingerprint absent |
| Legacy quiz-pack embedded graph | pack 1.0.0 / `42f336443b35954097a9319c427c0074195675258c9b24ca88a17fe3dd0d1292` | 28 | 41 | 0 | 41 | NO; legacy graph |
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

- Unique nodes: 28 of 28.
- Missing endpoints: 0.
- Self-loops: 0.
- Duplicate edges: 0.
- Contradictory relations: 0.
- Prerequisite DAG: TRUE.
- Question-bank name mismatches: 0.
- Same-level prerequisite edges requiring descriptive review: P015, P016, P025, P026, P028, P031.
- Reversed-level prerequisite edges: 0.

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
