# Direct P versus B1 comparison

**Status: post-hoc exploratory.** The frozen confirmatory family compares B3-B1 and P-B3; it does not directly test P-B1. This derivative uses the same paired learner outcomes, 1,501 eligible pairs per cell, equal E80 or G20 upper-unit weighting, and the stored 4,000-draw hierarchical bootstrap plans. The intervals are unadjusted descriptive 95% intervals. No p values were computed, so no new multiple-testing claim is made. Full precision is in `P_VS_B1_EXPLORATORY.csv`.

| Environment | Budget | P-B1 | Descriptive 95% CI |
| --- | ---: | ---: | --- |
| A0 | 5 | -0.001254 | [-0.001594, -0.000921] |
| A0 | 10 | -0.000893 | [-0.001122, -0.000662] |
| B-weak exact | 5 | -0.000809 | [-0.001113, -0.000511] |
| B-weak exact | 10 | -0.000396 | [-0.000607, -0.000180] |
| B-strong exact | 5 | +0.000480 | [0.000255, 0.000693] |
| B-strong exact | 10 | +0.000691 | [0.000481, 0.000903] |
| B-strong partial-high9 | 5 | +0.000252 | [-0.000031, 0.000545] |
| B-strong partial-high9 | 10 | +0.000459 | [0.000178, 0.000724] |

P's positive incremental contrast versus B3 cannot establish P's advantage over B1. Here P-B1 reverses direction across simulator assumptions: negative under A0 and B-weak, positive under B-strong exact, with the partial-high9 b5 descriptive interval spanning zero. These results are conditional on the frozen synthetic transition mechanism and are not a universal P superiority claim. The intervals were selected for description after observing the H family and should not be described as confirmatory evidence.
