# RQ2 Synthetic V2 Results

## Cohort Integrity

The frozen controlled synthetic cohort contains 100 profiles, 28 concepts, and 14,800 scoring interactions. These are synthetic algorithmic inputs, not real learners.

## Learner-State Summary

Weak concept counts: `{"maximum": 27, "mean": 10.0, "median": 9.0, "minimum": 0, "sample_sd": 7.075352009660443}`.

## Weak And Root-Gap Summary

Root-gap counts: `{"maximum": 8, "mean": 4.23, "median": 4.0, "minimum": 0, "sample_sd": 1.9480889366377772}`.

## B1 Structural Results

`{"mean_evidence_backing_rate": 1.0, "mean_path_length": 10.0, "mean_prerequisite_violation_count": 5.37, "mean_prerequisite_violation_rate": 0.36810206550091, "mean_root_gap_coverage": 1.0, "mean_trace_completeness": 1.0, "mean_weak_coverage": 1.0}`

## B3 Structural Results

`{"mean_evidence_backing_rate": 1.0, "mean_path_length": 10.0, "mean_prerequisite_violation_count": 0.0, "mean_prerequisite_violation_rate": 0.0, "mean_root_gap_coverage": 1.0, "mean_trace_completeness": 1.0, "mean_weak_coverage": 1.0}`

## P Structural Results

`{"mean_evidence_backing_rate": 1.0, "mean_path_length": 10.0, "mean_prerequisite_violation_count": 0.0, "mean_prerequisite_violation_rate": 0.0, "mean_root_gap_coverage": 1.0, "mean_trace_completeness": 1.0, "mean_weak_coverage": 1.0}`

## B1 vs B3

Exact paths were equal for 13 of 100 profiles; the B3 method changed order for 87. Hard-edge violations present in B1 were corrected in 68 profiles; other differences can reflect deterministic topological scheduling and concept-ID tie-breaking even when B1 had no active violation.

## B3 vs P

Exact paths were equal for 14 of 100 profiles; Priority changed order for 86.

## Method Distinguishability

All three paths were identical for 10 profiles. Mean B1/B3 order distance was 0.467357; mean B3/P order distance was 0.411062.

## Ten Frozen Detailed Cases

SYN2-041, SYN2-065, SYN2-005, SYN2-095, SYN2-031, SYN2-064, SYN2-083, SYN2-094, SYN2-057, SYN2-010

## Representative Trace Examples

Machine-auditable examples are stored in `path_traces.jsonl` and the selected-case JSON files. Each trace binds concept evidence, mastery, status, hard-edge scope, method ordering, and final position.

## Negative And Null Findings

Exact-equality counts are reported without method retuning. Path sets may remain identical because B1, B3, and P operate on the same frozen weak-concept set; their evaluated effect is ordering, not educational gain.

## Guaranteed By Design

B3 and P obey hard prerequisite ordering; supports are excluded; P uses lambda 0.35; every path has at most 28 concepts. These are structural compliance properties, not effectiveness evidence.

## Observed In Synthetic Profiles

Observed weak/root-gap distributions, exact path changes, order distances, and trace records apply only to the frozen simulated response profiles.

## Claim Boundary

These results do not establish authentic personalization, real-learner effectiveness, causal improvement, learning gain, longitudinal change, population superiority, or cross-domain generalization.
