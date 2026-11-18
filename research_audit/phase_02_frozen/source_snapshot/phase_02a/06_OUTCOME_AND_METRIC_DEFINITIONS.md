# Outcomes and scales

Status: `DESIGN_ONLY / NOT_EXECUTED`. All values below are definitions, not results.

Threshold `theta=.50` is fixed before drawing learners. For learner `i`, define baseline true-weak set `T_i={c:z_ic,0<theta}`. **Primary outcome** for policy `p` after its equal-cap intervention is `Y_ip = |T_i|^-1 * sum_(c in T_i) (z_ic,post,p - z_ic,0)` when `|T_i|>0`. It lies in `[-1,1]`; higher is favorable. This outcome deliberately uses hidden latent truth only for evaluation, not selection. `T_i` is never redefined after treatment. With zero estimated weak concepts but nonempty `T_i`, all methods have zero actions and primary outcome zero. With empty `T_i`, primary is undefined for all policies and the learner is excluded *only* from the primary/paired-primary calculation; retain the case and missing reason in the archive.

| Secondary measure | Definition and interpretation |
|---|---|
| Final true-weak mastery | Mean `z_post` on baseline `T_i`; `[0,1]`. |
| Threshold crossings | Count of `c in T_i` with `z_post>=.50`; count `0..28`, plus proportion when `T_i` nonempty. |
| All-concept gain | Mean `z_post-z_pre` over all 28 nodes; `[-1,1]`, includes C transfer. |
| Gain per executed action | Sum of mastery changes over all 28 nodes divided by action count; undefined and flagged when action count zero. |
| Negative/harm frequency | Indicator `Y_ip<0` and paired difference `<0`, reported by condition. |
| Full/prefix path alignment | Direct and transitive hard violations, evaluable-pair denominator, and missing-prerequisite coverage under `G_D` and `G_E` separately; undefined for empty denominator where appropriate. |

Pairwise effect is `Delta_(p,q)=Y_p-Y_q` on the *same* learner; positive favors `p`, zero no difference, negative favors `q`. Report absolute latent-mastery points on `[0,1]` scale, not percentages unless multiplied by 100 and labeled percentage points. Also report empirical condition-wise distribution and 10th/50th/90th percentiles of paired differences, action counts, and fractions with positive/zero/negative effects.

No externally validated minimum important difference exists for this artificial latent scale. Therefore **no practical-significance threshold is asserted**. A positive mean, including a small one, is not evidence of meaningful educational gain. If a future human study supplies an anchored threshold, it would require a separate protocol and cannot be applied retroactively to V2. Do not infer real-student mastery from `z`. `NOT_EXECUTED`.
