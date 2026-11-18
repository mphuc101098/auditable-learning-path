# Reviewer 12 evidence audit and handoff

Recorded 2026-11-12, Asia/Bangkok. The prior 98-cell experiment and its H01-H16 family were not changed. The new nine-profile factorial extension is a separate exploratory simulation, not an additional confirmatory test. Current IJCS, thesis and frozen protocol snapshots were not overwritten.

## Completed work

| Evidence layer | Verified outcome | Boundary |
| --- | --- | --- |
| Original 98-cell P versus G-M audit | 97/98 paired differences negative; 82/98 separate unadjusted cell intervals wholly negative. | Post-hoc descriptive; original article may predate interval audit. |
| Separate five-weight PDS study | Validation rule chose alpha 0; held-out 0.35 minus G-M was -0.000568682. | Conditional synthetic; alpha 0 equals G-M by construction, not proof of a global optimum. |
| New factorial extension | 7,200/7,200 checkpoints with two complete backup versions; 88/90 P-G-M cell points negative, 89/90 P-B3 positive. | Nine finite profiles only; no real-student calibration. |
| Joint bootstrap | 4,000 saved paired hierarchical draws; 8/9 P-G-M profile intervals wholly negative, F04 crosses zero. | Unadjusted descriptive intervals; independent statistical review pending. |
| Derived-result audit | 270 cell, 27 profile and 12 interaction rows; all hashes and adverse-case identities matched. | Does not itself rehash the full 7,200 raw traces. |
| Local replay | Nine saved draw values and one profile interval reconstructed from the bound upper-unit analysis and saved indices. | Local arithmetic replay, not independent cross-machine reproduction. |

Integrity checks: the frozen Gate F manifest passed 39 entries, 14 scientific source bindings passed, original Graph SHA256 remained `baa46bb6dd54ac09a28dd5ea82d4745da86167a8433969bcc6d53b3a371b7769`, and frozen experiment manifest SHA256 remained `cf311250a64ed9f61c7a5ca610fa47c5792ae28374ff41c69839ce26566f539f`. Pinned local runtime: Python 3.12.10, NumPy 2.4.6, SciPy 1.18.0. Eleven factorial/bootstrap fixture tests passed, along with Python compilation, post-run preflight and read-only derived-result audit. The source and artifact hashes are in `SOURCE_FREEZE.json`, `results/BOOTSTRAP_PROVENANCE.json` and ZIP `SHA256SUMS.csv`.

## Twelve-request disposition

Requests 4, 5, 6, 8, 9, 10 and 11 have bounded, reportable evidence for their specified synthetic/scenario questions. Request 12 has a local source-and-derived-results package and raw archives, but no approved public release or independent full replay. Requests 1 and 2 have a documented closest-method comparison and defensible contribution boundary, not an exhaustive novelty proof. Request 7 has equations, constraints and scenario rationale, but not empirical calibration of exact parameter values. Request 3 has **no** direct CSEAL numerical benchmark; existing policies must not be renamed CSEAL. The detailed row-by-row matrix is `REVIEWER_12_RESPONSE_MATRIX.md`.

## Scientific and release caveats

The simulation's hidden-state gain is not real educational gain. D03 Graph content validity, simulator parameter calibration, CSEAL matched training/evaluation, independent statistical assessment, and public release approval remain open. Graph-mismatch transformations are controlled stress tests, not estimates of real-world graph-error prevalence. Do not promote many inspected unadjusted intervals into confirmatory significance, or claim that the PDS reference coefficient is optimal. The full raw checkpoint stream and console stdout are not embedded in the small review ZIP; full artifacts/local archives remain local. See `DEFERRED_REVIEW_ITEMS.md` for review gates and `REPRODUCE_AND_AUDIT.md` for exact replay scope.

Review disposition: `EVIDENCE_PACKAGE_COMPLETE_FOR_LOCAL_REVIEW / EXTERNAL_VALIDATION_PENDING / MANUSCRIPTS_UNCHANGED`.
