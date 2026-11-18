# Gate V targeted remediation: GV-07 and GV-08

Status: `GATE_V_REMEDIATION_READY_FOR_REVIEW / EXECUTION_NOT_AUTHORIZED`.

Frozen authority: `../phase_02_frozen/PROTOCOL_V2_FROZEN.md`, O04/O05/O07/O08, and the retained primary-outcome definition in `source_snapshot/phase_02a/06_OUTCOME_AND_METRIC_DEFINITIONS.md`. These prescribe a primary outcome in `[-1,1]`, missing only for an empty baseline true-weak set, zero outcome with zero actions and a nonempty true-weak set, and exactly `min(budget, estimated_weak_count)` actions. No protocol value or file was altered.

GV-07: `validate_outcome_record` requires `primary=None` and exact reason `EMPTY_BASELINE_TRUE_WEAK_SET` iff `true_weak_count=0`. Positive true-weak count requires a numeric primary and no reason. `pair_rows` checks every input row and the matched learner's count/action symmetry before excluding a valid empty-baseline pair. `validate_cell_binding` checks every policy outcome in the condition, including policies outside the current contrast, and checks within-learner count/action consistency. A positive-count missing primary raises `ContractError` and fails the condition; it cannot be silently excluded.

GV-08: the same validator requires finite real primary within `[-1,1]`, integer positive IDs/budget, weak-set counts within the frozen 28-concept domain, and actual actions equal to the frozen equal-cap prefix. A no-action, nonempty-true-weak record must have primary zero. `pair_rows` and both confirmatory/exploratory condition entry paths invoke this validation before E80/G20 aggregation, bootstrap or Holm adjustment.

Original failures were reproduced on hand-constructed toy rows before the fix. Details and the passing regression suite are in `06_REGRESSION_TEST_REPORT.md`. The reviewer-named `GATE_V_REREVIEW_INDEPENDENT_AUDIT.md` was not located as a standalone file or inside `Gate_V_Rereview.zip`; the owner's explicit GV-07/GV-08 descriptions were used. This limits exact finding-by-finding reconciliation, not fixture verification.

No Simulation V2 study execution, research learner or graph-variant generation, empirical outcome, p-value, or confidence interval occurred. Gate V is not self-approved.
