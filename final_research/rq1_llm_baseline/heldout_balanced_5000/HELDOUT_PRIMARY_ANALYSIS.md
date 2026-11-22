# Held-Out Primary Analysis

Primary comparison: Frozen BKT vs `claude-sonnet-4-6`.
Paired N: 4990.
PRIMARY_COVERAGE_WARNING: NO.

| Metric | BKT | LLM | Difference (positive favors LLM) |
| --- | ---: | ---: | ---: |
| auc | 0.718639 | 0.723667 | 0.005028 |
| log_loss | 0.584758 | 0.769601 | -0.184842 |
| brier | 0.199484 | 0.210723 | -0.011239 |
| rmse | 0.446637 | 0.459046 | -0.012410 |
| accuracy | 0.702004 | 0.695591 | -0.006413 |

Inference uses 1,000 joint learner-level bootstrap replicates with seed 20260818. Holm correction is applied across exactly AUC, LogLoss, Brier, RMSE, and Accuracy.

The Claude AUC and Accuracy intervals include zero, so this run does not show a
clear paired difference for ranking or threshold accuracy. The LogLoss, Brier,
and RMSE improvement intervals are entirely negative under the frozen
positive-favors-LLM orientation, indicating better probability quality for BKT
on the paired rows. This is predictive evidence for this frozen eligible
held-out task, not a universal superiority or mastery-recovery claim.

The supplementary direct-LLM held-out analysis applies to the 604 held-out learners with at least one target satisfying the frozen Direct-LLM eligibility rule. Twenty-one held-out learners had no eligible target because all available TEST targets lacked prior interaction history and therefore could not enter the direct-LLM task without changing the frozen semantics.
