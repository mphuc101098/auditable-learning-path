# Claim, Evidence and Boundary Matrix

The accepted experiment supports task-specific paired comparisons, not a
cross-model leaderboard. Evidence IDs refer to frozen files listed below.

| Claim | Status | Evidence | Boundary / permitted wording |
|---|---|---|---|
| BKT remains competitive with direct modern LLM inference | SUPPORTED | A: AUC and Accuracy intervals cross zero; all three probability-loss intervals favor BKT | Frozen ASSISTments task and this direct Claude baseline only. No detected difference is not an equivalence or non-inferiority result. |
| BKT has better probabilistic-loss performance than Claude | SUPPORTED | A: LogLoss difference -0.184842; Brier -0.011239; RMSE -0.012410; intervals below zero, primary Holm reporting bound <0.010* | Same 4,990 paired rows / 604 learners, frozen probability clipping and learner bootstrap. Lower loss does not by itself prove superior calibration across every slice. |
| Claude has better AUC than BKT | NOT SUPPORTED | A: difference +0.005028, CI [-0.005189, 0.016306], Holm-adjusted p=0.540 | A numerical AUC difference is observed; the primary comparison did not detect an advantage. |
| Gemini has higher discrimination than BKT | SUPPLEMENTARY SUPPORT | B: AUC difference +0.014158, CI [0.002454, 0.025819], raw p=0.020 | 4,630 eventual-valid rows / 604 learners after post-hoc transport recovery; no primary Holm family, selection and multiplicity caveats remain. Not confirmatory. |
| BKT is universally better than LLMs | NOT SUPPORTED | A and B show metric-dependent patterns | One dataset family, specific fitted BKT and zero-shot direct LLM configurations; no universal inference. |
| LLMs can replace specialized KT | NOT SUPPORTED | A/B do not test component replacement or downstream behavior | Replacement, cost-benefit, state fidelity, pedagogical outcomes and operational constraints require separate evaluation. |
| BKT improves pedagogical learning outcomes | NOT SUPPORTED | No intervention or learning-gain outcome | Next-response predictive metrics cannot establish causal learning gains. |
| BKT state compresses context while preserving path fidelity | OPEN / NOT YET TESTED | No paired compression/path-fidelity experiment in A/B | Step13 is a proposal only; no new inference or graph experiment is authorized here. |
| Gemini is better than Claude | NOT SUPPORTED | A and B use 4,990 vs 4,630 valid rows and different execution histories | Do not choose a winner from these cross-panel test metrics. No direct matched model comparison is inferred. |
| Probability losses establish true latent mastery recovery | NOT SUPPORTED | Only observed binary response prediction is evaluated | Latent-state validity is untested. |
| Recovery raised Gemini's first-shot reliability to 92.60% | NOT SUPPORTED | O: original 2,564/5,000 vs eventual 4,630/5,000 | First-shot remains 51.28%; recovery increases eventual coverage, a separate operational quantity. |
| Gemini failures are all upstream model failures | NOT SUPPORTED | O: gateway errors, 300 uncertain HTTP403, partial transport evidence | Use 'under the frozen gateway execution'. Provider-reported model metadata is not independent upstream identity proof. |
| Recovery increased eventual availability | SUPPORTED | O: 2,066 valid recoveries, eventual 4,630/5,000=92.60% | An observed post-hoc operational result; no missing-at-random or unobserved-case accuracy claim. |

## Evidence Sources

- A: `heldout_balanced_5000/BKT_CLAUDE_PAIRED_RESULTS.csv` and
  `BKT_CLAUDE_BOOTSTRAP_RESULTS.csv`.
- B: `gemini_transport_recovery/BKT_GEMINI_RECOVERY_PAIRED_RESULTS_FINAL.csv`
  and `BKT_GEMINI_RECOVERY_BOOTSTRAP_RESULTS_FINAL.csv`.
- O: `heldout_balanced_5000/HELDOUT_EXECUTION_MANIFEST.json`, immutable
  per-case usage files, and `gemini_transport_recovery/GEMINI_RECOVERY_EXECUTION_MANIFEST_FINAL.json`.
- Paths above are relative to `final_research/rq1_llm_baseline/`.
  `SOURCE_SHA256.json` preserves exact source fingerprints.
- `STATISTICAL_REPORTING_NOTES.md` explains the finite-grid asterisk notation;
  it does not alter the frozen numerical p-values or resample data.

## Scope

The direct-LLM held-out analysis applies to the 604 held-out learners with at least one target satisfying the frozen Direct-LLM eligibility rule. Twenty-one held-out learners had no eligible target because their available TEST targets had no prior interaction history. Not all 625 held-out learners received LLM inference.

Both methods operate on the same observable pre-target interaction stream, but use it according to their model semantics. Frozen BKT updates its target-skill state according to the existing RQ1 protocol, whereas Direct LLM receives the allowed prior multi-skill interaction sequence.

The comparison is specialized fitted BKT versus zero-shot general-purpose
Direct LLM. It does not cover all possible LLM adaptation, fine-tuning or
knowledge-tracing strategies. GPT/DeepSeek remain validation-only operational
evidence and are not additional held-out arms. Human verification is required.
