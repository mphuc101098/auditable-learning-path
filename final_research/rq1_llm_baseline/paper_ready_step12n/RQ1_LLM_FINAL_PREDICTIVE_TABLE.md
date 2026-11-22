# Paired Predictive Results

Two distinct comparisons, not a model leaderboard.

## Panel A: Primary

BKT vs Claude Sonnet 4.6; 4,990 paired rows / 604 learners.

| Metric | BKT | Direct LLM | Paired difference | 95% CI | Raw p | Holm-adjusted p | Interpretation |
|---|---:|---:|---:|---|---|---|---|
| AUC | 0.718639 | 0.723667 | +0.005028 | [-0.005189, +0.016306] | 0.338 | 0.540 | No detected difference; not proof of equivalence |
| LogLoss | 0.584758 | 0.769601 | -0.184842 | [-0.230802, -0.140835] | <0.002* | <0.010* | Lower loss for BKT; primary evidence |
| Brier | 0.199484 | 0.210723 | -0.011239 | [-0.016652, -0.006156] | <0.002* | <0.010* | Lower loss for BKT; primary evidence |
| RMSE | 0.446637 | 0.459046 | -0.012410 | [-0.018351, -0.006815] | <0.002* | <0.010* | Lower loss for BKT; primary evidence |
| Accuracy | 0.702004 | 0.695591 | -0.006413 | [-0.017956, +0.004843] | 0.270 | 0.540 | No detected difference; not proof of equivalence |

## Panel B: Supplementary / post-hoc transport recovery

BKT vs Gemini 3.7 Flash; 4,630 paired rows / 604 learners.

Eventual coverage 92.60%; immutable first-shot reliability 51.28%.

| Metric | BKT | Direct LLM | Paired difference | 95% CI | Raw p | Analysis status |
|---|---:|---:|---:|---|---|---|
| AUC | 0.718534 | 0.732692 | +0.014158 | [+0.002454, +0.025819] | 0.020 | Supplementary / post-hoc |
| LogLoss | 0.584296 | 0.594781 | -0.010486 | [-0.022648, +0.002399] | 0.092 | Supplementary / post-hoc |
| Brier | 0.199236 | 0.202312 | -0.003076 | [-0.007984, +0.001824] | 0.208 | Supplementary / post-hoc |
| RMSE | 0.446359 | 0.449791 | -0.003433 | [-0.008834, +0.002042] | 0.208 | Supplementary / post-hoc |
| Accuracy | 0.703456 | 0.700864 | -0.002592 | [-0.014811, +0.009852] | 0.632 | Supplementary / post-hoc |

## Reading the Differences

Positive favors the direct LLM: LLM minus BKT for AUC/Accuracy, BKT minus LLM for loss metrics. BKT denominators differ between panels; do not rank Claude against Gemini across panels.

## Statistical Footnote

The frozen implementation centers each finite bootstrap difference D_b
at the observed difference d and computes
min(1, 2 * min(mean(D_b-d <= -abs(d)), mean(D_b-d >= abs(d)))).
Each metric has B_f=1,000 finite replicates. Thus the smallest positive raw
empirical value is 2/B_f=0.002. A stored zero means no exceedances in at least
one of these centered tails; it is not evidence of literally zero probability.
We display such values as <0.002* (below the empirical reporting resolution).
The conservative five-test Holm reporting bound is <0.010*, applying the
maximum multiplier 5 to that resolution. These are finite-grid reporting
bounds, not confidence bounds on a true p-value or newly estimated p-values.
No plus-one estimator, new bootstrap samples or statistical method was introduced.
The preferred generic p<0.001 notation is NOT justified by this implementation.
The numeric CSV source columns retain the frozen empirical zeros for audit;
only the reported-p columns are intended for manuscript use.
Holm was recalculated from source p-values for consistency checking only.
Primary intervals are unadjusted percentile 95% intervals; the primary p-value
family covers exactly five metrics. Gemini has no Holm correction and all its
inferences remain supplementary/post-hoc, not a new confirmatory family.

Sources and unrounded values are retained in the companion CSV.
