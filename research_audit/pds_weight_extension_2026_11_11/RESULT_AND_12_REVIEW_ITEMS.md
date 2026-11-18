# PDS-weight extension: validation and one-shot held-out result

Recorded 2026-11-11, Asia/Bangkok. This is a separate conditional **synthetic simulation**, not a real-learner effect, not a change to frozen Simulation V2, and not a new H01-H16 confirmatory test. The owner authorized proceeding to a result in Codex. No independent review of this new extension has yet been recorded.

## Prespecified design and disposition

- Five validation weights: 0, 0.175, 0.35, 0.525, 0.70. Ten focused factor templates, 80 replication checkpoints/cell, 20 learners/checkpoint. G-M is the paired control; alpha 0 reproduces it exactly.
- Selection objective: equal-cell mean P(alpha)-G-M primary simulated gain, subject to a nonnegative mean in each A0, B_WEAK and B_STRONG family. Smaller alpha breaks a 12-decimal tie.
- Validation seed 20261111; independently seeded held-out 20261112; descriptive 4,000-draw paired hierarchical bootstrap seed 20261113. Held-out evaluated only the selected weight, G-M and the prespecified 0.35 reference. All outputs and resampling indices were retained.
- Validation selected **alpha 0**. Every positive tested weight violated the nonnegative family constraint. This is a negative finding for the tested PDS weights, not evidence that a positive PDS contribution improves simulated outcomes.
- Held-out selected alpha 0 is identical to G-M, with difference exactly 0. The prespecified 0.35 reference had a negative difference in all ten held-out cells. The held-out positive-improvement condition was **not met**. No alternate weight was selected after viewing held-out results.

| Alpha | Validation mean difference vs G-M | Descriptive 95% bootstrap interval | Admissible on validation? |
|---:|---:|---:|---|
| 0 | 0 | [0, 0] | Yes (identity control) |
| 0.175 | -0.000316396 | [-0.000374825, -0.000258326] | No |
| 0.35 | -0.000564442 | [-0.000638216, -0.000490450] | No |
| 0.525 | -0.000698299 | [-0.000789388, -0.000610892] | No |
| 0.70 | -0.000763747 | [-0.000860671, -0.000672517] | No |

Held-out 0.35 minus G-M: **-0.000568682**, descriptive bootstrap interval **[-0.000638233, -0.000499920]**. By family: A0 -0.000245438; B_WEAK -0.000412721; B_STRONG -0.000886265. Alpha 0 minus G-M is 0 by construction, not a positive result. There were 1,511 evaluable learner coordinates per validation cell and 1,519 per held-out cell; budget pairs reuse the same learner coordinates, so these must not be presented as ten independent cohorts. Intervals are unadjusted descriptive intervals, not multiplicity-controlled confirmatory inference.

The defensible wording is: **"Under the specified synthetic simulator and equal-weighted ten-cell validation rule, zero was the selected weight among five prespecified levels; no tested positive PDS weight passed the adverse-environment constraint. On an independent held-out split, the selected zero-weight policy remained identical to G-M, while the prespecified 0.35 reference remained below G-M."** Do not say that zero is independently proven best among all five on held-out; the other three positive weights were deliberately not tested there. Do not say that an optimal real-student weight was found.

## Effect on the 12 reviewer questions

| # | Reviewer issue | What this result actually adds | Still needed |
|---:|---|---|---|
| 1 | Difference from KT + graph/prerequisite systems | No direct evidence from weight tuning. | Closest-work comparison and explicit method boundary. |
| 2 | Exact novel component | Shows Priority weight is a design variable, not a demonstrated novel or superior diagnosis algorithm. | Defensible contribution statement and closest-method comparison. |
| 3 | Direct CSEAL [9] benchmark | None. | Matched, feasible implementation or clearly scoped non-equivalence and limitation. |
| 4 | PDS coefficient sensitivity | **Directly addressed for five weights on ten focused synthetic cells**, with validation selection and one-shot held-out reference check. | Broader grids/scenarios only if a broader claim is desired; no post-hoc retuning of this run. |
| 5 | Why choose 0.35 | Provides an empirical check: 0.35 was a fixed reference, **not supported as optimal** here. | Historical design rationale; report 0.35 as reference, not optimized coefficient. |
| 6 | P vs G-M across 98 conditions | This extension is only ten cell templates; it does not replace the separate completed 98-cell paired audit, which found P-G-M negative in 97/98 cells. | Use the 98-cell audit as post-hoc descriptive evidence, not a new confirmatory family. |
| 7 | Theory/references for simulator parameters | No new calibration or theory. | Parameter provenance and source citations; state uncalibrated synthetic assumptions. |
| 8 | Choice of prerequisite-dependence levels | No new justification. | Explain scenario-design rationale and limits. |
| 9 | Heterogeneity/rate/noise/discrimination sensitivity | No new parameter-axis sweep; this varies only PDS alpha. | Analyze frozen sensitivity cells and, if needed, separately preregister further runs. |
| 10 | Graph mismatch construction/representativeness | Includes exact and PARTIAL_HIGH9 templates, not external representativeness. | Describe edit rules and expert/content-validity limits. |
| 11 | Other simulation scenarios and stability | Ten focused scenarios give a limited cross-environment check. C_TRANSFER and most mismatch settings were not included. | Broader preplanned scenario study for general stability. |
| 12 | Reproducible code/pseudocode | New source, source freeze, full checkpoint traces, graph operations, two backup copies and bootstrap indices are available locally. | Independent replay on another machine, public release decision and polished full-project reproducibility package. |

## Evidence and integrity

- Validation run ID: `b477a3589c3b70b7c746b7dc43f74dd17a561361373ca98e0c452bc06e8f0c4b`; archive completion SHA256 `d4ee051a6aa4ee5c1ce074b51b9e494d0ed9d0c7cea5dd6b84e2e1c31abcdb3e`; selection SHA256 `5bffee8bc1f08ae896720a462f2960bb043a99c227edf4307f925f266e4d2d62`.
- Held-out run ID: `a0fe16ce48df593b4aa95ace37eed4c8fa74ba0a458306d1949190e42d2dec33`; archive completion SHA256 `29208254e59ae0418c578f68e9619669db638708355a472b45402d7ffcea3947`; report SHA256 `70012b858135e16e3a491dba3f0a60f7f5008d658547882855db338374f76adb`.
- Each split has 800 . checkpoints and 800 checkpoints/receipts in each . backup version, plus all three matching completion markers. Both analysis commands completed only after full archive and backup verification. Original Graph SHA256 remains `baa46bb6dd54ac09a28dd5ea82d4745da86167a8433969bcc6d53b3a371b7769`; Gate F passed 39/39.
- The first aborted validation run with one unbacked checkpoint is preserved and excluded. See `VALIDATION_PATH_INCIDENT.md`.
- 25 new extension fixture tests passed. The unchanged Simulation V2 baseline suite yielded 110/112 with the two already documented obsolete Gate E test expectations; no test was altered to hide these failures. See `research_audit/gate_e_execution/optimized_install_20261021/OPTIMIZED_GATE_E_INSTALLATION_RESULT.md`.

Status: `EXTENSION_RESULT_COMPLETE / NEGATIVE_PDS_WEIGHT_FINDING / INDEPENDENT_REVIEW_PENDING`.
