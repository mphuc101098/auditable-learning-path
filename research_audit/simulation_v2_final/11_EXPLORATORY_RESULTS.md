# Prespecified exploratory contrasts

Status: `COMPLETE / EXPLORATORY_ONLY`. Exact values and bootstrap-plan identities are in [FROZEN_ANALYSIS_EVIDENCE.json](FROZEN_ANALYSIS_EVIDENCE.json). These contrasts are not part of the H01-H16 Holm family. Their 95% intervals are descriptive and must not be presented as adjusted confirmatory evidence.

| Contrast | Effect | Descriptive 95% CI |
| --- | ---: | --- |
| X-G-S-b5 | 0.00144249 | [0.00111965, 0.00177890] |
| X-G-S-b10 | 0.00124880 | [0.00106119, 0.00143878] |
| X-G-M-b5 | -0.00003411 | [-0.00045628, 0.00040098] |
| X-G-M-b10 | -0.00023331 | [-0.00058519, 0.00008235] |
| X-P-S-b5 | -0.00015379 | [-0.00037807, 0.00006920] |
| X-P-S-b10 | -0.00016188 | [-0.00031839, -0.00000171] |
| X-P-M-b5 | -0.00019381 | [-0.00057006, 0.00015586] |
| X-P-M-b10 | 0.00000094 | [-0.00026269, 0.00026625] |
| I-G-b5 | -0.00001349 | [-0.00033547, 0.00032096] |
| I-G-b10 | -0.00014203 | [-0.00040528, 0.00009511] |
| I-P-b5 | -0.00014016 | [-0.00042633, 0.00012566] |
| I-P-b10 | 0.00000672 | [-0.00018949, 0.00020195] |

The central interaction intervals include zero at both budgets for both G and P. These results describe simulator sensitivity; they do not establish a real-student or Graph-validity effect. The names and exact contrast construction follow the frozen `exploratory_results()` implementation.
