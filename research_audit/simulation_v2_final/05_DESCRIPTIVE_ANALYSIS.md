# Simulation V2 descriptive analysis

Status: `COMPLETE`, conditional synthetic data only. The [98-cell policy summary](DESCRIPTIVE_98_CELL_POLICY_SUMMARY.csv) is a read-only SHA256-bound aggregation of all 7,840 validated checkpoints, not a new statistical analysis. It contains 686 cell-policy rows, observed availability, sign counts, actions, weak-set counts and graph-level mean ranges.

Across 98 conditions there are 1,097,600 policy-outcome records (156,800 per policy). The primary outcome is available in 1,029,686 records and missing for the protocol-defined empty baseline true-weak set in 67,914 (9,702 per policy). Among available outcomes, 8,103 are negative, 33,196 zero and 988,387 positive. Missingness was not imputed.

| Policy | Available / total | Negative | Zero | Positive | Mean primary among available |
| --- | ---: | ---: | ---: | ---: | ---: |
| RANDOM | 147,098 / 156,800 | 1,617 | 4,846 | 140,635 | 0.01343175 |
| B1 | 147,098 / 156,800 | 1,138 | 4,344 | 141,616 | 0.01464443 |
| B3 | 147,098 / 156,800 | 1,119 | 5,195 | 140,784 | 0.01362404 |
| P | 147,098 / 156,800 | 974 | 4,540 | 141,584 | 0.01450174 |
| G-M | 147,098 / 156,800 | 824 | 4,477 | 141,797 | 0.01499433 |
| G-R | 147,098 / 156,800 | 928 | 4,812 | 141,358 | 0.01468385 |
| G-PDS | 147,098 / 156,800 | 1,503 | 4,982 | 140,613 | 0.01343405 |

These pooled means are descriptive across different cells, not a paired policy effect estimate. Use the frozen H01-H16 contrasts for inference. The CSV preserves each cell's observed denominator and graph-level range so that adverse and null strata remain visible.
