# Results: Fitted BKT and Direct LLM Next-Response Prediction

## Methods Recap

The frozen ASSISTments evaluation selected 5,000 eligible held-out targets.
The direct-LLM held-out analysis applies to the 604 held-out learners with at least one target satisfying the frozen Direct-LLM eligibility rule. Twenty-one held-out learners had no eligible target because their available TEST targets had no prior interaction history. Not all 625 held-out learners received LLM inference.

Each direct LLM received only relative pre-target interaction order, opaque
skill identifiers, historical binary outcomes and the target skill identifier.
Inputs excluded learner identifiers, question content, answer choices/keys,
target/future outcomes, BKT/PFA predictions and graph data. The task returned
a probability of a correct next response. BKT was fitted without held-out
test fitting; the direct LLMs were general-purpose zero-shot baselines.
Both methods operate on the same observable pre-target interaction stream, but use it according to their model semantics. Frozen BKT updates its target-skill state according to the existing RQ1 protocol, whereas Direct LLM receives the allowed prior multi-skill interaction sequence.

Claude Sonnet 4.6 was the primary direct-LLM comparator. The recovered Gemini
3.7 Flash comparison was supplementary and post-hoc. Each comparison paired
BKT with the LLM on exactly the same valid rows. The frozen implementation
used 1,000 joint learner-level bootstrap replicates (seed 20260818), percentile
95% intervals and a five-metric Holm family for the primary comparison only.
All displayed differences are oriented so that positive values favor the LLM.
Probability losses use the frozen clipping and Accuracy uses its 0.5 threshold.

## Primary Claude Comparison

Claude returned valid probabilities for 4,990 targets across 604 learners.
BKT and Claude had AUCs of 0.718639 and 0.723667, respectively. The difference
was +0.005028 (95% CI [-0.005189, 0.016306]; Holm-adjusted p=0.540).
Accuracy was 0.702004 for BKT and 0.695591 for Claude, with a difference of
-0.006413 (95% CI [-0.017956, 0.004843]; Holm-adjusted p=0.540).
Neither metric showed a detectable difference under this protocol; this does
not establish equivalence or non-inferiority.

BKT had lower LogLoss (0.584758 versus 0.769601), Brier score (0.199484 versus
0.210723) and RMSE (0.446637 versus 0.459046). Oriented differences were
-0.184842 (95% CI [-0.230802, -0.140835]), -0.011239 ([-0.016652, -0.006156])
and -0.012410 ([-0.018351, -0.006815]), respectively. These results favor BKT
on probabilistic-loss metrics in the primary paired evaluation. The three
empirical p-values fall below the raw reporting resolution of 0.002; their
conservative Holm reporting bounds are below 0.010. Exact finite-grid
reporting semantics are specified in the statistical note below.

## Supplementary Recovered Gemini Comparison

Separately documented transport recovery produced an eventual-valid set of
4,630 targets across 604 learners. On these paired rows, Gemini AUC was
0.732692 versus BKT 0.718534 (difference +0.014158; 95% CI
[0.002454, 0.025819]; raw empirical p=0.020). This is supplementary support
for higher discrimination on the recovered complete-case sample, not a
confirmatory result or a cross-model ranking.

Gemini and BKT LogLoss were 0.594781 and 0.584296, Brier scores were 0.202312
and 0.199236, RMSE values were 0.449791 and 0.446359, and Accuracy values were
0.700864 and 0.703456. The oriented differences were -0.010486, -0.003076,
-0.003433 and -0.002592. Their 95% intervals all crossed zero; raw empirical
p-values were 0.092, 0.208, 0.208 and 0.632. These comparisons did not detect
differences under the frozen learner bootstrap and do not prove equivalence.
No primary Holm family was applied to this post-hoc analysis.

## Operational Results

Under the frozen gateway execution, Claude first-shot reliability was
4,990/5,000 (99.8%), whereas Gemini first-shot reliability was 2,564/5,000
(51.28%). The separate Gemini recovery phase dispatched 2,136 eligible cases
once, yielding 2,066 valid recoveries and 70 terminal failures. Eventual
coverage was 4,630/5,000 (92.60%), without replacing original valid predictions.
The 370 missing targets consist of 300 uncertain HTTP403 cases excluded from
recovery and 70 failed recoveries. No eligible case remains unopened.

Eventual coverage is not first-shot reliability. Recovery-related selection
limits complete-case interpretation, and missingness is not assumed random.
Gateway failures cannot all be attributed to upstream model capability.
Provider-reported model metadata is not independent upstream identity proof.
Latency and partial token metadata are reported separately by execution phase;
cost remains uncomputed because complete billing and verified tariff data are
not available.

## Statistical Note

The frozen empirical test uses twice the smaller centered-bootstrap tail
frequency. With 1,000 finite replicates, its smallest positive raw value is
0.002. Stored zeros are reported as below this empirical resolution, not as
zero probability. A conservative five-test Holm resolution bound is 0.010.
These display bounds are not confidence bounds on a true p-value. No new
bootstrap or estimator was introduced. See `STATISTICAL_REPORTING_NOTES.md`
and the two-panel table for exact formulas, unrounded source values and CI
orientation. The intervals are not multiplicity-adjusted.

The current results do not support either a universal 'BKT beats LLMs'
conclusion or automatic replacement of specialized KT by direct LLM inference.
They establish metric-dependent predictive behavior under this frozen task,
not latent mastery validity or pedagogical learning gains.
