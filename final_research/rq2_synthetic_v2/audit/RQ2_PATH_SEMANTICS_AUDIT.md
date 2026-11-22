# RQ2 Path Semantics Audit

## Audit Outcome

`VALID_BUT_METRIC_LABELS_MISLEADING`

The Step 07S paths are internally consistent with the implementation contract: each B1/B3/P path contains the complete `mastery < 0.50` weak set, has no non-weak insertion, and is bounded only by the 28-concept protocol maximum. The labels and aggregate treatment of empty target sets need clarification, but no learner state or path regeneration is required.

## Path Contract

- No fixed length, top-K, or `MAX_PATH_LENGTH=10` rule exists.
- The only limit is `MAX_CONCEPT_PATH_LENGTH = 28` in `rq2_methods.py`.
- With 0 weak concepts, all methods return an empty path.
- With 1-9, 10, or >10 weak concepts, all methods return every weak concept.
- B1 ranks by mastery; B3 and P reorder the same membership under hard topology; P adds Priority among eligible nodes.

## Empty-Set Semantics

- `SYN2-041` has no weak concepts, no root gaps, and empty B1/B3/P paths.
- Its minimum mastery is `0.521552107944`, so no fallback/default concept is inserted.
- A non-weak detour count of 0 is correct because the path is empty.
- Frozen weak/root coverage and per-path trace completeness use the vacuous `1.0` convention. The audit records them as `NOT_APPLICABLE` when the target or recommendation denominator is zero.

## More Than Ten Weak Concepts

There are `45` learners with more than 10 weak concepts. None is truncated: path length equals weak count, omitted weak count is zero, and all-weak coverage is 1 for every method. Learner-level evidence is in `WEAK_COVERAGE_AUDIT.csv`.

## Root-Gap Role

Root-gap detection adds 0 concepts, removes 0 concepts, and changes 0 orders. It annotates `423` already-weak concepts per method (`1269` path memberships across B1/B3/P). Root gaps are not passed into any path constructor and there is no top-K preselection stage.

## Membership And Ordering

All three methods have identical membership for `100/100` learners. Graph and Priority add/remove no concepts and change no path length. Their observed effect is ordering only.

## Graph Effect

- `ACTIVE_CONSTRAINT_CORRECTION`: `68` learners (68%).
- `TOPOLOGICAL_TIEBREAK_ONLY`: `19` learners (19%).
- `NO_GRAPH_EFFECT`: `13` learners (13%).

## Priority Effect

- B3 and P are exactly identical for `14` learners.
- Priority changes final order for `86` learners.
- Frozen traces record `380` topology overrides.
- Final B3/P orders differ on `2751` concept pairs in aggregate.
- Priority changes neither membership, length, nor structural compliance; no pedagogical-improvement claim is made.

## Metric Findings

- Non-weak detour recomputation exactly matches all `300` frozen learner-method rows; disagreement count `0`.
- Trace denominator is the actual `3000` recommendations and exactly matches `3000` trace records.
- `graph_justification_rate` is broad graph-scope metadata completeness, not applicability-conditioned graph-mediated justification coverage.
- Full-path root-gap coverage must not be confused with `RootGapCoverage@5`.

## Coverage Counts

| Method | All-weak full | All-weak partial | All-weak N/A | Root full | Root partial | Root N/A |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| B1 | 99 | 0 | 1 | 99 | 0 | 1 |
| B3 | 99 | 0 | 1 | 99 | 0 | 1 |
| P | 99 | 0 | 1 | 99 | 0 | 1 |

## Scientific Interpretation

The strongest safe claim is that the frozen synthetic learner states generate deterministic all-weak paths; hard graph logic removes active prerequisite-order violations in 68 profiles and changes deterministic order without an active measured violation in 19 more; Priority changes order among topologically eligible weak concepts in 86 profiles. These are controlled structural and algorithmic findings, not evidence of learning effectiveness or pedagogical superiority.
