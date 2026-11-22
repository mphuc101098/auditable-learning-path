# RQ1 Held-out Result Summary

The held-out learner test split was evaluated once under the frozen protocol.
Positive paired differences favor model A; no causal claim is implied.

## Overall interaction metrics

| Model | AUC | Log loss | Brier | RMSE | Accuracy |
| --- | ---: | ---: | ---: | ---: | ---: |
| global_prior | 0.500000 | 0.654983 | 0.231151 | 0.480782 | 0.637862 |
| skill_prior | 0.621357 | 0.632534 | 0.220814 | 0.469908 | 0.650487 |
| pfa_probability | 0.684664 | 0.612355 | 0.210390 | 0.458683 | 0.673191 |
| bkt_probability | 0.700343 | 0.592108 | 0.202578 | 0.450087 | 0.693203 |

## Frozen paired comparisons

| Comparison | Metric | Difference | 95% CI | Raw p | Holm p | Effect size |
| --- | --- | ---: | --- | ---: | ---: | ---: |
| bkt_fitted_vs_skill_prior | auc | 0.078986 | [0.064264, 0.095585] | 0.001998 | 0.005994 | -0.107823 |
| bkt_fitted_vs_skill_prior | log_loss | 0.040426 | [0.030934, 0.053344] | 0.001998 | 0.005994 | 0.351746 |
| bkt_fitted_vs_skill_prior | brier | 0.018235 | [0.013958, 0.024046] | 0.001998 | 0.005994 | 0.351823 |
| bkt_fitted_vs_pfa | auc | 0.015678 | [0.008998, 0.022601] | 0.001998 | 0.005994 | 0.252889 |
| bkt_fitted_vs_pfa | log_loss | 0.020247 | [0.013828, 0.028851] | 0.001998 | 0.005994 | 0.247252 |
| bkt_fitted_vs_pfa | brier | 0.007811 | [0.005531, 0.010560] | 0.001998 | 0.005994 | 0.246671 |
| pfa_vs_skill_prior | auc | 0.063307 | [0.052226, 0.075819] | 0.001998 | 0.005994 | -0.352201 |
| pfa_vs_skill_prior | log_loss | 0.020179 | [0.009179, 0.031854] | 0.001998 | 0.005994 | 0.384230 |
| pfa_vs_skill_prior | brier | 0.010424 | [0.006748, 0.015099] | 0.001998 | 0.005994 | 0.385493 |

Inference is limited to predictive performance on held-out ASSISTments learners.
