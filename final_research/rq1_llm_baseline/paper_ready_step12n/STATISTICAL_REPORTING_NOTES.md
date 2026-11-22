# Statistical Reporting Notes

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
