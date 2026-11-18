# Synthetic V2 Detailed-Case Selection Policy

## Status

`FROZEN_BEFORE_PATH_GENERATION`

## Eligible Pool

All 100 successfully materialized synthetic v2 learner-state records are
eligible. Selection occurs after BKT state and hard-edge root-gap computation,
but before any B1, B3, or P path function is invoked.

## Permitted Pre-Path Features

For each learner, compute:

1. mean concept mastery;
2. population standard deviation of concept mastery;
3. weak concept count (`mastery < 0.50`);
4. root-gap count;
5. maximum hard-prerequisite ancestor depth among weak concepts;
6. gap breadth (`weak concept count / 28`).

No path, path length, violation, trace, expert, or method-quality field may be
read by the selector.

## Deterministic Diversity Rule

1. Standardize every permitted feature over the 100-learner pool using
   population mean and population standard deviation. A zero-variance feature
   contributes zero distance.
2. Select the learner with greatest Euclidean distance from the global
   standardized centroid (the zero vector).
3. Repeatedly select the remaining learner that maximizes its minimum
   Euclidean distance to any already selected learner.
4. Stop after exactly 10 learners.
5. Resolve every numerical tie by `learner_id` ascending.

This farthest-first traversal is a diversity policy, not an outcome-quality
ranking. Once written to `SELECTED_CASES_FREEZE.json`, the selected IDs cannot
be replaced because of path results.

