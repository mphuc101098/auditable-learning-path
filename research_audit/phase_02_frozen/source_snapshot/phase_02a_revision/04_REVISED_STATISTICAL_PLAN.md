# Revised estimands, complete test ledger and hierarchical uncertainty

Status: `DESIGN_ONLY / NOT_EXECUTED`. Primary outcome `Y` is the average change in hidden latent mastery over concepts truly below `.50` *at baseline*. For each learner, `Y_p-Y_q` is paired because policies share baseline, response history and action count. Learners with empty baseline true-weak set have undefined primary `Y` for **all** policies and are omitted only from primary estimation, with reasons/counts preserved. An empty estimated weak set gives every policy zero actions and, if the true-weak set is nonempty, `Y=0`. Nonfinite/missing/unequal-action rows are run failures, not selective exclusions.

For exact-graph/A0 conditions, average eligible learner differences within each of **80 independent learner-environment replications**, then average those 80 replication means equally. Unit `E80` denotes those replications, conditional on the one original decision graph and exact/empty environment. For mismatch, average within each of four nested learner replications and then within each of **20 independently generated graph variants**; average the 20 variant means equally. Unit `G20` denotes graph variants sampled from the *defined transformation algorithm*, not all possible wrong graphs. Exact counterparts reused in paired mismatch analyses are referenced once; do not inflate `n` by duplication. Both estimands are absolute latent-mastery-point differences on `[-2,2]` for policy contrasts.

## Complete confirmatory family: exactly 16 tests

Every row tests two-sided `H0: mean(Y_A-Y_B)=0` against unequal mean. Outcome is the **same primary Y** in all rows; estimand is the condition-specific equally weighted mean paired effect above. `E80` uses an 80-replication bootstrap CI and t test on replication means; `G20` uses a hierarchical graph/replication bootstrap CI and a t test on 20 graph means. CI means 4,000 percentile resamples, two-sided 95%, unadjusted descriptive interval. All 16 raw two-sided p-values are Holm-adjusted **together in one family**; only adjusted p-values may support a confirmatory statistical label. A t approximation with 20 graph units may be weak; report graph-mean distributions and bootstrap/t interval disagreement rather than replacing the test post hoc.

| Hypothesis | Environment (`G_E`) | Budget | Contrast A-B | Unit / CI | Why included |
|---|---|---:|---|---|---|
| H01 | A0 (no dependency) | 5 | B3-B1 | E80 / replication bootstrap | Structural negative control, short budget |
| H02 | A0 (no dependency) | 5 | P-B3 | E80 / replication bootstrap | Ranking negative control, short budget |
| H03 | A0 (no dependency) | 10 | B3-B1 | E80 / replication bootstrap | Structural negative control, longer budget |
| H04 | A0 (no dependency) | 10 | P-B3 | E80 / replication bootstrap | Ranking negative control, longer budget |
| H05 | B-weak, exact | 5 | B3-B1 | E80 / replication bootstrap | Weak-dependency structural effect |
| H06 | B-weak, exact | 5 | P-B3 | E80 / replication bootstrap | Weak-dependency ranking increment |
| H07 | B-weak, exact | 10 | B3-B1 | E80 / replication bootstrap | Weak-dependency budget sensitivity |
| H08 | B-weak, exact | 10 | P-B3 | E80 / replication bootstrap | Weak-dependency ranking at 10 |
| H09 | B-strong, exact | 5 | B3-B1 | E80 / replication bootstrap | Strong matched structural effect |
| H10 | B-strong, exact | 5 | P-B3 | E80 / replication bootstrap | Strong matched ranking increment |
| H11 | B-strong, exact | 10 | B3-B1 | E80 / replication bootstrap | Strong matched budget sensitivity |
| H12 | B-strong, exact | 10 | P-B3 | E80 / replication bootstrap | Strong matched ranking at 10 |
| H13 | B-strong, partial-high | 5 | B3-B1 | G20 / hierarchical bootstrap | Strong mismatch structural robustness |
| H14 | B-strong, partial-high | 5 | P-B3 | G20 / hierarchical bootstrap | Strong mismatch ranking robustness |
| H15 | B-strong, partial-high | 10 | B3-B1 | G20 / hierarchical bootstrap | Strong mismatch at longer budget |
| H16 | B-strong, partial-high | 10 | P-B3 | G20 / hierarchical bootstrap | Strong mismatch ranking at 10 |

There are **four prespecified environments x two budgets x two contrasts = 16**, not 16 selected from all possible tests after results. The original candidate's P-G-M confirmatory comparison is moved to exploratory ablation; P-B3 is the simplest directly implemented graph-constrained comparator for the ranking increment. H01-H04 test policy contrasts in a prerequisite-dependency-off A0 environment; they **do not** assume the true effects are zero. P-G-M, P-G-PDS, B3-G-R, B1-RANDOM, C-transfer, other graph-mismatch levels, and one-factor sensitivity remain fully reported but have no confirmatory significance label. The final reporting rules and simultaneous interval procedure are fixed in `CONFIRMATORY_REPORTING_POLICY.md`.

## Bootstrap, interactions and reporting

For E80, resample the 80 replication IDs with replacement, keeping each learner's seven-policy vector and both budgets together. For G20, resample 20 graph-draw IDs with replacement, then resample the four replication IDs within each sampled draw, keeping all learners and policy vectors together. Use 4,000 draws and a separate pre-frozen analysis seed; store draw indices. For mismatch-minus-exact and the four interaction classes in `EXPLORATORY_INTERACTION_LEDGER.md`, recompute paired differences within `(g,r,learner)` first and resample those **jointly**, so repeated exact controls never create false sample size. Report 20 graph-draw estimates, their spread and the unique graph-hash count. These intervals reflect generator-sampled graph variation plus nested learner variation; E80 intervals reflect learner-environment variation conditional on one exact graph. Neither reflects uncertainty about whether the original domain graph is valid for humans.

All scenario cells receive full point effects, 95% clustered CIs, negative/zero/positive counts, learner/replication/graph denominators, and per-variant direction for mismatch. Display forest plots by family/graph/budget, a separate graph-variant distribution, and a signed-effect heatmap with uncertainty legend. No pooled “winner” replaces scenario-level reporting. No defensible real-world minimally important difference is available for artificial `Y`; do not declare a small effect practically important. With 20 graph units, precision/power cannot be guaranteed ex ante without a credible effect variance; no outcome-dependent sample increase is allowed. A future underpowered result is reported as inconclusive, not selectively re-run.

If one graph fails transformation validation, stop before outcomes. If one replication fails after run start, preserve the failure log and raw partial output, label the entire affected condition incomplete, and freeze/review a code correction before a same-seed rerun; do not drop the inconvenient replication. All 98 condition cells appear in the final ledger, including unfavorable, empty and failed cells. Inference remains **conditional synthetic-model inference only**. `NOT_EXECUTED`.
