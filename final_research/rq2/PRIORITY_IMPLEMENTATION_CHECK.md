# RQ2 Priority Implementation Check

Status: **PASS FOR DRY-RUN; SUBJECT TO RQ2 FREEZE**

## Formula

For concept `c`:

`Priority(c) = (1 - M_c) + 0.35 * PDS(c)`

- `M_c`: learner mastery for concept `c`, constrained to `[0,1]`.
- `PDS(c)`: mean of `1 - M_p` over direct hard prerequisites `p` of `c`,
  or `0` when no direct hard prerequisite exists.
- Range: `[0,1.35]`.
- Normalization: none.
- Weight: `0.35`.
- Direction: larger values are considered earlier when topology permits.
- Tie-break: ascending concept ID.
- `supports` edges are excluded.

## Ordering Contract

Priority may choose only among topologically eligible concepts. Hard
prerequisite ordering, including transitive ordering when an intermediate
concept is not weak, takes precedence over Priority. The Proposed path uses the
same weak concept set and no-insertion policy as B3.

## Automated Evidence

`test_rq2_methods.py` verifies:

- the exact numerical formula;
- parity with `edtech-intelligence/pipeline/eis_core.py` output;
- topology taking precedence over a higher descendant score;
- transitive ordering with a non-weak intermediate concept;
- supports exclusion;
- deterministic concept-ID tie behavior through the common topological sorter.

Bound implementation fingerprints at check time:

- RQ2 methods SHA-256:
  `7ff72861ba5f1d225bbcc3cb169c9cc1a2b460b41bcbe24af20a6d404dbb190b`
- RQ2 method tests SHA-256:
  `2a928653a6c50433c4dfd9ea751095cf95f30257bdd5bacb33b8f3f288bece78`
- EIS runtime SHA-256:
  `e522ed4c9cea6e0ab406dea1e6501978f9eaa963b2082b610b136339c80786d3`

These fingerprints must be recalculated and bound into
`RQ2_PROTOCOL_FREEZE.md` before final execution. A mismatch is a break
condition, not permission to inspect final results and tune the formula.
