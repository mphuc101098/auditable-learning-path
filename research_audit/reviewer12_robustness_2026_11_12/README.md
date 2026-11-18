# Reviewer robustness extension (2026-11-12)

This folder keeps three distinct tasks together without changing the frozen Simulation V2 study:

1. `EXISTING_EVIDENCE_SYNTHESIS.md` indexes completed 98-cell, Graph-mismatch and PDS-weight analyses. It does not recompute or selectively discard the original results.
2. `FACTORIAL_EXTENSION_PROTOCOL.md` specifies a separate exploratory synthetic experiment before any new outcomes. `factorial_extension.py` implements the nine-profile, ten-template, 7,200-checkpoint design using the frozen scientific primitives. `SOURCE_FREEZE.json` binds its exact source, protocol, archive helper, original Graph, frozen manifest and seed.
3. `CSEAL_BENCHMARK_FEASIBILITY.md` compares components to the published CSEAL method. It is not a numerical CSEAL benchmark.

The completed findings are in `FACTORIAL_EXTENSION_RESULT.md`; `HIERARCHICAL_BOOTSTRAP_AUDIT.md` explains the subsequent descriptive uncertainty analysis and replay. `REVIEWER_12_RESPONSE_MATRIX.md` gives a request-by-request status, and `RUN_EVIDENCE.md` records verifiable local execution evidence and log limitations.

For review, start with `FINAL_AUDIT_AND_HANDOFF.md`, then `REPRODUCE_AND_AUDIT.md`. `PAPER_PATCH_CANDIDATE.md` is uninstalled wording for a future versioned paper derivative; it is not a publication-ready release. `DEFERRED_REVIEW_ITEMS.md` separates external decisions and unexecuted comparisons.

## Reproduce the extension on the designated Windows machine

Use Python 3.12.10, NumPy 2.4.6 and SciPy 1.18.0, with the frozen project source and original Graph unchanged. The extension requires an archive volume at `.` and backup volume at `.`, each with at least 24 GiB free. The run is write-once and bound to its source and destination; do not copy or relabel checkpoints from another run.

```powershell
py -3.12 -m unittest research_audit.reviewer12_robustness_2026_11_12.test_factorial_extension -v
py -3.12 -m research_audit.reviewer12_robustness_2026_11_12.factorial_extension preflight
py -3.12 -m research_audit.reviewer12_robustness_2026_11_12.factorial_extension run
py -3.12 -m research_audit.reviewer12_robustness_2026_11_12.factorial_extension analyze
py -3.12 -m research_audit.reviewer12_robustness_2026_11_12.summarize_factorial
py -3.12 -m unittest research_audit.reviewer12_robustness_2026_11_12.test_hierarchical_bootstrap -v
py -3.12 -m research_audit.reviewer12_robustness_2026_11_12.hierarchical_bootstrap
py -3.12 -m research_audit.reviewer12_robustness_2026_11_12.replay_bootstrap
```

`run` safely resumes the same binding after checking all committed chunks and copying missing backups. `analyze` requires all 7,200 checkpoints, valid archive completion and both verified backup versions. It writes an immutable `analysis.json` in the . run directory, including 21,600 upper-unit contrast rows and 270 cell-contrast rows. The summarizer writes complete CSVs into this folder's `results/` directory and refuses to overwrite them.

This extension uses a *new* deterministic seed and Graph draws. Its conditional synthetic effects must not be pooled with the original confirmatory H01-H16 tests or represented as real-student learning gains. The original 7,840-checkpoint run and the earlier PDS-weight extension are untouched. The later joint bootstrap intervals are unadjusted and descriptive; no new confirmatory p-values or H01-H16 tests were produced. The bootstrap command is write-once and refuses to overwrite its existing outputs.
