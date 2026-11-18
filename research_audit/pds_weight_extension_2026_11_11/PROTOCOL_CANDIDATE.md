# PDS weight validation and independent held-out confirmation — candidate

Recorded 2026-11-11 (Asia/Bangkok). Owner selected option 2 and the criterion "mean simulated gain with an adverse-outcome constraint" in chat. This candidate is **not** an amendment to Gate F, the completed 98-condition study, H01–H16, or its immutable archive. No extension learner or outcome has been generated.

## Question and claim boundary

Within a separately versioned synthetic simulator, which of the five fixed PDS weights `0, 0.175, 0.35, 0.525, 0.70` has the best validation performance under the safety rule below, and does the selected weight retain its result on an independent held-out synthetic cohort? A selected value is only best **among this grid, these ten scenario cells, these transition assumptions, and this selection rule**. It is not a universally optimal weight or an observed educational effect.

## Fixed scenario set

Use the ten pre-existing focused core factor configurations `V2-001`, `V2-002`, `V2-003`, `V2-004`, `V2-013`, `V2-014`, `V2-015`, `V2-016`, `V2-025`, and `V2-026` as a *factor template only*. New extension cell IDs and archives must not reuse those original research identities. This covers A0, B-weak and B-strong; budgets 5 and 10; exact/no-effect and partial-high9 graph modes. It does not cover C-transfer or every mismatch treatment.

Validation uses master seed `20261111`; held-out uses `20261112`. Both use the frozen domain-separated SHA256/PCG64 implementation. A separate descriptive bootstrap uses seed `20261113` and 4,000 draws. Each split has 800 checkpoint identities (10 cells x 20 graph-coordinate indices x 4 replications) with 20 learners per checkpoint. The 0.35 and G-M policies share the same baseline, six responses per concept, graph draw, fixed BKT estimate, transition assumptions and action budget as every other weight within a split. Budget 5/10 pairs use the same learner and stream coordinates. The held-out split must not be inspected for outcome-based choice, prompt/code tuning, or graph selection before the weight is frozen. No RQ1 fitted BKT transfer is asserted.

## Selection rule fixed before sampling

For each weight and cell, compute the paired learner-level simulated-primary difference against G-M, then the equal-upper-unit cell mean: E80 gives each of 80 replications equal weight; G20 gives each of 20 independent graph draws equal weight after four nested replications. Give each of the ten cells equal weight in the cross-cell validation mean. This is an explicit scenario-weighted objective, not a population-prevalence estimate.

Safety constraint: calculate the equal-cell average P-minus-G-M separately for A0, B-weak and B-strong. A candidate is admissible only if **all three environment-family averages are nonnegative**. No unvalidated educational margin is invented. Select the admissible weight with the largest ten-cell average; if equal to machine precision at 12 decimal places, select the smaller weight. Weight zero is an always-available exact G-M control. Retain every weight's negative and positive validation result. Do not tune the grid, constraint or tie rule after viewing outcomes.

## One-shot held-out confirmation

After recording the selected weight and a hash of the complete validation report, run one independent held-out synthetic cohort under the same ten factor configurations. Evaluate the **selected weight, G-M and the pre-specified 0.35 reference**, not a fresh search over all five weights. Compute the same paired cell and environment means and unadjusted hierarchical bootstrap intervals. The bootstrap reuses the same resampling plan for both budgets and all weights; E80 resamples 80 replications and G20 resamples 20 Graph draws with four nested replications per selected occurrence. Save the full bootstrap index plan. Report whether the selected weight's ten-cell mean is above G-M and whether all three environment-family means remain nonnegative; failure is a retained result, not a reason to rerun or select another weight. No claim of superiority is based on an unadjusted interval from many cells. Any inferential family, adjustment and practical-effect margin require separate pre-execution specification and independent review.

## Integrity and execution boundary

The extension must have separate source hashes, RNG master seeds/domains, graph-generation records, cell IDs, write-once checkpoint/archive paths, two verified backup versions, complete input/output traces, failure ledger, restart rules and a finite monitored execution window. The archive is `artifacts/SimulationV2/pds-weight-extension/<binding-id>/<split>` and its off-volume backup is `artifacts/SimulationV2/pds-weight-extension-backups/<binding-id>/<split>/{v1,v2}`. New code may import frozen primitives but must not edit `simulation_v2/` or frozen records. Before launch, test: `alpha=0` path equals G-M, `alpha=0.35` path equals frozen P, no transitive graph violation, split seed nonoverlap, paired-input parity, missingness symmetry, selection-rule determinism, and held-out access prohibition. Resource preflight and owner review must bind exact executable source and destinations. The owner has separately authorized proceeding to a result in the 2026-11-11 Codex conversation; this candidate text alone is not an execution authorization.

## Open engineering and review questions

1. Freeze exact validation/test seed derivation and verify no overlap in graph, learner or transition streams.
2. Decide whether the ten-cell cross-cell objective needs an uncertainty-based eligibility rule; this candidate uses a deterministic zero-loss rule. A stronger statistical criterion would require a new frozen analysis plan.
3. Review whether the 10-cell scenario weighting and strict nonnegative environment constraint match the intended scientific claim. Broader robustness needs more cells and a separate run.
4. Approve live compute/storage budget, monitoring, preflight thresholds and separate run destinations after fixture benchmarks.

Status: `CANDIDATE / FIXTURE_ONLY / VALIDATION_NOT_STARTED / HELDOUT_UNSEEN`.
