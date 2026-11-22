# Supplementary Baseline Results

Status: **EXECUTED_SUPPLEMENTARY**

These B0/B2 runs use the same 100 frozen synthetic-v2 learner states. They do
not replace or recompute canonical B1/B3/P and remain outside the primary
comparison family.

| Method | Records | Mean concept path length | Membership/expansion | Hard violations |
| --- | ---: | ---: | --- | ---: |
| B0 | 500 | 10.0000 | Same weak set for all five frozen seeds | N/A by frozen B0 contract |
| B2 | 100 | 15.8600 | 586 prerequisite insertions across learners | 0 |

B0 uses seeds `20260824, 20260825, 20260826, 20260827, 20260828`. B2 adds
full transitive hard-prerequisite closure and topologically orders by concept
ID; its maximum concept path length is 28 of 28.
Supports are excluded. These are structural results, not educational evidence.
