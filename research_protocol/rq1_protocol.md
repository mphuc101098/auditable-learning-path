# RQ1 Protocol: Knowledge Tracing

Normative status: **NORMATIVE FOR RQ1 METHOD DEFINITION**  
Execution status: **FROZEN FOR ONE-SHOT HELD-OUT EXECUTION**  
Protocol version: `1.0.0`

This file is the normative source for the RQ1 dataset contract, methods,
configuration selection, metrics, statistics, and claim boundary. The older
`research_plan/assistments/RQ1_EXPERIMENT_PLAN.md` is superseded and must not be
used to alter the final baseline suite or metric family.

Normative does not mean execution-authorized. A real held-out test run requires
both `final_research/rq1/RQ1_PROTOCOL_FREEZE.md` and
`final_research/rq1/rq1_experiment_registry.json` to exist, agree, and pass the
independent RQ1 fail-closed gate.

## Question and scope

**RQ1:** BKT/PFA ước lượng trạng thái kiến thức và dự đoán tương tác tiếp theo
của người học chính xác đến mức nào trên dữ liệu tương tác tuần tự thực?

RQ1 evaluates a knowledge-tracing component on ASSISTments mathematics data. It
does not validate the Web Development graph or learning-path effectiveness.

## Data contract

Dataset: ASSISTments 2009-2010 Skill Builder.

| Field | Verified value |
| --- | ---: |
| Raw interactions | 525,534 |
| Usable normalized interactions | 338,001 |
| Raw learners | 4,217 |
| Normalized learners | 4,163 |
| Skills | 123 |
| Raw items | 26,688 |
| Normalized items | 17,751 |
| Train learners/interactions | 2,914 / 237,291 |
| Validation learners/interactions | 624 / 52,789 |
| Test learners/interactions | 625 / 47,921 |

Fingerprints are recorded in `PROTOCOL_FREEZE.md`. The normalized dataset has
12,364 missing human-readable `skill_name` values but no missing canonical
`skill_id`; the numeric ID remains authoritative.

## Preprocessing and order

1. Remove rows without learner ID, canonical skill ID, or binary correctness.
2. Remove exact duplicates and collapse repeated
   `(user_id, order_id, problem_id, skill_id)` evidence after consistency checks.
3. Stable-sort by `(user_id, order_id, sequence_id, position, source_row_id)`.
4. Assign `event_sequence_index` from dense learner-local `order_id` and
   `interaction_order` from the stable row order.
5. Compute `prior_successes`, `prior_failures`, and `prior_opportunities` using
   only rows strictly before the current learner-skill interaction.

`order_id` is the best available event-order proxy, not a verified timestamp.
Dataset `opportunity` and `position` are not used as global time. Co-tagged rows
sharing `(student_id, event_order_id)` are scored before any shared state update.

## Unit, split, and evaluation timing

The unit is one learner-skill interaction at time `t`. The model receives history
before `t`, emits `P(correct_t)`, then observes the label and updates state.

Learners are mutually exclusive across train/validation/test. The split is
70/15/15 using NumPy `default_rng(20260818)` after sorting unique learner IDs.
All population parameters and priors are fit on train only. Validation selects
configurations. Test is evaluated once after decisions are locked.

Skill coverage is reported by split. Undefined group AUC occurs when a learner
or skill contains one outcome class; those groups are excluded from macro AUC
only, their counts are reported, and they remain in other metrics.

## Methods

### B0: global prior

Constant training-set correctness rate, clipped to `[1e-6, 1-1e-6]`.

### B1: skill prior

Training correctness rate for the skill. An unseen skill falls back to B0.
Laplace smoothing `(correct + 1)/(n + 2)` is used for both skill and global
priors to make the cold-start rule deterministic.

### M1: regularized PFA

The primary logit model is

`logit P(correct_i,j,t) = beta_j + gamma*S_i,j,t-1 + rho*F_i,j,t-1`.

Skill intercepts are one-hot encoded with a global intercept fallback; success
and failure slopes are shared in the primary model to avoid unstable sparse
per-skill slopes. L2 regularization `C` is selected on validation log loss from
`{0.01, 0.1, 1, 10}`. A tie within `1e-6` selects the smaller `C` (stronger
regularization). No learner fixed effect is used. Counts are pre-response.

### M2: fitted BKT

Standard parameters are `L0=P(L_0)`, `T=P(learn)`, `G=P(correct|not learned)`,
and `S=P(incorrect|learned)`.

Use bounded maximum-likelihood estimation on training learner-skill sequences.
First fit pooled global parameters, then per-skill parameters with L2 shrinkage
toward the pooled logits. Use SLSQP with `maxiter=2000`, `ftol=1e-9`, and these
five `(L0,T,G,S)` starts for pooled and per-skill fits:
`(0.20,0.05,0.20,0.10)`, `(0.50,0.10,0.20,0.10)`,
`(0.80,0.05,0.10,0.20)`, `(0.30,0.20,0.30,0.05)`, and
`(0.70,0.15,0.05,0.30)`. The declared seed `20260818` controls any library-level
randomness, but start values themselves are fixed. Bounds are:

| Parameter | Bound | Rationale |
| --- | --- | --- |
| L0 | `[0.01, 0.99]` | Avoid absorbing states while permitting broad priors |
| T | `[0.001, 0.30]` | Positive, bounded within-interaction learning |
| G | `[0.01, 0.40]` | Limit implausible guessing |
| S | `[0.01, 0.40]` | Limit implausible slipping |

Additionally require `G + S <= 0.95`. Validation log loss selects shrinkage
`lambda` from `{0, 0.1, 1, 10}` and minimum per-skill training interactions from
`{20, 50, 100}`. A tie within `1e-6` selects larger `lambda`, then the larger
minimum count (the more conservative pooled configuration). A skill uses pooled parameters when below the selected minimum,
optimization fails, the Hessian/solution is non-finite, a bound is hit within
`1e-6`, or the constraint fails. Convergence and fallback counts are reported.
The old `bkt_fixed` exploratory model is not an eligible final model.

## Metrics and decision rule

Primary: AUC, log loss, Brier score. Secondary: RMSE and accuracy at threshold
0.5. Report global interaction metrics, unweighted macro learner metrics, and
unweighted macro skill metrics. Log loss is the primary configuration-selection
metric; no model is declared superior from accuracy alone.

## Statistics

Use 1,000 learner-level bootstrap replicates, seed `20260818`, and percentile
95% confidence intervals. Resample held-out learner IDs with replacement and
retain all interactions for each sampled learner. Pairwise comparisons are:

- fitted BKT versus skill prior;
- fitted BKT versus PFA;
- PFA versus skill prior.

For each primary metric, report paired raw mean difference and its CI. Bootstrap
two-sided p-values use the centered paired distribution; Holm adjustment applies
across the three pairs separately within each metric family. Report standardized
paired mean difference (`mean(delta)/sd(delta)`) as an effect size when defined.

## Claim boundary and gate

Allowed claims concern predictive performance on held-out ASSISTments learners
and supported paired differences. Predictive performance is not causal evidence,
PFA probability is not automatically latent mastery, and RQ1 cannot establish
WebDev learning-path effectiveness. The protocol is frozen, but its final run
remains authorized only through the independent RQ1 freeze gate. RQ2 expert-review status neither
authorizes nor blocks RQ1.
