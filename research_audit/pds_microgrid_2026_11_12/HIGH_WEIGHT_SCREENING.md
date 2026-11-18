# High-PDS descriptive screening from frozen Simulation V2

This note is read-only screening of **already frozen** Simulation V2 output. It does not evaluate a new alpha, run a new learner, inspect the PDS extension held-out cohort, or authorize another coefficient search. G-PDS ranks by PDS alone; it is a qualitative PDS-dominant comparator, **not** mathematically identical to every large finite alpha because ties can use different rules.

The source is `research_audit/simulation_v2_final/DESCRIPTIVE_98_CELL_POLICY_SUMMARY.csv`, SHA256 `48172013c5602a949ba040ad2c0ffc862b25d2d58565d73dda1e1b52bb2b8f3e`, exactly matching its frozen reproducibility manifest. Each cell has matching available-primary denominators for G-PDS and G-M. The contrast below subtracts their reported available-primary means within the same cell; this is descriptive and is not a new inferential test.

| Scope | Cells negative for G-PDS minus G-M | Equal-cell mean contrast |
| --- | ---: | ---: |
| All frozen Simulation V2 conditions | 98/98 | -0.0015602790 |
| Ten focused conditions | 10/10 | -0.0015988727 |
| Focused A0 | 2/2 | -0.0011650257 |
| Focused B-weak | 4/4 | -0.0013630243 |
| Focused B-strong | 4/4 | -0.0020516447 |

This reinforces the previous negative validation-only results at alpha 0.0001 through 0.70, but it cannot prove that every untested finite coefficient is inferior. Since the existing validation cohort has already been searched repeatedly, selecting a favorable narrow interval from it would be exploratory and prone to selection bias. Under the owner's unchanged requirements (original nonnegative PDS weight, strict nonnegative family means and positive overall improvement), no candidate is presently justified for a new held-out confirmation. The original result and all unfavorable comparisons are retained.
