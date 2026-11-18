# Split-stability analysis of the RQ1 benchmark - registered 2026-11-16T12:56+07:00, before any new-split run
Owner approval: "Vay lam A di" (2026-11-16), given after the single-split and five-seed results were reported.

## Status and what this analysis is not
The frozen learner split (split seed 20260818) has been scored for all six arms and those scores are known and reported. This analysis is therefore a post hoc stability check of the learner split. It is not a confirmatory test, not a cross-validation estimate, and it does not replace the frozen-split results, which stay as reported. The five new splits are drawn from the same 4,163 learners, so their training and test sets overlap with each other and with the frozen split; they are not independent replications and do not address a second dataset.

## Question
Does the ordering on pooled test AUC and log loss observed on the frozen split (fitted BKT ahead of the global prior, the skill prior and regularized PFA; DKT and AKT ahead of fitted BKT; AKT ahead of DKT) persist when only the assignment of learners to train, validation and test changes?

## Design (fixed now)
- Split procedure: that of the frozen split (sort unique learner IDs, shuffle with numpy default_rng(seed), cut 70/15/15), with split seeds 20260819, 20260820, 20260821, 20260822, 20260823, in this order. No split is added, dropped or replaced after any result is seen. The learner lists are stored in split_assignments.json (sha256 prefix 1d6c985b41c5c0af); make_splits.py asserts that seed 20260818 reproduces the frozen split exactly. Test-learner overlap with the frozen test set is 98, 85, 94, 85 and 90 of 625.
- Classical arms: global prior, skill prior, regularized PFA and fitted BKT are refitted on each split's training learners with the frozen RQ1 code and configuration imported unchanged (PFA C=1.0; BKT lambda=10, minimum 20 interactions, five fixed starts, SLSQP).
- Deep arms: DKT and AKT are retrained on each split with the seed-check runners (run_dkt_gpu_seed.py, run_akt_gpu_seed.py); run_deep_split.py replaces only the lines binding them to the frozen split, output folder and budget file. Training seed 20260818 for every split, GPU (GTX 1060, venv_cuda), validation log loss alone selects the checkpoint. Split and GPU run-to-run variation are not separated by this design.
- Each arm's test learners are scored exactly once per split, after fitting or training has ended. No tuning. A run that fails for a technical reason before its test evaluation starts is rerun with the same split and seed after the cause is recorded; a run whose test evaluation has started is never rerun.

## Pipeline check done before registration (known numbers only)
run_classical_split.py was run on the frozen split and compared with the archived pooled test metrics. Global prior, skill prior and fitted BKT match on all five metrics (difference 0.0 at printed precision). PFA differs by at most 6.3e-5 (AUC 0.684675 against 0.684664; log loss 0.612351 against 0.612355), which is attributed to the SciPy version (1.18.1 here, 1.16.3 in the frozen run). The archived frozen-split numbers stay the reported ones. No deep model was rerun on the frozen split.

## Reporting (fixed now)
- Per split and arm: pooled test AUC, log loss, Brier score, RMSE, accuracy at 0.5; number of test interactions. All thirty results are reported, including any that reverse an ordering.
- Per arm over the five new splits: mean, sample standard deviation, minimum, maximum. Frozen-split results are shown next to these, not averaged in.
- Per split: unweighted mean learner AUC and macro skill RMSE for the six arms, because the frozen split showed two group-level reversals (skill prior above BKT on mean learner AUC; PFA below BKT on macro skill RMSE). These are reported descriptively with the count of splits in which each reversal recurs.
- No bootstrap interval and no significance test are computed for the new splits.

## Descriptive rules (fixed now), each on pooled AUC and log loss jointly
- "BKT leads the classical arms" is split-stable if BKT has higher AUC and lower log loss than each of the global prior, skill prior and PFA in all five splits.
- "DKT above BKT" and "AKT above BKT" are split-stable if the deep model has higher AUC and lower log loss than BKT in all five splits.
- "AKT above DKT" is split-stable if it holds in at least four of the five splits; otherwise the manuscript must say that this ordering is not stable across splits.
- The registered 0.01 "not dominated" rule is applied per split and reported.
- Any rule that fails is reported in the manuscript with the same prominence as one that holds.

## Budget and stopping
Four hours wall clock from the launch time in budget_splits.json. Order: split by split; within a split, classical arms, DKT, AKT. At the deadline, stop; unfinished runs get no test evaluation and are reported as unfinished. After this analysis no further experiment is added to the manuscript, whatever its outcome.

## Code fixed at registration (sha256 prefixes)
make_splits.py 89941ed1b9b0e231; run_classical_split.py 7489b2315cfe2629; run_deep_split.py 074dcd5732ac093f; orchestrate_splits.py 1d4b13addb86a151; run_dkt_gpu_seed.py b56b5b2130b659cb; run_akt_gpu_seed.py 779985ae052a4be7.
