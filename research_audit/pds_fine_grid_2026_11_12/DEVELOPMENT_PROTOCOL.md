# Fine-grid positive PDS coefficient: development-only replay

Recorded 2026-11-12 before this replay. The owner retained the strict original objective and requested **PDS weight changes only**, not a new policy. This branch preserves the frozen Graph, weak-set eligibility, baseline, BKT, PDS definition, ranking equation, simulation transitions and all prior outcomes.

## Candidate family

Use the original `Priority(c) = (1 - estimated mastery(c)) + alpha * PDS(c)` with nonnegative alpha. The fixed development grid is `{0, 0.025, 0.050, 0.075, 0.100, 0.125, 0.150}`. These are mechanically spaced values below the previously tested 0.175; no value is added after examining this replay. Alpha zero must reproduce G-M exactly. No hidden latent state, environment Graph, environment-family label or future outcome is visible to the policy.

## Development data and selection

Replay only the previously completed and checksum-verified PDS **validation** archive, not its held-out split. Preserve each of ten focused factor templates, the 800 checkpoint identities, 20 paired learners/checkpoint and E80/G20 upper-unit hierarchy. For each alpha, calculate P(alpha)-G-M primary simulated gain; weight ten cells equally. A candidate is admissible only if the mean in each of A0, B-weak and B-strong is nonnegative. A *better* candidate must additionally have strictly positive overall mean. Among better candidates select the highest overall mean, with 12-decimal ties favoring smaller alpha. Preserve all negative and null results.

This is a second development search on a previously examined validation population. It is exploratory, not independent confirmation. If no positive alpha meets the rule, select none and stop without opening any held-out cohort. If one passes, freeze the exact coefficient and source before one newly seeded validation and one untouched held-out evaluation, both with write-once archives and verified backups. Do not rerun seeds until favorable or revise the frozen 98-cell/H01–H16 program. No manuscript or real-student effectiveness claim follows from this replay alone.
