# Regression and integrity report

Command: `python -m unittest discover -s simulation_v2/tests -q`. Result: **28 passed, 0 failed** on manually constructed Graphs, fixed fixture seeds and toy outcome tables. `python -m compileall -q simulation_v2`: PASS. The ancestor-chain fixture was observed failing on old code before the GV-01 fix; no expected result was weakened to make it pass.

New coverage: transitive weak-set ancestor with non-weak intermediary; every Graph-aware policy over all four-node weak subsets; frozen H cell ID/factor rejection including sensitivity impostor and duplicated row; full upper+nested bootstrap replay; shared plans across budgets, policy contrasts and confirmatory/exploratory calls; cross-budget learner-key mismatch rejection; exact RNG-domain match and deterministic child-seed vectors.

Integrity: 39 frozen Gate F hash entries revalidated with zero mismatch; original Graph SHA unchanged. Only fixture data was used; study execution guard was not relaxed. Ruff remains unavailable in this environment and was not installed. The independent audit Markdown itself was not in the supplied source ZIP or located workspace; the explicit GV-01–GV-06 request was used for remediation.

## Targeted GV-07/GV-08 rerun

The 28-test result above is the preserved pre-targeted-remediation result. The current command `python -m unittest discover -s simulation_v2/tests -q` passes **32 tests, 0 failures** (28 existing plus four targeted regressions). `python -m compileall -q simulation_v2` passes. These are manually constructed toy rows only.

Before correction, the GV-07 toy fixture with one valid learner and one `true_weak_count=1` learner whose paired primaries were both missing returned only the valid learner's difference; the invalid learner was silently excluded. The GV-08 toy fixture accepted `primary=1.2` and returned a difference greater than 1. The new tests failed against that original behavior before the code change; both fixtures are now rejected with `ContractError`.

Current tests also accept valid `true_weak_count=0` missingness only with `EMPTY_BASELINE_TRUE_WEAK_SET`, reject asymmetric missingness, accept boundary primaries `-1` and `1`, reject out-of-range/nonfinite/non-numeric primaries, reject invalid counters and no-action nonzero outcomes, and reject malformed nonpaired policy rows before confirmatory analysis. No actual Simulation V2 outcomes, research graph variants, learners, p-values or confidence intervals were generated.
