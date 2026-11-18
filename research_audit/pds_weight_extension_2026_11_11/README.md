# PDS weight extension (synthetic, local)

This directory holds a separate, prospectively specified sensitivity experiment for the Priority PDS coefficient. It does **not** modify the frozen 98-cell Simulation V2 study. Read `PROTOCOL_CANDIDATE.md`, `SOURCE_FREEZE.json`, `RESULT_AND_12_REVIEW_ITEMS.md`, and `VALIDATION_PATH_INCIDENT.md` before interpreting results.

## Environment

Windows Python 3.12.10, NumPy 2.4.6, SciPy 1.18.0; PCG64. Run from the repository root. Set `PYTHONPATH` to the repository root and this directory. `runner.py preflight` checks frozen source/Graph hashes, exact extension source hashes, runtime versions, and artifacts/local free space. The immutable source-freeze manifest is distinct from the frozen Simulation V2 manifests.

## Procedure

The completed run used these commands in order:

```powershell
$env:PYTHONPATH='.;.\research_audit\pds_weight_extension_2026_11_11'
$env:OPENBLAS_NUM_THREADS='1'
$env:OMP_NUM_THREADS='1'
python research_audit\pds_weight_extension_2026_11_11\runner.py preflight
python research_audit\pds_weight_extension_2026_11_11\runner.py run-validation
python research_audit\pds_weight_extension_2026_11_11\runner.py analyze-validation
python research_audit\pds_weight_extension_2026_11_11\runner.py run-heldout
python research_audit\pds_weight_extension_2026_11_11\runner.py analyze-heldout
python -m unittest discover -s research_audit\pds_weight_extension_2026_11_11 -p 'test_*.py' -q
```

Do not change source code or `SOURCE_FREEZE.json` in order to replay the recorded run. Do not merge checkpoints from the historical failed run. Replaying `analyze-validation` and `analyze-heldout` reads the existing bound archives, checks both backup versions and compares any existing write-once reports byte-for-byte. A genuinely independent replay should copy the bound artifacts/local artifacts to an isolated machine and verify the hashes and runtime there; that cross-machine replay has **not** been performed.

## Artifact locations

- Validation archive: `artifacts/SimulationV2/pds-weight-extension/b477a3589c3b70b7c746b7dc43f74dd17a561361373ca98e0c452bc06e8f0c4b/validation`.
- Held-out archive: `artifacts/SimulationV2/pds-weight-extension/a0fe16ce48df593b4aa95ace37eed4c8fa74ba0a458306d1949190e42d2dec33/heldout`.
- Each archive's same-run off-volume backups: `artifacts/SimulationV2/pds-weight-extension-backups/<run-id>\<split>\v1` and `v2`.
- Both backup versions also contain an `analysis/` copy of that split's final selection/report and bootstrap plan; these post-analysis copies were SHA256-verified against the . originals.
- The validation `selection.json` records all five cell means, admissibility, bootstrap intervals, full replication means and the selected weight. The held-out `heldout_report.json` records the selected policy and prespecified 0.35 reference. Each split's `bootstrap_plan.json` stores the actual resampling indices.
- `chunks/*.json` contain source-bound learner inputs, estimated mastery, paths, action-by-action transition traces, outcomes and Graph-transform operation records when applicable. Receipts and completion markers bind both backup versions.

## Claim limit

Alpha 0 was selected among five prespecified weights by the ten-cell validation rule; no positive alpha passed the adverse-environment constraint. Held-out alpha 0 equals G-M, and held-out 0.35 is negative relative to G-M. The other positive alphas were not evaluated on held-out. This is conditional simulated gain, not measured real-student learning or an optimal coefficient for other curricula. No multiplicity-adjusted p-value is claimed.
