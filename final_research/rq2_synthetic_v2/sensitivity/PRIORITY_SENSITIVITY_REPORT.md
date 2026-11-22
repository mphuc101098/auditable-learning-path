# Priority Sensitivity Report

Status: **PASS - SUPPLEMENTARY DESCRIPTIVE ANALYSIS**

Only lambda changed. Learner states, weak membership, graph, PDS, hard topology and tie-break semantics remained fixed. Canonical lambda remained `0.35`; post-hoc retuning was not performed.

> Step10C synthetic-v2 grid: `{0.00, 0.20, 0.35, 0.50, 0.70}`.
> The older verified-real lane used `{0.00, 0.175, 0.35, 0.525, 0.70}` and remains unchanged.

| Lambda | Paths changed | Mean order distance | Median order distance | Membership changes | Length changes | Hard-violation changes |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0.00 | 66/100 (66.0%) | 0.1315 | 0.0956 | 0 | 0 | 0 |
| 0.20 | 37/100 (37.0%) | 0.0293 | 0.0000 | 0 | 0 | 0 |
| 0.35 | 0/100 (0.0%) | 0.0000 | 0.0000 | 0 | 0 | 0 |
| 0.50 | 31/100 (31.0%) | 0.0205 | 0.0000 | 0 | 0 | 0 |
| 0.70 | 48/100 (48.0%) | 0.0405 | 0.0000 | 0 | 0 | 0 |

Sensitivity is descriptive. Membership, length and hard compliance are integrity invariants. No lambda is selected from these results, and no educational-effect claim is made.
