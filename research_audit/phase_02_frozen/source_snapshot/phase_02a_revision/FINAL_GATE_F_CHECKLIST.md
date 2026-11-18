# Gate F readiness checklist, not a freeze declaration

Status: `READY_FOR_HUMAN_FREEZE_DECISION / NOT_FROZEN / NOT_EXECUTED`. This is a **design audit**, not implementation verification. Human Gate F approval and a later separate implementation/execution authorization are still required.

## Complete prospective cell manifest

| Block | Environment settings | Graph modes | Budgets | Cell count |
|---|---|---|---|---:|
| Core A0 | A0 | Causal environment off; unperturbed `G_D` for decisions | 5,10 | `1*1*2=2` |
| Core dependent | B-weak, B-strong, C-transfer | EXACT, MISSING6, EXTRA6, REVERSE6, PARTIAL_LOW3, PARTIAL_HIGH9 | 5,10 | `3*6*2=36` |
| Sensitivity | Axis `eta`, response discrimination `D`, learner-rate width `h`; each has predeclared low/high endpoints | For each axis/end: A0; B-strong EXACT/PARTIAL_HIGH9; C-transfer EXACT/PARTIAL_HIGH9 | 5,10 | `3*2*5*2=60` |
| **Total** | | | | **98** |

The 10 focused cells are core A0(2), B-weak EXACT/PARTIAL_HIGH9(4), B-strong EXACT/PARTIAL_HIGH9(4); **not extra cells**. Of 98 cells, 44 are A0/EXACT and 54 use mismatch; with 20 graph draws per mismatch cell the projected graph-instance ledger has `44+54*20=1,124` rows. The five mismatch treatments yield **100 seed-draw records**, potentially fewer than 100 unique graph hashes. A future machine-readable manifest must list one row for each of these 98 uniquely keyed scenario-budget combinations and the graph-instance expansion before execution. Arithmetic here is checked by independent factor multiplication; no simulation was run to generate it.

## Must be satisfied and evidenced before human Gate F signature

- [ ] Independent reviewer approves the scenario assumptions, mathematical audit, graph-generator distribution and limited inferential scope in the six final correction files.
- [ ] O01-O08 in `07_REMAINING_OPEN_DECISIONS.md` each have an explicit signed disposition; D03 graph metadata remains a disclosed provenance limitation, not silently changed.
- [ ] The **protocol freeze record** binds the final approved documents and their SHA-256 values, exact input-graph SHA, intended master/derived seed rules, full 98-cell design enumeration, H01-H16 ledger, four exploratory interaction classes, output schemas and planned validity checks. Future code, dependency and altered-graph hashes are explicitly `NOT_AVAILABLE`; do not invent them or make them a precondition for this document-only decision.
- [ ] Every learner record is specified to carry `true_weak_count=|T|`, `estimated_weak_count=|W|`, `weak_overlap_count=|T∩W|`, requested budget, `actual_actions=min(b,|W|)`, empty-path flag, primary-outcome availability/reason, policy, graph draw/replication IDs and state hashes. Aggregate reports give distributions and counts by scenario, graph draw, policy and budget.
- [ ] `|T|=0`: primary `Y` unavailable for **all** policies, preserve record and denominator; `|T|>0, |W|=0`: every policy executes zero actions and has `Y=0`; no policy-specific removal. Empty paths and budget exhaustion are separately counted. Any unequal action count or nonfinite value is a failure, not an exclusion.
- [ ] The future failure-ledger schema requires failed graph draws, replications, outcome rows, checksum mismatches and reruns to retain stage, ID, cause, status, partial artifacts and reviewed disposition. The future full 98-cell ledger must include negative, null, empty, incomplete and failed cells; none may be dropped to favor a policy.
- [ ] Confirmatory output schema stores all H01-H16 raw p-values in one Holm family, adjusted q-values, signed effects, descriptive unadjusted 95% clustered CIs and predeclared Bonferroni t intervals; exploratory interactions cannot be called confirmatory.
- [ ] Hardware/storage review accepts the analytical cost envelope (up to 1,097,600 policy outcomes and 10,976,000 action calls) and size-derived 8 GB free-disk preflight, without claiming measured runtime, memory or power.
- [ ] V1, original graph, frozen RQ1/RQ2 data, Paper and Thesis are not modified by this protocol revision. Re-check available published hashes (especially the graph SHA); do not claim byte-level checks for artifacts without a recorded baseline. No V2 policy outcome has been inspected before Gate F.

## Required after Gate F, before any V2 outcome execution

- [ ] Obtain explicit authorization for implementation work. Implement and review code/validity fixtures without generating study learners or inspecting pilot policy rankings.
- [ ] Fixtures confirm latent truth/BKT separation; policy cannot read `z` or `G_E`; transition cannot read PDS/Priority; A0 is graph-invariant; graph edits meet exact counts/DAG rules; 20 seed draws/treatment are retained even with duplicate hashes; paired initial state/response and no future-state leakage hold.
- [ ] Create a **pre-execution manifest** binding SHA-256 of final protocol/config, all source and analysis modules, dependency/runtime versions, original graph, every materialized graph variant and operation log, exact random-stream serialization, full cell manifest, and output/restart rules. Review it before drawing V2 study learners.
- [ ] Check actual free disk against the approved preflight and verify archival/failure-ledger destinations. Obtain a **separate explicit authorization to execute**; protocol freeze or implementation approval alone does not permit the run.

**Gate F decision:** human explicitly `APPROVE FREEZE` or `REQUEST REVISION` after reviewing the complete **protocol**; future implementation hashes are not yet available. This document itself does **not** freeze or implement anything. Post-F implementation and outcome execution each require explicit authorization as described above. No learner profile, pilot policy outcome, synthetic effect, p-value or CI has been generated in this phase. `NOT_EXECUTED`.
