# Learning-action budget interaction

**Status: post-hoc exploratory, not a new confirmatory test.** The outcome unit is average hidden latent mastery gain on the baseline true-weak set. A positive interaction means the named policy contrast becomes more positive at ten rather than five available actions. Values below use full-precision paired outcomes and equal weighting of the frozen upper units; the table rounds for display. All intervals are unadjusted descriptive 95% hierarchical bootstrap intervals from the retained 4,000-draw E80 or G20 plans. Exact values, 1,501-pair denominators and upper-unit counts are in `BUDGET_INTERACTIONS.csv`.

| Environment | Contrast | Effect at 5 | Effect at 10 | Ten minus five | Descriptive 95% CI |
| --- | --- | ---: | ---: | ---: | --- |
| A0, no prerequisites | B3-B1 | -0.002679 | -0.001586 | +0.001093 | [0.000715, 0.001479] |
| A0, no prerequisites | P-B3 | +0.001425 | +0.000693 | -0.000732 | [-0.001065, -0.000403] |
| B-weak, exact Graph | B3-B1 | -0.002210 | -0.001027 | +0.001183 | [0.000845, 0.001520] |
| B-weak, exact Graph | P-B3 | +0.001402 | +0.000632 | -0.000770 | [-0.001074, -0.000467] |
| B-strong, exact Graph | B3-B1 | -0.000768 | +0.000221 | +0.000989 | [0.000773, 0.001202] |
| B-strong, exact Graph | P-B3 | +0.001248 | +0.000470 | -0.000778 | [-0.001009, -0.000549] |
| B-strong, partial-high9 | B3-B1 | -0.000802 | -0.000012 | +0.000790 | [0.000413, 0.001161] |
| B-strong, partial-high9 | P-B3 | +0.001054 | +0.000471 | -0.000583 | [-0.000924, -0.000249] |

The statistic is calculated per matched learner as `(policy_A - policy_B at b10) - (policy_A - policy_B at b5)`, then aggregated through E80 replications or G20 Graph units. It is **not** a comparison of two p values. Cross-budget learner and Graph/replication identity were maintained, and the same stored resampling plan was applied jointly.

The four positive B3-B1 interactions show that B3's disadvantage versus B1 contracts as the budget grows; this does not imply B3 wins at b10. The four negative P-B3 interactions show that P's incremental advantage contracts; P-B3 remains positive in all four b10 point estimates but H16 does not meet the original Holm threshold. The mechanism trace summary finds every five-action executed path is a prefix of its ten-action counterpart for the same learner/policy; broader concept overlap between policies at ten actions is consistent with the shrinking contrasts. That is a trace-backed association, not proof that overlap alone caused the outcome change. Magnitudes are small relative to the primary outcome's theoretical [-1, 1] range, with no preregistered educational importance threshold.

No post-hoc p values were computed or assigned a multiplicity family. These CIs do not change the frozen H01-H16 decisions.
