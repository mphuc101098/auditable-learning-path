# Readiness-adjusted ranking: bounded development replay

Recorded before running the replay, 2026-11-12 (Asia/Bangkok). This is a **new, exploratory policy hypothesis**, not a change to the frozen Simulation V2 study, the completed positive-PDS experiment, H01–H16, the Graph or any manuscript.

## Hypothesis and policy

The original positive PDS term rewards a large estimated direct-parent deficit. In the frozen B-weak/B-strong simulator, an action's gain is multiplied by a power of its parents' hidden readiness. A separate, observable-only rank may therefore benefit from penalizing *estimated* parent deficit. This is a mechanism hypothesis, not a known result.

For every graph-eligible concept in the estimated weak set, define `R_beta(c) = (1 - M_c) - beta * PDS(c)` with beta in `{0, 0.175, 0.35, 0.525, 0.70}`. Select the highest score, then break exact ties by concept ID. Eligibility is the full weak-set transitive-ancestor rule. Do not insert non-weak ancestors. Beta zero must exactly reproduce G-M. The policy never sees latent learner state, environment Graph, future outcomes or the true weak set. It uses only pre-action estimated mastery and the decision Graph.

## Development data and objective

Replay only the existing PDS-extension **validation** split, seed 20261111, ten focused factor templates, 800 checkpoint identities, with complete verified archive and two verified backup versions. Do not read the earlier PDS held-out split or the frozen 98-cell outcome archive for candidate selection. Reconstruct the synthetic transitions from frozen primitives and saved validation inputs; verify beta-zero path and outcome against archived G-M at every learner. Preserve all positive, negative and missing results.

Use the same paired primary simulated-gain outcome and E80/G20 upper-unit hierarchy as the completed weight extension. Average ten cells equally. A beta is admissible only if its mean difference from G-M is nonnegative separately in A0, B-weak and B-strong. A *development-positive* candidate must additionally have strictly positive overall mean. This replay is exploratory and already uses a development dataset whose original policy outcomes were examined; no p-value or fresh held-out claim follows from it.

## Decision gate

Report all five beta values and every cell, even if no candidate is positive. If any positive beta passes the above rule, choose the highest overall mean (12-decimal tie: smaller beta) **before** requesting or running any new independent held-out synthetic cohort. That future cohort must use new seeds, write-once archive/checkpoints, two verified off-volume backups, fixed objective, one-shot analysis and an independent review. A held-out positive point estimate alone is not proof of pedagogical or real-student benefit; uncertainty and adverse family results must be reported. Do not iteratively reuse a held-out split to retune a failed candidate.

No manuscript change, public efficacy claim or frozen-source modification is authorized by this development replay.
