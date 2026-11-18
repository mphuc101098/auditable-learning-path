# GV-04: joint paired resampling

Confirmatory H01-H16 now reuse one E80 plan and one G20 plan under domain-separated keys `(paired,E80)` and `(paired,G20)`. Both budgets, policy contrasts and relevant settings share the corresponding upper/nested indices. Exploratory analyses use the same keys, so a call with the same analysis stream and matched upper IDs recreates the same plans. Plans carry ordered upper-unit IDs and reject a different order or size.

Before any H or exploratory contrast is aggregated, eligible learner key sets `(graph, replication, learner)` must match across the relevant conditions and budgets. Pairwise differences and differences-of-differences are computed at learner level **before** hierarchical aggregation. E80 then resamples whole replication units; G20 resamples graph draws and nested replications while retaining the associated learner vectors. No reused exact control is counted as an independent Graph draw.

Fixtures verify H01/H03 and H13/H15 plan object identity, confirmatory/exploratory plan equivalence, cross-budget learner-misalignment rejection, and four nested replication selections. The H01-H16 ledger, single Holm family and exploratory definitions are unchanged.
