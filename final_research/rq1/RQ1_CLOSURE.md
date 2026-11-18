# RQ1 Closure Record

Lane: `RQ1`
Protocol version: `1.0.0`
Status: **CLOSED**
Closed date: `2026-08-27`
Final attempt status: **COMPLETE; ONE-SHOT AUTHORIZATION CONSUMED**

## Execution evidence

- Freeze SHA: `cb40b63afff75080a8ed0a1edc49ff246e19cf5306383dc94558c7e1d21eeb25`.
- Final run manifest SHA: `1f6d98f81965bd03fb6d3fecf13f6d5953f370429e25ca4167241c7d65ae85e0`.
- Train/validation/test interactions: `237291 / 52789 / 47921`.
- Held-out learners: `625`.
- Selection data: train and validation only.
- `final_test_used_for_tuning`: `false`.
- Artifact fingerprint mismatches after execution: `0`.
- Bootstrap: `1000` joint learner-level replicates, seed `20260818`.

## Overall held-out metrics

| Model | AUC | Log loss | Brier | RMSE | Accuracy |
| --- | ---: | ---: | ---: | ---: | ---: |
| Global prior | 0.500000 | 0.654983 | 0.231151 | 0.480782 | 0.637862 |
| Skill prior | 0.621357 | 0.632534 | 0.220814 | 0.469908 | 0.650487 |
| Regularized PFA | 0.684664 | 0.612355 | 0.210390 | 0.458683 | 0.673191 |
| Fitted BKT | 0.700343 | 0.592108 | 0.202578 | 0.450087 | 0.693203 |

## Frozen paired comparisons

Positive differences favor the first model. All listed intervals are percentile
95% intervals from the same learner-resample stream.

| Comparison | Metric | Difference | 95% CI | Holm p |
| --- | --- | ---: | --- | ---: |
| BKT vs skill prior | AUC | 0.078986 | [0.064264, 0.095585] | 0.005994 |
| BKT vs skill prior | Log loss | 0.040426 | [0.030934, 0.053344] | 0.005994 |
| BKT vs skill prior | Brier | 0.018235 | [0.013958, 0.024046] | 0.005994 |
| BKT vs PFA | AUC | 0.015678 | [0.008998, 0.022601] | 0.005994 |
| BKT vs PFA | Log loss | 0.020247 | [0.013828, 0.028851] | 0.005994 |
| BKT vs PFA | Brier | 0.007811 | [0.005531, 0.010560] | 0.005994 |
| PFA vs skill prior | AUC | 0.063307 | [0.052226, 0.075819] | 0.005994 |
| PFA vs skill prior | Log loss | 0.020179 | [0.009179, 0.031854] | 0.005994 |
| PFA vs skill prior | Brier | 0.010424 | [0.006748, 0.015099] | 0.005994 |

## Interpretation boundary

At the interaction level, fitted BKT has the strongest discrimination and the
lowest prediction loss among the four frozen methods. Regularized PFA also
improves on the skill prior for all three primary interaction-level metrics.

This ordering is not uniform under every aggregation. Macro learner AUC is
`0.583071` for skill prior, `0.563927` for BKT, and `0.533326` for PFA; macro
skill log loss and Brier are slightly lower for PFA than BKT. Therefore the
supported claim is interaction-level predictive improvement under learner-level
resampling, with learner/skill heterogeneity reported explicitly. It is not a
claim of causal learning improvement, latent-mastery truth, WebDev transfer, or
learning-path effectiveness.

RQ2 remains independently blocked and is not affected by this closure.
