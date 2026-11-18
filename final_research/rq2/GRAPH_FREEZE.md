# RQ2 Knowledge Graph Freeze

Freeze date: `2026-08-30`

```text
GRAPH_FROZEN = true
GRAPH_FREEZE = PASS
```

## Frozen Binding

| Field | Value |
| --- | --- |
| Source graph | `graph_validation/knowledge_graph_vFinal_candidate.json` |
| Source graph version | `webdev-concept-graph-vfinal-candidate-1` |
| Source graph SHA-256 | `7ac83d1bc625705dd8b9de5e5294dc666cad156897abfbe021ab17c6a928cf1b` |
| Frozen adjudicated graph | `final_research/rq2/adjudicated/knowledge_graph_adjudicated.json` |
| Frozen adjudicated graph version | `webdev-concept-graph-vfinal-candidate-1-step02-candidate` |
| Frozen graph SHA-256 | `baa46bb6dd54ac09a28dd5ea82d4745da86167a8433969bcc6d53b3a371b7769` |
| Concepts | 28 |
| Prerequisite edges | 29 |
| Supports edges | 5 |

The JSON retains its Step 02 `ADJUDICATED_CANDIDATE_NOT_FROZEN` marker so the
validated bytes and hash do not change. This freeze document is the Step 03
authority that promotes that exact candidate hash to the frozen graph input.

## Expert Review Binding

| Raw return | SHA-256 |
| --- | --- |
| Reviewer 1 graph | `7311bfefb24770a234143f881fce79b907cc88af8e41a4b53d9b8c9209d38bfa` |
| Reviewer 2 graph | `f54c25c74c100c79a16327138daee86fd0706968d5ee54188f6e8cdde32a0c32` |
| Pre-adjudication agreement | `dc3878c62667dc4edecf7d0c371d349ef17a62c51b1b8ff9a5e8b090c1d392bd` |
| Human adjudication | `8f7c21f6fba4fbbbcf51b1b2a3c4882e18cfd49a25467ac85d3ce6296a77acbd` |

The 35 original relations had complete paired reviews. Pre-adjudication raw
agreement was 0.9062 for prerequisites and 1.0000 for supports.

## Frozen Decisions

- `P015`: converted to `supports`; `hard_constraint=false`.
- `P016`: removed.
- `P027`: converted to `supports`; `hard_constraint=false`.
- All 28 concept nodes and every unrelated edge are semantically unchanged
  from the source candidate.

## Structural And Runtime Validation

```text
DAG = PASS
SUPPORTS_HARD_LOGIC_ISOLATION = PASS
RUNTIME_GRAPH_HASH_MATCH = PASS
```

The runtime loader was built twice: once from all serialized relations and
once from prerequisite relations only. Their hard-prerequisite maps are
identical, proving supports do not enter root-gap or topological hard logic.

| Runtime binding | SHA-256 |
| --- | --- |
| Runtime graph source artifact | `baa46bb6dd54ac09a28dd5ea82d4745da86167a8433969bcc6d53b3a371b7769` |
| Frozen graph artifact | `baa46bb6dd54ac09a28dd5ea82d4745da86167a8433969bcc6d53b3a371b7769` |
| Canonical hard-runtime semantics | `d92ab3b3ee9570d87edf7ff498a8163b2174de902fb015532843ac9db69801cf` |

The runtime source hash equals the frozen artifact hash. The separate
canonical semantics hash binds the sorted concept catalog and prerequisite
map loaded by `HardGraph`.

## Limitations

The graph is an expert-reviewed structural model for this 28-concept WebDev
scope. It does not prove instructional causality or completeness outside that
scope. Supports remain explanatory only and must never be promoted to hard
prerequisites without a new review and freeze version.
