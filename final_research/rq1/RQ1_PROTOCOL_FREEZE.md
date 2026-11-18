# RQ1 Protocol Freeze

Lane: `RQ1`
Protocol version: `1.0.0`
Status: **FROZEN**
Frozen date: `2026-08-27`

Dataset SHA: `0f5314ef183a7fe480f9d6f577c6a1261c48f7215827ba6388b2b0fcdb944502`
Normative protocol SHA: `f9318103a27412d09765fa559c1d68a572fe0b8f20e79e7956beb2e28c036448`
Orchestrator SHA: `32ae77d8c8a714a5f27bdb6e5a4fab2dac5290ebacbbbece610f2620fa18cbab`
Training SHA: `7177e280c16a0b136411768fba1b03997567c89a13bc751197f3dc0bcc482df0`
Methods SHA: `8582e9b3581181d1570e9a59ee0a2e4bccc803774ee1ed851d86bc233d3b9af0`
Evaluation SHA: `a3c0d30d27f5e58d0c76d4759745d471b0777afab99fb7144ad83597921b0459`
Gate SHA: `70bd7e43edef1ee6e15ca5e6089e55a09a7ad573973f292a726f834d3e1bc940`
Requirements SHA: `525193c699bde6c88889ddd3a2b8b97e309011f6bf196df4aa3d748d8af38ae4`
Split manifest SHA: `77610caccfb923401ba060fdf383412810c47b9f8fddf5097a88ac1c45bcb319`
Data validation SHA: `aca725d748843054736c59fc2ad4201e56925cb5ee2691a617cc846bbe14eb99`
PFA leakage audit SHA: `5ed93c7894e0a2d6366344ef56a67196b26c4f0a3d98e1bb0719994cc1b075e1`
Dry-run manifest SHA: `1f276eb9c2b16d9222187b791333cfbcc12b5128ee94a5d1001f357fbaa16910`
Dry-run validation SHA: `ca402ad5319245d045aa175136240ec74766f3d7a90ed53933abcda1c10fea4d`

## Frozen configuration

PFA uses L-BFGS-B with `C=1.0`, `maxiter=1000`, `ftol=1e-9`, and the
predeclared tie tolerance `1e-6`.

BKT uses SLSQP with `lambda=10.0`, `minimum_interactions=20`,
`maxiter=2000`, `ftol=1e-9`, tie tolerance `1e-6`, and bound-hit tolerance
`1e-6`. Parameter bounds are `L0=[0.01,0.99]`, `T=[0.001,0.30]`,
`G=[0.01,0.40]`, and `S=[0.01,0.40]`, with `G+S<=0.95`.

The five fixed `(L0,T,G,S)` starts are:

1. `(0.20,0.05,0.20,0.10)`
2. `(0.50,0.10,0.20,0.10)`
3. `(0.80,0.05,0.10,0.20)`
4. `(0.30,0.20,0.30,0.05)`
5. `(0.70,0.15,0.05,0.30)`

## Frozen evaluation contract

- Split: learner-disjoint 70/15/15 after sorting unique learner IDs.
- Split seed: `20260818`.
- Primary metrics: AUC, log loss, Brier score.
- Secondary metrics: RMSE and threshold-0.5 accuracy.
- Scopes: overall interactions, unweighted macro learner, unweighted macro skill.
- Bootstrap: 1,000 learner-level replicates, seed `20260818`, percentile 95% CI.
- Comparisons: fitted BKT vs skill prior; fitted BKT vs PFA; PFA vs skill prior.
- Difference direction: positive favors the first named model.
- Multiplicity: Holm adjustment across the three comparisons separately within
  each primary metric family.

## Runtime

- Python: `3.12.10`
- NumPy: `2.3.5`
- Pandas: `3.0.5`
- SciPy: `1.16.3`

## Provenance and execution policy

Git HEAD at freeze time is `0ce6f0600f73ef0d0fd353176b6c38fd8f9d67d9`.
The research source tree was not represented by that commit, so reproducibility
is bound to the per-file SHA values above rather than falsely claiming a clean
commit. The final orchestrator validates every bound artifact, configuration,
execution-contract field, and runtime before it materializes test rows.

The first final attempt atomically creates `FINAL_RUN_ATTEMPT.json`. A failed or
completed attempt consumes the one-shot authorization and cannot be rerun.

## Freeze checklist

- [x] Dry-run artifacts validated in the pinned environment.
- [x] Test rows loaded by dry-run: zero.
- [x] Dataset and A2/A3/A4 fingerprints rechecked.
- [x] Normative protocol and implementation fingerprints rechecked.
- [x] PFA configuration frozen exactly.
- [x] BKT configuration, bounds, starts, and fallback threshold frozen exactly.
- [x] Split, metrics, bootstrap, paired comparisons, and Holm rule frozen exactly.
- [x] One-shot held-out execution guard tested.
- [x] RQ1 is independent of the still-blocked RQ2 lane.
