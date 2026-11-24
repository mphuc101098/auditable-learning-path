# Noise-pairing sensitivity: findings (run 23 November 2026)

Protocol: `PROTOCOL.md`, approved before the run. Raw output: `results/RESULTS.json`,
`results/CONDITION_CONTRASTS.csv`. Command: `python -B -m research_audit.revision_noise_pairing_2026_11_23.runner run`
(2,611 s wall time, 5 worker processes, CPU only).

Validation deviation from the protocol text: the ORIGINAL key was checked by `runner.py validate`
(conditions V2-001 and V2-033, 11,200 outcome rows each, identical to the frozen producer) and by
`reproduce_main_results.py --cells all`; no separate unit test file was added.

## Prespecified decision rule: not met by either variant

| | CONCEPT key | INDEPENDENT key |
|---|---|---|
| H01-H16 with same sign and Holm decision | 14 of 16 | 15 of 16 |
| Changed | H11: +0.000221 (p = 0.147) to +0.000390 (p < 0.001), now passes; H15: -0.000012 to +0.000158, both p > 0.39 | H13: -0.000802 (p = 0.025) to -0.000680 (p = 0.067), no longer passes |
| P - G-M negative (reported 97 of 98) | 98 of 98 | 91 of 98 (37 of 38 core) |
| P - B3 negative (reported 0 of 98) | 0 | 0 |
| B3 - B1 negative (reported 88 of 98) | 83 | 89 |
| G-M - B1 negative (reported 29 of 98) | 29 (2 sign changes) | 51 (22 sign changes) |
| Share of P draws also used by G-M | 86.3% | 0% (reported key: 52.8%) |

## What holds and what does not
- All eight P - B3 confirmatory contrasts keep a positive estimate under both keys; no per-condition
  P - B3 difference is negative.
- The B3 - B1 contrasts that were negative and passed Holm in A0 and weak dependence (H01, H03, H05,
  H07) and under strong dependence at five actions with the exact graph (H09) keep sign and decision
  under both keys.
- Every per-condition P - G-M or B3 - B1 difference that changed sign had an absolute reported value
  below 0.00013. Median absolute shift of a per-condition difference: 0.00004-0.00013 (CONCEPT),
  0.00009-0.00021 (INDEPENDENT); the largest is 0.00056 (G-M - B1, INDEPENDENT).
- Mean G-M - B1 over the 98 conditions moves from +0.00035 to +0.00013 under the INDEPENDENT key. All
  98 conditions reuse the same disturbance draws (the key does not include the condition), so shifts
  are correlated across conditions and condition counts are not independent replications.
- Table 10 cells keep their sign except A0 / 10 actions P - G-M (-0.000030 to +0.000045, INDEPENDENT).
- The twelve exploratory effects change by less than 0.000004.

Interpretation: comparisons with differences well above about 0.0002 keep their direction. Smaller
per-condition differences, the Holm decisions for H11 and H13, and the sign of H15 depend on how the
transition noise is paired across policies.
