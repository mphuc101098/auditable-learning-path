# Step12N Offline Claim Closure Report

Status: OFFLINE_CLOSURE_COMPLETE / HUMAN_VERIFY_REQUIRED.

| Required item | Result |
|---|---|
| New LLM inference calls | 0 |
| Held-out inference reopened | NO |
| Claude primary status | FINAL; 4,990 paired rows / 604 learners |
| Claude supported findings | Lower BKT LogLoss, Brier and RMSE on paired rows; primary finite-resolution Holm bounds below 0.010 |
| Claude unsupported finding | A Claude AUC advantage is not supported; AUC and Accuracy intervals cross zero; no equivalence claim |
| Gemini analysis status | FINAL, SUPPLEMENTARY / POST-HOC TRANSPORT RECOVERY |
| Gemini paired scope | 4,630 paired rows / 604 learners |
| Gemini first-shot reliability | 2,564/5,000 = 51.28%, unchanged |
| Gemini eventual coverage | 4,630/5,000 = 92.60% |
| Gemini supported finding | Higher AUC on recovered valid rows; raw empirical p=0.020; supplementary only |
| Gemini limitations | Transport-selection bias; 370 missing targets; no missing-at-random assumption; other four intervals cross zero; no primary Holm family |
| Zero-p reporting corrected | YES; raw display <0.002*, conservative primary Holm display <0.010*, derived from the frozen two-tail finite grid |
| Primary/supplementary distinction preserved | YES; two panels, no cross-model leaderboard or winner selection |
| Estimand preserved | YES; 604 represented / 21 zero-eligible, not all 625 inferred |
| Provider identity caveat preserved | YES; metadata is not independent upstream identity proof |
| RQ1 direct-LLM experiment closed | YES |
| Held-out LLM inference closed | YES |
| Original RQ1 unchanged | YES; CLOSED_IMMUTABLE |
| GPT/DeepSeek status | Validation-only operational evidence, not held-out arms |
| New bootstrap or fitting | NO; existing intervals reused, point metrics and Holm algebra checked offline |
| HUMAN VERIFY REQUIRED | YES |

## Numerical and Reporting Verification

The closure generator checks source SHA, paired counts, metric values recomputed
from saved predictions, oriented differences, bootstrap contract fields and
primary Holm arithmetic. It preserves every original C/D/E artifact and original
RQ1 file, checking before/after source fingerprints. Network connections are
blocked in the offline generator. No provider SDK or runner is invoked.

The old operational report's NOT_AVAILABLE token totals conflict with the
presence of some per-case token values. The canonical operational table now
reports observed counts and partial known subtotals from those immutable usage
files. This is a documented reporting clarification, not modification of the
source record. No complete token/billing totals or cost estimates are fabricated.

The numerical audit is `NUMERICAL_CONSISTENCY_AUDIT.json`. Source hashes and output
hashes are in `SOURCE_SHA256.json` and `STEP12N_OUTPUT_MANIFEST.json`. The figure
plots only frozen paired differences and intervals and makes sample/analysis
differences explicit. Tests and visual inspection are recorded in `VERIFICATION.md`.

## Statistical Decision

Use the finite-resolution bound actually supported by the centered two-tail
implementation, not a generic p<0.001 substitution. The asterisk marks an
empirical-grid display bound, not a new estimator or confidence bound on a true
p-value. Numeric source columns remain unchanged for audit. See
`STATISTICAL_REPORTING_NOTES.md` for the exact calculation and Holm semantics.

## Claim Closure

The claim-evidence matrix freezes task-limited support and explicitly rejects
universal BKT/LLM superiority, latent-mastery and learning-gain claims. Primary
Claude evidence and supplementary recovered Gemini evidence remain separate.
BKT-state context compression with path fidelity is open and untested.

## Next Request and Stop

`NEXT_REQUEST_DRAFT.md` proposes Step13: a low-cost paired context-compression
experiment, raw history + graph versus BKT state + graph. It is not an approval,
protocol freeze or permission to call an API. The current task stops after
offline closure and human-review packaging. All held-out inference remains closed.
