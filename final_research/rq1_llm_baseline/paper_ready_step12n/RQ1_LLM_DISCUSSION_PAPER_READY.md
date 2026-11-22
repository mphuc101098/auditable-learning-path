# Discussion: Scope of the RQ1 Direct-LLM Evidence

## Discrimination and Probability Loss Measure Different Properties

AUC evaluates ranking of positive versus negative responses, whereas LogLoss
and Brier score evaluate the numerical probabilities assigned to observed
outcomes. Similar rankings can coexist with different probability losses.
LogLoss penalizes confident errors strongly. Accuracy additionally depends
on a fixed decision threshold. The primary finding of no detected AUC or
Accuracy difference alongside lower BKT probability losses is therefore not
contradictory. It does not establish the cause of each loss difference or
prove calibration superiority across all learners. RMSE is the square root
of Brier on these binary targets; those two results are mathematically related,
not independent replications of the finding.

## Avoiding a Winner-Take-All Interpretation

The primary Claude comparison supports BKT's task-specific predictive value:
no difference in AUC or classification Accuracy was detected, while the
probability-loss metrics favored BKT. Non-significant differences are not
equivalence evidence. The supplementary recovered Gemini analysis showed
higher AUC but no detected differences in the other four metrics. Together,
these observations do not support a simple universal winner narrative.
The panels use different complete-case samples and different operational
histories, so their marginal metrics cannot identify a Claude-versus-Gemini
winner. No model was selected by cross-model test performance.

## Specialized Learner State Remains a Defensible Component

Under this task, a fitted, explicit probabilistic learner model retained
competitive discrimination and favorable primary probability losses relative
to a modern direct general-purpose LLM. This supports retaining specialized
learner modeling as a reproducible system component, subject to task-specific
validation. It does not demonstrate true latent mastery, better learning paths,
or learning gains. Whether BKT state can reduce LLM context while preserving
path fidelity is OPEN / NOT YET TESTED by this experiment.

Both methods operate on the same observable pre-target interaction stream, but use it according to their model semantics. Frozen BKT updates its target-skill state according to the existing RQ1 protocol, whereas Direct LLM receives the allowed prior multi-skill interaction sequence.

The evidence compares specialized fitted BKT with zero-shot direct LLMs under
the allowed history representation. It does not cover every LLM adaptation,
training or knowledge-tracing strategy, nor does it establish a full cost-benefit
advantage from the partial token metadata.

## Why Recovery Remains Supplementary

Gemini's eventual coverage increased from 51.28% to 92.60% under a separately
documented post-hoc transport procedure. It retained original valid predictions,
allowed at most one recovery dispatch per eligible original failure, and held
300 uncertain HTTP403 cases outside recovery. The resulting 4,630 valid rows
are not a randomized missing-data sample. Execution-segment concentration and
transport-related selection can affect complete-case estimates. No missing-at-
random assumption, imputation, or unobserved-target predictive claim is made.

The observed AUC advantage has a percentile interval above zero and raw empirical
p=0.020 on these rows. It remains supplementary, with unadjusted multiplicity
across five metrics and no primary Claude Holm family attached. A complete-case
finding is not a confirmatory replication or evidence about the 370 missing
targets. The original first-shot arm is preserved, not retroactively corrected.

## Operational Reliability and Predictive Capability

First-shot reliability counts valid responses on the first frozen dispatch;
eventual coverage includes separately documented recovery. Neither quantity
is predictive accuracy. Gateway HTTP errors or rate-limit-check failures are
not automatically upstream reasoning failures. Conversely, predictive quality
on valid outputs does not establish end-to-end service availability. Latency
summaries include failed requests and must not be treated as successful-response
speed comparisons. Partial token metadata does not justify fabricated total cost.
Provider-reported model metadata is not independent upstream identity proof.

## Limitations and Untested Claims

- One public dataset family: results on this ASSISTments task do not establish
  cross-domain generalization to WebDev or other learning settings.
- Direct zero-shot/general-purpose LLM baselines only: no claim covers
  fine-tuned, adapted or optimized knowledge-tracing LLMs.
- No question text or answer choices: the restricted pre-target interaction
  task differs from content-rich tutoring or semantic question understanding.
- No deep-KT benchmark in the WebDev setting is established by these results.
- No pedagogical intervention or causal learning-gain measurement was conducted.
- Provider/gateway metadata cannot independently authenticate upstream identity;
  rate, transport and incomplete-billing conditions limit operational inference.
- The finite bootstrap resolution and the inherited centered-tail calculation
  constrain statistical precision. Reported zeros are finite-grid statements,
  not literal probabilities. No bootstrap or statistical method was retuned here.
- The 604-learner eligibility estimand and valid-row filtering limit population
  coverage. Similarity in non-significant metrics is not a proof of equivalence.

The direct-LLM held-out analysis applies to the 604 held-out learners with at least one target satisfying the frozen Direct-LLM eligibility rule. Twenty-one held-out learners had no eligible target because their available TEST targets had no prior interaction history. Not all 625 held-out learners received LLM inference.

## Integrated Conclusion

The frozen comparison supports specialized fitted learner modeling as an
explicit, reproducible probabilistic component rather than presuming it is
automatically replaced by direct LLM inference. It also shows that predictive
behavior varies with the model, metric, available rows and operational execution.
This conclusion is limited to the observed protocol and does not establish
universal BKT superiority, LLM obsolescence, latent mastery validity or improved
pedagogical outcomes. A context-compression experiment requires a new approved
protocol; no such experiment is initiated by this closure.
