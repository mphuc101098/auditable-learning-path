# Step12N Verification

## Test-First Record

The eight reporting-unit tests were written before the closure generator.
Their first run failed with ImportError because `rq1_llm_paper_closure.py` did
not yet exist. After implementation, 8/8 tests passed. The final regression
run also includes the 62 Step12M-C/D/E source, transport, parser, safety and
continuation tests. Test fixtures do not perform external inference.

## Offline and Numerical Checks

- New LLM calls: 0. The closure generator replaces socket connection methods
  with a fail-closed guard before reading data or creating outputs.
- Immutable source verification: 20,025 Step12M-C hashes and 20 Step12M-E
  artifact hashes matched their frozen manifests.
- Before/after snapshot: 24,474 source files unchanged.
- Point metrics: recomputed from the exact saved paired predictions and matched
  the frozen tables within 1e-12.
- Bootstrap: not rerun. Difference, interval, finite replicate, seed, learner
  resampling unit and family fields were checked against frozen outputs.
- Primary Holm values: recalculated from the five frozen raw p-values and matched.
- P-value display: unit-tested raw finite-grid bound <0.002* and conservative
  five-test Holm bound <0.010*. Numeric source zeros remain unchanged.
- Operational counts: 5,000 first-shot cases per model; 2,136 Gemini recovery
  dispatches; 2,066 valid recoveries; 70 terminal failures; 4,630 final valid.
- Token fields: non-negative integers where present; missing counts disclosed.
- Cost: not computed because complete billing metadata and verified tariff are absent.
- Estimand: 604 represented learners, 21 zero-eligible learners.
- Primary/supplementary status and provider identity caveat are explicit.

## Figure Check

`RQ1_LLM_PAIRED_METRIC_DIFFERENCES.png` was inspected at 2,430 x 1,800 pixels.
It is nonblank and readable. It has five metric rows and two labeled panels,
uses different colors and markers, plots a zero reference, shows point estimates
and 95% intervals, and states that the panels use different rows. No labels
overlap. Each metric row deliberately uses its own x-scale to preserve detail.
The caption says the intervals are not multiplicity-adjusted and Gemini is
post-hoc with transport-related selection.

## Security and Scope

No credential is read by the generator. No provider runner or SDK is imported.
No raw learner interaction sequence is copied into the paper-ready package.
The outputs contain aggregates, claims, source paths and SHA fingerprints only.
Source artifacts were not edited. Step13 was not executed.

Status: PASS / HUMAN VERIFY REQUIRED.

## Final Regression

- Unit/regression tests: 70/70 passed in 0.760 seconds.
- Python compile check: PASS for generator and reporting tests.
- Predictive CSV: 10 rows, panels A/B, five required metrics per panel.
- Operational CSV: 3 phase rows.
- Template scan: zero unresolved `{{...}}` placeholders.
- Literal secret-marker scan initially returned four lines because `sk-` is
  embedded in ordinary words such as `task-specific`; manual inspection found
  no key value, Authorization header or Bearer credential. The generator does
  not read environment credentials and its output files contain no raw payloads.
- Figure: 2,430 x 1,800, 187,175 bytes; visual inspection PASS.
- Active model/inference process: none.
