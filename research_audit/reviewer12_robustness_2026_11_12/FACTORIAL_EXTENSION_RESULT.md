# Exploratory factorial robustness result

Completed 2026-11-12 (Asia/Bangkok). **Conditional synthetic simulation only.** This is a separate extension, not a revision of the frozen 98-cell study or its H01-H16 family. It is not an observed student-learning result or an independently reviewed estimate.

## Design and completion

The prospective design in `FACTORIAL_EXTENSION_PROTOCOL.md` was executed without changing the configuration: one center plus eight eta x response-discrimination x transition-noise corners, each across ten focused templates, 20 Graph coordinates, four replications and 20 learners. All 7,200 checkpoints were written once. The full . archive and both . backup versions each have 7,200 checkpoint files; each backup has 7,200 receipts. All three completion markers are present and verified. The archive analysis retained 270 cell-contrast rows and 21,600 upper-unit rows. There are 1,510 available baseline true-weak learners per cell, identically across the nine profiles; empty-baseline cases were retained and excluded symmetrically from primary contrasts.

| Profile | eta | Discrimination | Noise SD | Equal-ten-cell P-G-M | P-B3 | B3-B1 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| CENTER | 0.09 | 1.2 | 0.01 | -0.000467254 | +0.000822946 | -0.001106185 |
| F01 | 0.04 | 0.7 | 0.005 | -0.000176809 | +0.000254894 | -0.000386209 |
| F02 | 0.04 | 0.7 | 0.02 | -0.000222205 | +0.000211240 | -0.000419822 |
| F03 | 0.04 | 1.8 | 0.005 | -0.000207351 | +0.000380765 | -0.000580793 |
| F04 | 0.04 | 1.8 | 0.02 | -0.000131258 | +0.000400742 | -0.000493106 |
| F05 | 0.16 | 0.7 | 0.005 | -0.000633427 | +0.001033565 | -0.001311414 |
| F06 | 0.16 | 0.7 | 0.02 | -0.000678683 | +0.000987504 | -0.001339984 |
| F07 | 0.16 | 1.8 | 0.005 | -0.000873896 | +0.001466897 | -0.002199169 |
| F08 | 0.16 | 1.8 | 0.02 | -0.000798081 | +0.001485117 | -0.002106570 |

Across the 90 profile-template combinations, P-G-M was negative in **88**, positive in **two** (F04/V2-002, +0.000064307; F04/V2-014, +0.000010938). P-B3 was positive in **89**, negative in **one** (F02/V2-016, -0.000027529). B3-B1 was negative in 76 and positive in 14. Thus P-B3 positivity does not imply P-G-M superiority, consistent with the earlier full-98-cell audit. The two positive P-G-M exceptions and negative P-B3 exception are retained, not averaged away.

## Factorial sensitivity

Over the eight corner profiles (not the center), the equal-template P-G-M high-minus-low main differences are -0.000561616 for eta, -0.000074865 for discrimination and +0.000015314 for noise. The corresponding P-B3 differences are +0.000931360, +0.000311580 and -0.000012880. These are finite-grid descriptive contrasts, not causal effects of real classroom parameter changes. The mean eta x discrimination difference-of-differences is -0.000210136 for P-G-M and +0.000307786 for P-B3. The mean eta x noise contrast for P-G-M is -0.000000068; the discrimination x noise contrast is +0.000121280; the three-way contrast is -0.000000418. All 120 per-template interactions, including counterexamples, are in `results/CELL_INTERACTIONS.csv`.

The separately completed joint hierarchical bootstrap (`HIERARCHICAL_BOOTSTRAP_AUDIT.md`) provides 4,000 unadjusted descriptive percentile draws with seed 20261115. The same E80 or G20/nested resampling indices are reused across profiles, policies, and budgets. For P-G-M, eight of nine profile intervals are wholly negative; F04 crosses zero. For P-B3, eight of nine are wholly positive; F02 crosses zero. The eta x discrimination P-G-M interaction has a descriptive interval of [-0.000338392, -0.000079402], while many other interaction intervals cross zero. These are not multiplicity-adjusted confirmatory tests and do not establish educational importance. No p-values were computed for this extension. The eight corners share learner random coordinates and Graph draws; they are not eight independent cohorts. Learner-rate heterogeneity was held fixed at width 0.20, while the original frozen one-factor grid already tested widths 0.05 and 0.40. The extension does not cover C_TRANSFER, all five mismatch treatments, arbitrary noise levels, or real Graph errors. D03 expert Graph validity remains pending.

## Provenance and verification

- Extension run ID: `1b34b605b1499c970a415cc29e595380d2586b79d5f4294d96aaf723680b061c`.
- Archive: `artifacts/SimulationV2/reviewer12-factorial/<run_id>`; two backups: `artifacts/SimulationV2/reviewer12-factorial-backups/<run_id>\v1` and `v2`.
- Completion marker SHA256: `e98963a3f1901b2082661461c04aa7e6e6e45239159f5c6167f4b476dfc1345e`.
- Analysis JSON SHA256: `762b937e239d9fe6450b9d0879633fb9fbd1d5a840ea0262cad21fd44f445904`.
- Prespecified runner SHA256: `b3d4007dce1bf4a60754a469380edfa59df3ed82dd45b1aa2f50f906fd4e1282`; prospective analysis-summary source SHA256: `a89b1baa37be5c1cc2d14263bf0cbbf8bcb166833d9b14fb7653051589fe9387`.
- Original Graph SHA256: `baa46bb6dd54ac09a28dd5ea82d4745da86167a8433969bcc6d53b3a371b7769`. Frozen manifest SHA256: `cf311250a64ed9f61c7a5ca610fa47c5792ae28374ff41c69839ce26566f539f`. Gate F 39/39 and 14 scientific source checks passed after the run. Python 3.12.10, NumPy 2.4.6 and SciPy 1.18.0 were verified.
- Six fixture tests passed after completion. The earlier PDS validation and held-out completion hashes remained unchanged. No manuscript, original Graph, Gate F source or H01-H16 analysis was edited.

The four result CSV files are `results/PROFILE_SUMMARY.csv`, `results/FAMILY_SUMMARY.csv`, `results/CELL_INTERACTIONS.csv` and `results/INTERACTION_SUMMARY.csv`. Their exact SHA256 values are listed in the final local inventory below.

| Result file | SHA256 |
| --- | --- |
| `PROFILE_SUMMARY.csv` | `fca128dd27f519bdcd51db900464bbc278e785e6fca6fa6025c561007b699009` |
| `FAMILY_SUMMARY.csv` | `96e98fa63209dd07cfeef2b14dc81c16057dd9f97c8144dff50bcec70894225c` |
| `CELL_INTERACTIONS.csv` | `a3a54b40f3e2d9361d5e0b72121ffc8fb17f275a01960f15cdceb42e3d0b097d` |
| `INTERACTION_SUMMARY.csv` | `6f312acf657a6007bfea247fb84263602878c71baf2b34f6ead41401af8206d1` |

Disposition: `EXPLORATORY_EXTENSION_COMPLETE / INDEPENDENT_REVIEW_PENDING / NO_REAL_LEARNER_EFFECT_CLAIM`.
