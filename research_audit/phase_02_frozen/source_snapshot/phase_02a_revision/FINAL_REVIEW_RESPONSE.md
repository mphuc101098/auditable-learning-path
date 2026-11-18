# Final methodological corrections: response ledger

Status: `DESIGN_ONLY / NOT_EXECUTED / NOT_FROZEN`. This addendum governs interpretation of the revised candidate alongside files `00`-`07`. It does not authorize implementation, simulation, Graph edits, or manuscript changes.

| Review issue | Correction and evidence location | Remaining boundary |
|---|---|---|
| A0 interpretation | A0 switches off latent prerequisite dependence; it **does not impose equal expected outcomes across policies**. Different selected concepts under budgets 5/10, estimated mastery, difficulty and heterogeneous rates can yield different gains. See `TRANSITION_MATH_AUDIT.md` and revised `03_INTERACTION_EXPERIMENT_DESIGN.md`. | A0 policy contrast is a diagnostic for mechanism attribution, not an exact zero-effect test; no exchangeability assumption is asserted. |
| Four interaction questions | `EXPLORATORY_INTERACTION_LEDGER.md` predefines strength x Graph, strength x Priority, mismatch x Graph and mismatch x Priority effects at both budgets, plus their difference-of-differences. | Exploratory CIs only; H01-H16 unchanged. Significance in one condition but not another is **not** evidence of interaction. |
| Transition validity | `TRANSITION_MATH_AUDIT.md` gives coefficients, derivatives, limiting cases, high-degree transfer bounds, clipping/noise behavior and possible structural favoritism. | All constants remain controlled artificial assumptions, not fitted learning parameters. |
| Graph variant inference | `GRAPH_VARIANT_INFERENCE_SCOPE.md` defines five treatment-specific, sequential DAG perturbation distributions; 20 independent seed draws/treatment, duplicates retained; graph draw is upper-level mismatch unit. | Generalizes only to these generators/seeded draws as modeled, not arbitrary erroneous graphs or a pedagogically true graph. |
| Confirmatory reporting | `CONFIRMATORY_REPORTING_POLICY.md` retains all 16 two-sided raw p-values in one Holm family, describes 95% bootstrap CIs as unadjusted, and predefines conservative simultaneous t intervals. | Approximate t/CI inference, especially with 20 graph draws; effect size and scenario context remain mandatory. |
| Empty sets/action parity | `FINAL_GATE_F_CHECKLIST.md` specifies true-weak, estimated-weak, overlap, zero-action, failed-run and action-count fields with policy-invariant inclusion. | Empty true-weak cases are undefined for primary Y, not missing-at-random estimates of it. |
| Resource/evidence | `FINAL_GATE_F_CHECKLIST.md` enumerates all 98 scenario cells and 10 focused cells arithmetically; `05_COMPUTATIONAL_FEASIBILITY.md` remains the cost envelope. | Counts are design arithmetic, **not observed execution**. No outcome, including negative or failed, may be silently dropped. |

Previously provisional O02/O04/O05/O08 boundaries remain: fixed Graph hash as computational comparator only; weak-set-only distinct actions; true-weak latent gain as sole primary outcome; synthetic-only claims. O01/O03/O06/O07 are resolved *at protocol-description level* by this addendum but still require human approval. See `07_REMAINING_OPEN_DECISIONS.md` and `FINAL_GATE_F_CHECKLIST.md`.

Review conclusion: candidate can be submitted for a **human Gate F freeze decision**. It is neither frozen nor authorized for implementation/execution. Every planned empirical result: `NOT_EXECUTED`.
