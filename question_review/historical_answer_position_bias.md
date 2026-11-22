# Historical Answer-Position Bias Analysis

## Provenance Decision

The 100-student matrix does **not** correspond to question bank v2. Recomputed
scores have 0/100 mismatches with pack `1.0.0` and
100/100 mismatches with v2. The cohort is therefore labeled with its
actual pack version and is not retroactively relabeled as v2 or v3.

The matrix contains one row per learner and Q001-Q150 in fixed question position.
It has no per-response timestamps or Moodle event sequence. The sequence is a
**within-assessment response sequence**, suitable for post-assessment mastery
estimation, not evidence of longitudinal knowledge change.

## Descriptive Results

| Correct position | Questions | Times selected | Response accuracy | Mean item accuracy |
| --- | ---: | ---: | ---: | ---: |
| A | 34 | 3,610 | 57.00% | 57.00% |
| B | 38 | 3,754 | 57.39% | 57.39% |
| C | 35 | 3,684 | 58.43% | 58.43% |
| D | 43 | 3,952 | 57.77% | 57.77% |

Total learners: 100. Total responses: 15,000.

The cohort instrument's displayed correct positions are already relatively
balanced ({'A': 34, 'B': 38, 'C': 35, 'D': 43}), even though its
internal semantic correct key is `A` for every item. Selected-position counts
must be interpreted together with content and correct-position frequencies.

An item-level label-permutation test (fixed seed 20260824, 10,000
permutations) compared between-position variation in item accuracy. Statistic:
0.003865; exploratory p-value: 0.7976. This is descriptive evidence,
not a causal test of guessing behavior and not proof of psychometric validity.

## Threat to Validity Statement

Question bank v2 has a strongly imbalanced keyed-answer distribution, but the
available 100-student cohort was collected with a different, position-balanced
1.0.0 instrument. Consequently, v2 answer-position imbalance remains a potential
measurement threat for any data actually collected with v2; it must not be
attributed to this cohort. Candidate v3 balances stored positions and requires
delivery-time option shuffling for future collection.
