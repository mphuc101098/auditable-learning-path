# Seed-robustness analysis for DKT and AKT - registered 2026-11-16T08:29:23+07:00, before any run
Owner approval: "Lam di dung tat" (2026-11-16), given after the single-seed results were reported.

## Status and what this analysis is not
The test split has already been scored once for BKT, DKT (CPU, seed 20260818) and AKT (GPU, seed 20260818); those scores are known (RESULTS.json, RESULTS_GPU_2.json). This analysis is therefore a post hoc robustness check of the training seed, not a confirmatory test and not a replacement for the single-seed results, which stay as reported. It does not address a second data split or a second dataset.

## Question
Does the ordering observed with seed 20260818 (AKT better than DKT, both better than fitted BKT, on pooled test AUC and log loss) persist when only the training seed changes?

## Design (fixed now)
- New seeds, in this order: 20260819, 20260820, 20260821, 20260822, 20260823. No seed is added, dropped or replaced after any result is seen. A seed whose run fails for a technical reason is rerun once with the same seed and the failure is recorded; a second failure is reported as missing.
- The seed sets Python, NumPy and PyTorch (CPU and CUDA) generators; it changes weight initialisation, batch order and dropout. Data, frozen learner split and its hashes, model architectures, batch sizes (DKT 32, AKT 16), Adam .001, gradient clipping 5, maximum 30 epochs, patience 5, minimum validation log-loss improvement 1e-5, float32, event timing, clipping and metric definitions are those of run_dkt.py and run_akt_gpu.py.
- Both models run on the same device (GTX 1060, venv_cuda, torch 2.5.1+cu118) so that the two models are compared under one compute route. The original CPU DKT result is not rerun and not replaced. GPU training is not claimed to reproduce CPU training numerically (PREREG.md amendment 2).
- Per seed and model: validation log loss alone selects the checkpoint; the test split is scored exactly once, after training has ended and the checkpoint hash is recorded. No tuning, no rerun after a test score is seen.
- BKT is fixed (frozen fitted parameters, stored predictions); it has no training seed.

## Reporting (fixed now)
- Per seed and model: epochs, selected epoch, validation log loss, pooled test AUC, log loss, Brier, RMSE, accuracy at 0.5. All ten runs are reported, including any that are worse than BKT.
- Per model over the five new seeds: mean, sample standard deviation, minimum, maximum of each pooled metric. The seed-20260818 results are shown next to these, not averaged in.
- Per seed: AKT minus DKT and each model minus BKT, for AUC and log loss.
- No ensemble of seeds is used for any headline number.

## Descriptive rule (fixed now)
- "DKT above BKT is seed-stable" if DKT has higher AUC and lower log loss than BKT in all five seeds. Same rule for AKT against BKT.
- "AKT above DKT is seed-stable" if AKT has higher AUC and lower log loss than DKT in at least four of the five seeds (same seed index); otherwise the manuscript must say that the AKT-DKT ordering is not stable across seeds.
- Five seeds do not support a significance test of the seed effect; none is made. The registered BKT "not dominated" rule of PREREG.md (AUC gain < .01 and absolute log-loss gain < .01) is applied per seed and reported.

## Budget
Two hours wall clock from the launch time recorded in gpu_budget_seeds.json. Order: all five DKT seeds, then all five AKT seeds. At the deadline, stop; unfinished runs get no test evaluation and are reported as unfinished.
