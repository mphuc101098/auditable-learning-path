# Reproduce and audit this reviewer package

## Scope

The V2 ZIP is a source-and-derived-evidence package. It includes the exact completed factorial analysis JSON, three archive/backup completion markers, source and fixture tests, the 4,000-draw index plan and draw cube, result tables, and `SHA256SUMS.csv`. It does not contain the 7,200 raw checkpoint traces or their two full backup versions. Those remain in the original local artifacts/local archives and must not be relabeled as a new run. The original 98-cell study, Graph and manuscripts are outside this package's write scope.

## Portable read-only verification

Extract the ZIP into a new empty directory preserving relative paths. Use Python 3.12.10, NumPy 2.4.6 and SciPy 1.18.0. Independently verify every ZIP entry against `SHA256SUMS.csv` and confirm the three completion-marker hashes are identical. From the extracted directory root:

```powershell
py -3.12 -m unittest research_audit.reviewer12_robustness_2026_11_12.test_factorial_extension research_audit.reviewer12_robustness_2026_11_12.test_hierarchical_bootstrap -v
py -3.12 -m research_audit.reviewer12_robustness_2026_11_12.audit_derived
py -3.12 -m research_audit.reviewer12_robustness_2026_11_12.replay_bootstrap --analysis bound_input/factorial_analysis.json
```

The replay command checks bound analysis, saved resampling plan/draw hashes, nine individual upper-unit draws and one profile interval. The read-only derived audit independently checks result identities, point-estimate consistency, adverse cells and interval-sign counts. Neither command samples a learner or modifies a frozen artifact.

To recompute **all** bootstrap draws from the analysis JSON in a fresh review workspace, call `unit_array`, `resampling_plan` and `bootstrap_draws` from `hierarchical_bootstrap.py` and compare the generated draw cube elementwise to `results/bootstrap_draws.npz`; do not call its write-once `run()` on the original directory. The saved plan supplies complete E80/G20/nested resampling indices, so no undocumented RNG state is needed.

## Full raw-checkpoint verification

The . archive contains 7,200 checkpoint JSONs, one analysis JSON and two archive-control files (about 3.889 GiB). Each . backup version contains 7,200 checkpoint JSONs, 7,200 receipts and a completion marker (about 3.888 GiB each). Raw-trace replay requires read-only access to all three locations, the original source-bound Gate F/Gate V records and the exact Graph. The original `factorial_extension analyze` path validates complete archive and backup bytes before accepting an analysis, but is write-once and must not be run against an already completed archive. A reviewer should make a verified isolated copy or implement a read-only validator. Merely checking the completion markers in this ZIP is not a substitute for raw-byte verification.

No public repository URL, DOI or cross-machine replay is asserted. The owner must approve distribution and any transfer location. Current results are conditional synthetic findings, not measured learning outcomes.
