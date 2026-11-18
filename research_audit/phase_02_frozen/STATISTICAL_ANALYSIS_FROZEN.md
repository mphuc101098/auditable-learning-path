# Frozen statistical analysis

Status: `DESIGN_FROZEN / NOT_EXECUTED`. Authority: reviewed `source_snapshot/phase_02a_revision/04_REVISED_STATISTICAL_PLAN.md`, `CONFIRMATORY_REPORTING_POLICY.md` and `EXPLORATORY_INTERACTION_LEDGER.md`. This document indexes rather than revises them.

Primary `Y`: mean post-minus-pre hidden latent mastery over baseline true-weak concepts. Each policy contrast is paired within learner. For exact/A0, average eligible learner differences within each of 80 replications, then average replication means equally; t test has df 79. For mismatch, average learners within four replications, then those within each of 20 graph draws, then graph means equally; t test has df 19. Exact counterparts referenced across variants are never counted as new independent graphs.

| H | Environment | Budget | Contrast | Unit |
|---|---|---:|---|---|
| H01 | A0 | 5 | B3-B1 | E80 |
| H02 | A0 | 5 | P-B3 | E80 |
| H03 | A0 | 10 | B3-B1 | E80 |
| H04 | A0 | 10 | P-B3 | E80 |
| H05 | B-weak EXACT | 5 | B3-B1 | E80 |
| H06 | B-weak EXACT | 5 | P-B3 | E80 |
| H07 | B-weak EXACT | 10 | B3-B1 | E80 |
| H08 | B-weak EXACT | 10 | P-B3 | E80 |
| H09 | B-strong EXACT | 5 | B3-B1 | E80 |
| H10 | B-strong EXACT | 5 | P-B3 | E80 |
| H11 | B-strong EXACT | 10 | B3-B1 | E80 |
| H12 | B-strong EXACT | 10 | P-B3 | E80 |
| H13 | B-strong PARTIAL_HIGH9 | 5 | B3-B1 | G20 |
| H14 | B-strong PARTIAL_HIGH9 | 5 | P-B3 | G20 |
| H15 | B-strong PARTIAL_HIGH9 | 10 | B3-B1 | G20 |
| H16 | B-strong PARTIAL_HIGH9 | 10 | P-B3 | G20 |

All 16 raw two-sided p-values enter one Holm step-down family, alpha .05; deterministic H-ID order breaks equal p-values. Do not shrink the family if a row is `NOT_ESTIMABLE`; report incomplete closure. Archive raw p, Holm-adjusted q, signed effect, t statistic, df and denominators. Each H also gets 4,000-draw unadjusted descriptive 95% percentile clustered bootstrap interval and an individual two-sided Bonferroni t interval with error .05/16, nominal confidence 99.6875%; do not treat descriptive CI as familywise evidence. Bootstrap whole E80 replication vectors or G20 graph draws plus four nested replications, preserving pairing and both budgets. Store resampling indices.

Exploratory ledger: X-G-S, X-P-S, X-G-M and X-P-M at each budget; additionally the targeted strength-by-mismatch difference-of-differences for Graph and Priority. These receive signed effects, 4,000-draw descriptive hierarchical intervals and graph-level distributions, **no** confirmatory p-values. Every remaining scenario cell and ablation is fully reported without a confirmatory label. No pooled winner, selective rerun, practical-effect threshold or real-world causal claim is permitted.

Primary-output schema must preserve true/estimated weak-set counts, overlap, requested/actual action count, empty-path flag, primary availability reason, graph/replication/learner IDs, policy, state hashes, negative/zero/positive counts, all 98 cell statuses and per-variant effects. Failure ledger fields: stage, condition/graph/replication/row ID, cause, status, partial artifacts and reviewed disposition. A failed graph draw blocks outcome execution; a failed replication remains archived and makes the affected condition incomplete pending reviewed correction.
