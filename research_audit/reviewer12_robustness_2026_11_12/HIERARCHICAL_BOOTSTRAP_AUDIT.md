# Hierarchical bootstrap audit of the factorial extension

Completed locally on 2026-11-12. This analysis uses the already completed, separately archived 7,200-checkpoint synthetic factorial extension. It does not rerun or alter the frozen 98-cell study, H01-H16, the original Graph, or any real-learner data. Independent statistical review is pending.

## Analysis contract

- Input: the completed analysis JSON with 21,600 paired upper-unit contrasts (nine profiles x ten frozen focused templates x three policy contrasts x 20 Graph coordinates x four replications). The input and archive completion SHA256 values are bound in `results/BOOTSTRAP_PROVENANCE.json`.
- Seed 20261115; 4,000 draws using NumPy PCG64. Each draw stores all 80 E80 replication indices and all 20 G20 Graph plus 20 x four nested replication indices in `results/bootstrap_plan.npz`.
- Each sampled index plan is shared jointly across profiles, contrasts and budgets. This preserves the existing cross-profile/cross-budget pairing. The three contrasts are P-G-M, P-B3 and B3-B1.
- A cell estimate is an equal mean of 80 sampled upper units. A profile estimate equally averages the ten template cells. The four prespecified factorial interactions are computed across the eight corner profiles, excluding the center. All intervals are 2.5th/97.5th percentiles, descriptive and **unadjusted**.
- The procedure was allowed prospectively by `FACTORIAL_EXTENSION_PROTOCOL.md`, including its seed and joint-resampling rule. The bootstrap implementation was written after the factorial point estimates were observed. It therefore does not create a new confirmatory analysis or a basis for selective hypothesis claims.

## Results and limits

| Contrast | Profile intervals wholly negative | Cross zero | Wholly positive |
| --- | ---: | ---: | ---: |
| P-G-M | 8 | 1 | 0 |
| P-B3 | 0 | 1 | 8 |
| B3-B1 | 9 | 0 | 0 |

For P-G-M, the center point is -0.000467254 with descriptive 95% interval [-0.000585975, -0.000338699]. F04 is the exception to an all-negative interval statement: point -0.000131258, interval [-0.000267681, +0.000007403]. For P-B3, the center point is +0.000822946, interval [+0.000595518, +0.001066019]; F02 crosses zero. Cell-wise, 56/90 P-G-M intervals are wholly negative and 34 cross zero; 66/90 P-B3 intervals are wholly positive and 24 cross zero. The two positive P-G-M cell point estimates remain visible in the original result table.

The eta x discrimination contrast of contrasts is -0.000210136 for P-G-M, with interval [-0.000338392, -0.000079402]; P-B3 is +0.000307786, interval [+0.000075973, +0.000524719]. These finite-grid interactions are not effects measured in real classrooms. The other interaction rows, including near-zero and adverse patterns, are retained in `results/BOOTSTRAP_INTERACTION_CI.csv`. There are 27 profile rows, 270 cell rows, and 12 interaction rows. No p-values or multiplicity adjustment were added. Do not interpret interval exclusion of zero as confirmatory statistical significance across this many inspected contrasts.

## Replay and integrity

Five inert fixture tests cover deterministic resampling, constant outcomes, E80 versus nested G20 indexing, balanced interaction weights, and table completeness. `replay_bootstrap.py` independently reconstructs nine selected draw values from archived upper units and stored indices, then recomputes the F04 P-G-M profile percentile interval. All checks passed locally. The complete draw cube is preserved in `results/bootstrap_draws.npz`, and its hash is bound by the provenance JSON. This is arithmetic replay on the same machine, not independent cross-machine replication. It does not reverify all raw checkpoint bytes by itself; that upstream requirement is supplied by the completed archive analysis and two backup completion records.

The data are controlled synthetic outcomes. Learner-rate heterogeneity was fixed at width 0.20 in this joint-factorial extension; the original frozen one-factor study separately varied width. The extension cannot establish real-student learning effectiveness, a globally optimal PDS weight, real Graph-mismatch prevalence, or expert content validity (D03).

Disposition: `DESCRIPTIVE_BOOTSTRAP_REPLAYED / INDEPENDENT_STATISTICAL_REVIEW_PENDING`.
