# Statistical QA of the completed Simulation V2 run

**Disposition: `STATISTICAL_QA_PASS`.** This audit is read-only with respect to the frozen run `2834b46361280021aa9aaa9d9827c752367b3d60cf4111b00b5d67c08eb3737e` (seed 20261014). It does not refit models, regenerate learners, rerun conditions, or alter H01-H16. Exact input hashes and the independent reconstruction are in `INPUT_AND_QA_BINDING.json` and `H01_H16_REPRODUCTION.csv`. The study is a conditional synthetic simulation, not an observed educational intervention.

## Reconstruction

The audit checked the frozen evidence/summary/plan/source SHA256 values, the completed 7,840-checkpoint identity inventory, run ID, and all 800 SHA256-bound checkpoints for the ten focused core cells. Each focused cell has 80 graph-by-replication checkpoints, 1,600 learners, seven policies, and 1,501 eligible paired learners per H contrast. Missing primary values correspond to the 99 learners per cell with an empty baseline true-weak set; no missing value was imputed or independently dropped from one arm. H01-H16 effects, t statistics, degrees of freedom, raw p values, descriptive bootstrap intervals, individual Bonferroni t intervals, and Holm-adjusted p values reproduce the frozen machine-readable output within numerical tolerance. All hypotheses use the same 1,501 learner identities at the relevant budget/condition.

For A0/exact cells, the experimental upper unit is the replication: 80 equally weighted replication means, t degrees of freedom 79 (`E80`). For the mismatch cell, four replications are nested in each of 20 independently drawn Graph units; the 20 equally weighted Graph means give degrees of freedom 19 (`G20`). The 4,000 retained resampling draws per E80/G20 plan, child seeds, implementation version, upper-unit IDs and nested indices were checked against the frozen plan. The same corresponding plan is reused for derived paired interactions. This is not 1,501 independent t-test degrees of freedom.

## P-value provenance and multiplicity

The tiny raw p values are **not** empirical bootstrap tail frequencies. The frozen code computes the mean of the upper-unit contrast means, `t = mean / (sample SD / sqrt(n_upper))`, then `p_raw = 2 * StudentT.sf(abs(t), df=n_upper-1)`. An independent arithmetic check of this formula reproduced every raw p. A value near `1e-15` is therefore numerically attainable despite 4,000 bootstrap draws, conditional on the Student-t approximation and independence assumptions at the specified upper level. It is not evidence of 1e-15 empirical bootstrap resolution.

The 4,000-draw hierarchical percentile **95% CIs are descriptive and unadjusted**. The frozen confirmatory family is exactly H01-H16 under one Holm step-down procedure at 0.05. The separate Bonferroni t intervals use 0.05/16 per contrast, nominal 99.6875% marginal coverage; neither the 95% bootstrap CIs nor any post-hoc intervals should be read as familywise-significant tests. Holm gives 13/16 passes. H11, H15, H16 do not pass; H16's descriptive CI excludes zero but its Holm p is 0.0530.

## Integrity and assumptions

The archive's completed checks and the checkpoint SHA256 inventory supply byte integrity; reconstruction checked the paired denominator, upper-level grouping and missingness. This audit does not independently prove simulator construct validity, Graph pedagogical validity (D03 remains pending), real-world transfer or a practically meaningful effect threshold. The Student-t p values assume the frozen E80/G20 upper-unit interpretation is appropriate. The supplemental interactions and P-B1 contrasts below were computed after outcomes were known and are not added to the frozen Holm family.

**Files:** `audit_and_contrasts.py`, `H01_H16_REPRODUCTION.csv`, `INPUT_AND_QA_BINDING.json`, the original `../simulation_v2_final/FROZEN_ANALYSIS_EVIDENCE.json`, and `../phase_02_frozen/STATISTICAL_ANALYSIS_FROZEN.md`.
