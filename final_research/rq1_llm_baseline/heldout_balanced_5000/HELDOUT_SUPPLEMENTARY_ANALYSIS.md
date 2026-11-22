# Held-Out Supplementary Analysis

SUPPLEMENTARY ROBUSTNESS ANALYSIS
Comparison: Frozen BKT vs `gemini-3.7-flash`.
Paired N: 2564.

| Metric | BKT | LLM | Difference (positive favors LLM) |
| --- | ---: | ---: | ---: |
| auc | 0.715986 | 0.737912 | 0.021926 |
| log_loss | 0.586770 | 0.591857 | -0.005087 |
| brier | 0.200338 | 0.201353 | -0.001015 |
| rmse | 0.447591 | 0.448723 | -0.001133 |
| accuracy | 0.695788 | 0.705148 | 0.009360 |

Claude+Gemini common valid rows: 2555.
Claude+Gemini common learners: 604.
Claude-vs-Gemini is descriptive only and is not a winner-selection analysis.

Gemini first-shot reliability is 0.5128. Most failures after the usable segment
are rate-limit responses, so valid rows must not be treated as a random sample
of all 5,000 targets. The positive Gemini AUC difference on 2,564 paired rows is
therefore supplementary descriptive evidence only and does not support a
primary or model-winner claim.

The supplementary direct-LLM held-out analysis applies to the 604 held-out learners with at least one target satisfying the frozen Direct-LLM eligibility rule. Twenty-one held-out learners had no eligible target because all available TEST targets lacked prior interaction history and therefore could not enter the direct-LLM task without changing the frozen semantics.
