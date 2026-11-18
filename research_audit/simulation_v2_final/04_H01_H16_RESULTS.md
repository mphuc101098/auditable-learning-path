# Frozen H01-H16 results

Status: `COMPLETE`, conditional synthetic Simulation V2. Run ID `2834b46361280021aa9aaa9d9827c752367b3d60cf4111b00b5d67c08eb3737e`.

The exact machine-readable results, cell IDs, 1,501 eligible learner pairs per contrast, bootstrap-plan hashes and exploratory analyses are in [FROZEN_ANALYSIS_EVIDENCE.json](FROZEN_ANALYSIS_EVIDENCE.json). The signed effect is the first policy minus the second policy; positive favors the first policy on the frozen primary outcome. The 95% bootstrap CI is descriptive, not Holm-adjusted. One two-sided Holm family covers all 16 tests; 4,000 hierarchical draws were retained.

| H | Condition | Contrast | Effect | Raw p | Holm p | Descriptive 95% CI |
| --- | --- | --- | ---: | ---: | ---: | --- |
| H01 | A0, b5 | B3-B1 | -0.002679 | 5.67e-15 | 8.50e-14 | [-0.003245, -0.002158] |
| H02 | A0, b5 | P-B3 | 0.001425 | 2.73e-9 | 2.73e-8 | [0.001027, 0.001858] |
| H03 | A0, b10 | B3-B1 | -0.001586 | 8.32e-16 | 1.33e-14 | [-0.001896, -0.001293] |
| H04 | A0, b10 | P-B3 | 0.000693 | 7.89e-6 | 5.88e-5 | [0.000402, 0.000974] |
| H05 | B-weak exact, b5 | B3-B1 | -0.002210 | 7.19e-14 | 1.01e-12 | [-0.002702, -0.001760] |
| H06 | B-weak exact, b5 | P-B3 | 0.001402 | 3.10e-10 | 3.41e-9 | [0.001040, 0.001793] |
| H07 | B-weak exact, b10 | B3-B1 | -0.001027 | 1.59e-10 | 1.91e-9 | [-0.001302, -0.000770] |
| H08 | B-weak exact, b10 | P-B3 | 0.000632 | 7.35e-6 | 5.88e-5 | [0.000372, 0.000885] |
| H09 | B-strong exact, b5 | B3-B1 | -0.000768 | 5.07e-6 | 4.56e-5 | [-0.001086, -0.000472] |
| H10 | B-strong exact, b5 | P-B3 | 0.001248 | 2.30e-12 | 2.99e-11 | [0.000957, 0.001546] |
| H11 | B-strong exact, b10 | B3-B1 | 0.000221 | 0.0735 | 0.1471 | [-0.000018, 0.000452] |
| H12 | B-strong exact, b10 | P-B3 | 0.000470 | 0.000117 | 0.000704 | [0.000235, 0.000704] |
| H13 | B-strong partial-high9, b5 | B3-B1 | -0.000802 | 0.00636 | 0.0254 | [-0.001398, -0.000214] |
| H14 | B-strong partial-high9, b5 | P-B3 | 0.001054 | 0.000298 | 0.00149 | [0.000541, 0.001598] |
| H15 | B-strong partial-high9, b10 | B3-B1 | -0.000012 | 0.9561 | 0.9561 | [-0.000507, 0.000436] |
| H16 | B-strong partial-high9, b10 | P-B3 | 0.000471 | 0.0177 | 0.0530 | [0.000077, 0.000881] |

At Holm-adjusted alpha 0.05, 13 contrasts pass and H11, H15, H16 do not. In H16 the unadjusted CI excludes zero, but the familywise-corrected p-value does not pass 0.05. All effects are small on the [-1,1] primary-outcome scale; statistical significance is not evidence of practically meaningful learning improvement. The positive P-B3 contrasts are conditional on the frozen simulator and do not establish Priority's optimality or real-student benefit.
