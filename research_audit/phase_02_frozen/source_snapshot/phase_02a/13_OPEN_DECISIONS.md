# Decisions required before any Simulation V2 execution

Status: `REVIEW_QUEUE / NOT_EXECUTED`. These items do not prevent methodological review of this candidate, but **do prevent freeze or execution** until resolved explicitly. Silence is not approval.

| ID | Approval decision | Current candidate default / consequence |
|---|---|---|
| O01 | Accept the artificial environment families and numerical constants? | A0, B gamma .25/2.5, C transfer tau .15 and squared gap; none are empirically calibrated. A change requires a new approved version before output. |
| O02 | Accept fixed decision graph despite D03 pending metadata? | Use exact hashed graph as a computational comparator, disclose D03 and forbid expert-validity claims. If this is unacceptable, stop; do not alter the frozen graph. |
| O03 | Accept six fixed environment graph treatments and one transform seed versus multiple graph replicates? | Proposed inference conditions on one variant per treatment. Multiple independently sampled variants would require a larger, separately budgeted hierarchy. |
| O04 | Accept weak-set-only action semantics and no repeats/ancestor insertion? | Matches current B1/B3/P path-set contract; avoids unequal action counts, but does not test curriculum expansion or spaced study. |
| O05 | Accept primary metric and lack of practically important-difference cutoff? | Latent true-weak gain is specified; no defensible real-world MID exists for this artificial scale. |
| O06 | Accept 98-cell one-factor design, 40 x 30 clusters/learners, 2 GB free-disk preflight? | Covers named axes without full interaction grid. If extra interaction/transition-noise sweeps are essential, revise before running. |
| O07 | Accept 16-test Holm family and remaining exploratory contrasts? | Avoids treating all 98 cells as confirmatory. Adjustments cannot be selected after viewing results. |
| O08 | Accept synthetic-only claim boundary and evidence archive requirements? | No real-student effectiveness, graph causal validity, or Priority optimality claim. Preserve unfavorable and failed cells. |

Independent reviewer should sign off on feasibility, fixed transformations, separation of truth from policy, primary estimand, clustering and negative controls. After that, an *additional explicit human authorization* is needed to implement/execute the frozen V2 protocol. This Phase 02A stops here. `NOT_EXECUTED`.
