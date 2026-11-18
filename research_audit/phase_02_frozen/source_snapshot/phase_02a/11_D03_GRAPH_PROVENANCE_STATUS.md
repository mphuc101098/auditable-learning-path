# D03: original graph provenance and simulation mismatch are different issues

Status: `READ_ONLY_SOURCE_AUDIT / V2_NOT_EXECUTED`. No graph or review source was edited. This note reconciles *documented* source records only; it does not certify reviewer identity, comprehensive pedagogical truth, or a completed blinded path review.

## Immutable input chain

1. Source candidate `graph_validation/knowledge_graph_vFinal_candidate.json`, SHA-256 `7ac83d1bc625705dd8b9de5e5294dc666cad156897abfbe021ab17c6a928cf1b`, had 35 relations reviewed in the received reviewer forms.
2. `final_research/rq2/review/received/reviewer_1/graph_reviewer_1.csv` and `.../reviewer_2/graph_reviewer_2.csv` each contain 35 filled edge rows. Reported raw agreement was 0.9062 over 32 original prerequisites and 1.0000 over three supports (`review/results/pre_adjudication_agreement.md`). The three prerequisite disagreements were P015/P016/P027.
3. `review/received/adjudication/adjudication_decisions_completed.csv` and `review/ADJUDICATION_REPORT.md` record targeted human actions: P015 and P027 converted to `supports`; P016 removed. `adjudicated/adjudication_change_manifest.json` binds those changes and the new graph hash. The 29 retained hard prerequisite edges have matching original `Yes` decisions in the two received forms, but **those form rows are not carried into the JSON validation fields**.
4. `final_research/rq2/GRAPH_FREEZE.md` binds the resulting 28-node/29-hard/5-support JSON by SHA-256 `baa46bb6dd54ac09a28dd5ea82d4745da86167a8433969bcc6d53b3a371b7769` as the Step 03 frozen computational input. It explicitly explains why the JSON still contains its earlier `ADJUDICATED_CANDIDATE_NOT_FROZEN` marker: freezing binds unchanged bytes rather than rewriting them. This is a **computational freeze**, not an assertion that each edge's serialized validation field has been updated.
5. Direct inspection of that JSON finds `validation.status=pending_review` on all 34 retained edges and null expert decision fields on the 29 hard edges. P015/P027 are serialized as non-hard supports; P016 is absent. The separate review/adjudication records partly explain how this state arose but do not erase the metadata discrepancy.

## D03 disposition

`D03 = PARTIALLY_RECONCILED, NOT_CLOSED_FOR_EXPERT_VALIDITY`. The graph's computational identity, structural changes, review-form rows and targeted adjudication are traceable. The per-edge JSON metadata is still pending; do **not** silently replace it, relabel it as approved, or claim fully verified prerequisite causality. Preserve pending status where an approval is not evidenced in the artifact. A future **read-only edge-level provenance matrix** should bind final edge ID, source edge, both raw decisions and comments, adjudication record if any, final relation, graph SHA, and any remaining verification gap; an independent human must review it before a broad graph-validity claim. Completed blinded path-quality forms remain separate and unavailable according to Phase 01B.

V2 graph mismatch deliberately perturbs a *synthetic latent environment* relative to the unchanged computational decision graph. It tests policy robustness to assumed structure; it neither validates nor repairs D03. Match between `G_D` and `G_E` is a modeling assumption, not expert approval. `NOT_EXECUTED`.
