# RQ1 Experimental Plan — ASSISTments Skill Builder

> **SUPERSEDED / NON-NORMATIVE**
>
> This early planning document is retained for provenance only. The normative
> RQ1 method is `research_protocol/rq1_protocol.md` (protocol
> `1.0.0-candidate.2`). Where this file differs in baselines, primary metrics,
> fitting details, thresholds, or statistics, the normative protocol wins.
> This file must not authorize or configure a final experiment.

## Objective

Compare simple priors, PFA and BKT on probabilistic next-response prediction
using real sequential learner interaction data. This experiment validates the
knowledge-tracing component only; it does not validate the Web Development
prerequisite graph or learning-path effectiveness.

## Frozen Data Contract

- Source rows: 525,534; normalized rows: 338,001.
- Learners: 4,163; skills:
  123.
- Ordering: `(student_id, order_id, sequence_id, position, source_row_id)` in
  preprocessing. Normalized output preserves `event_order_id`, assigns tied
  rows the same `event_sequence_index`, and provides `interaction_order` as a
  stable row index.
- Canonical skill key: integer `skill_id`; `skill_name` is descriptive only.
- Outcome: binary `correct`.
- History features: `prior_successes`, `prior_failures`, and
  `prior_opportunities`, all measured before the current response.

## Primary Split

Use seed 20260818 and learner-disjoint 70/15/15 partitions:

- train: 2,914 learners;
- validation: 624 learners;
- test: 625 learners.

Fit model parameters on training learners only. For validation/test learners,
score each interaction before using its label to update online state. Report a
cold-start result and, if sample size permits, a secondary warm-up-prefix result.

## Compared Methods

1. B0 global training correctness prior.
2. B1 skill-specific training prior with global fallback.
3. B2 online learner historical accuracy with smoothed training prior.
4. M1 regularized PFA with skill intercepts plus prior successes/failures.
5. M2 constrained BKT with per-skill fits for supported skills and pooled
   parameters/fallbacks for sparse skills.

## Skill Inclusion Rule

The current declared primary rule marks 93
skills usable when they have at least 100 interactions, 50 learners, 10 correct,
10 incorrect and 20 learners with at least two opportunities. Keep all rows in
the normalized archive; apply this rule only to independent per-skill fitting.
Pre-register a sensitivity analysis around the threshold.

## Metrics

- Primary: log loss and AUC.
- Secondary: Brier score/RMSE and threshold accuracy.
- Aggregation: global micro, macro by skill and macro by learner.
- Do not emphasize F1 because the target is calibrated probability prediction.

## Statistical Reporting

Use learner-level bootstrap confidence intervals so repeated interactions from
the same learner are not treated as independent. Compare models on the same
held-out responses and report effect sizes/differences with intervals, not only
rank order.

## Leakage Gate

The experiment cannot proceed unless all checks pass:

1. learner partitions are disjoint;
2. prior counts exclude the current response;
3. co-tagged rows sharing an event are scored before learner-global updates;
4. preprocessing/model statistics are trained on train only;
5. held-out BKT state updates happen after prediction;
6. hyperparameters use validation only;
7. the final test set is evaluated once after decisions are frozen.

## BKT Estimation Decision

Evaluate constrained EM or constrained maximum likelihood with multiple starts.
Inspect convergence, boundary estimates and identifiability. Do not claim a
per-skill model for sparse skills; pool/share parameters or use a declared
fallback.

## PFA Estimation Decision

Use regularized logistic regression with skill intercepts and prior success and
failure counts. Omit learner fixed effects in the primary unseen-learner test.
Choose regularization on validation learners.

## Deliverables for the Experiment Stage

1. frozen split manifest and data checksum;
2. baseline/PFA/BKT implementation tests;
3. prediction file with learner, skill, order, label and probability;
4. global and macro metric tables with learner-bootstrap intervals;
5. convergence and calibration diagnostics;
6. concise RQ1 result section with appropriately limited claims.
