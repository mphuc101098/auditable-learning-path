# Simulation V2: Gate F frozen protocol

Version: `Simulation-V2-Gate-F-2026-10-14`  
Status: `GATE_F_FROZEN / EXECUTION_NOT_AUTHORIZED / NOT_EXECUTED`

This is a versioned, document-only snapshot of the 28 files independently reviewed in `Gate_F_Audit.zip`. The ZIP SHA-256 is `576ce5ade4f453a86c54a89bdfc4d8c90c32c53958f1571c61b667b832fe6f57`; every reviewed ZIP entry was byte-compared with its workspace source before copying. The review and project-owner decision authorize this protocol freeze only. Original candidate files retain their historical `NOT_FROZEN` labels; those labels describe their pre-freeze state, not this snapshot.

## Normative order

The 14 files in `source_snapshot/phase_02a_revision/` are normative, read together. The six final correction addenda (`FINAL_REVIEW_RESPONSE.md`, `TRANSITION_MATH_AUDIT.md`, `EXPLORATORY_INTERACTION_LEDGER.md`, `CONFIRMATORY_REPORTING_POLICY.md`, `GRAPH_VARIANT_INFERENCE_SCOPE.md`, `FINAL_GATE_F_CHECKLIST.md`) clarify the numbered revised files. The 14 earlier `source_snapshot/phase_02a/` files are audit history; only their policy and outcome definitions explicitly retained by revised file `06_REVISED_PROTOCOL_FREEZE_CANDIDATE.md` remain normative. If old and revised wording differs, revised wording controls. This freeze does not change approved parameters.

## Frozen design

- O01: Artificial baseline and transition families A0, B-weak, B-strong, C-transfer, bounded learning factors and fixed transition noise. Equations and bounds are exactly those in `01_REVISED_SIMULATOR_SPEC.md` and `TRANSITION_MATH_AUDIT.md`; these are simulation assumptions, not human-calibrated parameters.
- O02: The original 28-node decision Graph with 29 hard prerequisites and five support edges is a computational comparator only. D03 expert validity remains pending. A0 has no causal environment graph; B/C use an exact or defined altered environment graph.
- O03: Five sequential feasible-edit mismatch treatments, 20 independently seeded draws each; duplicate resulting graph hashes remain as separate seed draws. Four learner replications of 20 learners are nested within each altered graph. Exact/A0 cells use 80 replications of 20 learners.
- O04: Seven policies use the same estimated weak set, distinct weak-concept actions only, no repeated action or non-weak ancestor insertion. Each takes exactly the prefix `min(b, |W|)` for budget 5 or 10. Policies never see latent truth or environment Graph.
- O05: Sole primary outcome is mean change in hidden latent mastery over baseline true-weak concepts. Empty true-weak set makes the primary outcome unavailable for every policy; empty estimated weak set with nonempty true-weak set gives zero actions and primary outcome zero.
- O06: Exactly 98 nonduplicate scenario-budget cells: 38 core and 60 one-factor sensitivity, with 10 prespecified focused cells nested in core. The complete keyed design is `EXPERIMENT_MANIFEST.json`.
- O07: Exactly H01-H16 form one two-sided Holm family. Four prespecified interaction classes and the strength-by-mismatch difference-of-differences are exploratory, outside the family. See `STATISTICAL_ANALYSIS_FROZEN.md`.
- O08: Preserve all positive, negative, null, empty, incomplete and failed cells and raw diagnostics. Claims are conditional synthetic simulated learning gain only.

Baseline response generation, BKT estimator, threshold, policies, graph edits, transition equations, estimands, bootstrap, failure handling and cost envelope are bound by the copied source files. The master seed is `20261014` with independently hash-derived domains described in `PARAMETER_AND_SEED_MANIFEST.json`. Exact RNG engine/version, canonical serialization and derived child-seed map must be bound in a separately reviewed pre-execution manifest after implementation; no learner outcomes may be drawn before that.

Projected workload is 156,800 learner-condition records, 1,097,600 policy outcomes and at most 10,976,000 transition actions. The 1-12 hour runtime range and 8 GB free-disk preflight are planning assumptions, not measurements. No V2 graph variant, learner, policy outcome, p-value or confidence interval was generated here.

## Separate gates

This Gate F freezes methodology, not implementation. Implementation requires separate authorization. Execution requires another explicit owner authorization after source/runtime/graph/seed manifests and fixture validity are reviewed. Any material protocol change requires a new reviewed version and freeze; this snapshot is never edited in place.
