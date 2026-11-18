# Frozen sensitivity-grid synthesis

**Scope and estimand.** The frozen manifest contains 98 cells: 38 core and 60 prespecified sensitivity cells (two values each for learning-rate `eta`, response discrimination, and learner-rate width, across ten base condition/budget combinations per value). `FROZEN_GRID_DESCRIPTIVE_CONTRASTS.csv` preserves all 294 B3-B1, P-B3 and P-B1 cell-level differences from the verified 686-row summary. These differences subtract **learner-weighted available-outcome means** within each cell; they are descriptive, not the equal-E80/G20 estimand used for H01-H16. They are neither independent replications nor a new confirmatory multiplicity family. All missing, negative and zero outcomes remain in the source summary.

| Frozen subset | Cells | P-B3 positive | B3-B1 positive | P-B1 positive | P-B3 range (primary units) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Core | 38 | 38 | 3 | 12 | +0.000450 to +0.001443 |
| `eta=0.04` | 10 | 10 | 0 | 4 | +0.000318 to +0.000720 |
| `eta=0.16` | 10 | 10 | 2 | 5 | +0.000667 to +0.002450 |
| Learner-rate width `0.05` | 10 | 10 | 1 | 4 | +0.000479 to +0.001458 |
| Learner-rate width `0.40` | 10 | 10 | 1 | 4 | +0.000485 to +0.001418 |
| Response discrimination `0.7` | 10 | 10 | 2 | 6 | +0.000373 to +0.001369 |
| Response discrimination `1.8` | 10 | 10 | 1 | 4 | +0.000525 to +0.001171 |

These signs are consistent for P-B3 throughout the *specified* simulator grid, but the effect is small and does not establish P-B1 superiority: P-B1 is positive in only 39 of 98 cells by this descriptive calculation. Increasing `eta` is associated with larger absolute P-B3 differences and more variable B3-B1 differences in the designated cells. Changing learner-rate width produces little change in those ranges. The response-discrimination settings alter magnitudes and some B3-B1 signs, without changing the descriptive P-B3 sign. These are finite-grid observations, not invariance to arbitrary learning rates or observation noise.

The full core grid includes A0, B-weak, B-strong and transfer environments, plus exact, missing, extra, reverse and partial mismatch modes. Every core cell is reported in the derivative table rather than selecting favorable Graph variants. In the B-strong core cells at budget ten, B3-B1 is positive in exact, extra6 and partial-low3 but negative in missing6, reverse6 and partial-high9; this is a descriptive sign reversal under the specified Graph perturbations. Do not generalize this to all incorrect knowledge graphs. The Graph was computationally frozen, but its pedagogical content validity remains pending expert review (D03).

No educationally justified minimum important difference was frozen. A sign-consistent difference below 0.0025 in these conditions should not be described as pedagogically meaningful merely because some confirmatory p values are small. The original H01-H16 and prespecified exploratory ledger retain priority for inferential wording.
