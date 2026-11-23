# Noise-pairing sensitivity: protocol (approved by the owner on 23 November 2026 before any variant was run; unchanged since)

## Question
In the reported simulator, the transition disturbance of an action is drawn from a stream keyed by
(graph draw, replication, learner, **step**, studied concept, affected concept). Two policies receive the
same disturbance only when they study the same concept at the same step. A reviewer asks whether the
policy comparisons depend on this choice. This analysis replaces the key by keys that do not depend on
the concept's position in the path and asks whether the reported conclusions change.

## Variants (only the disturbance key changes)
- **ORIGINAL**: the reported key. Rerun only as the anchor; it must reproduce the recorded results
  (validation below).
- **CONCEPT** (main variant): key (graph draw, replication, learner, studied concept, affected concept,
  k), where k is how many times this policy has already studied that concept in the path (always 0 in
  the frozen paths, which contain each concept once). Every policy that studies a concept receives the
  same disturbance for it, whatever its position.
- **INDEPENDENT**: CONCEPT key plus the policy name. No two policies share a disturbance (no common
  random numbers for the transition noise).

Everything else is the frozen design: 98 conditions, 20 graph draws x 4 replications x 20 learners,
seven policies, budgets, noise SD, transition families, graph variants, estimator, weak threshold,
primary outcome, missing-data rule, and the frozen H01-H16 analysis (`simulation_v2/statistics.py`,
4,000 bootstrap draws, Holm across H01-H16).

## Seed
Master seed 20261014, the seed of the reported run, for all three variants. Learners, observations,
paths and environment graphs are drawn from streams that do not involve the disturbance key, so they are
identical to the reported run; any difference is caused by the disturbance key alone. No parameter is
tuned and no variant is chosen after seeing results; all variants are reported.

## Outputs, all prespecified
For CONCEPT and INDEPENDENT, each compared with the reported run:
1. H01-H16: effect, 95% bootstrap interval, Holm p; sign and Holm decision at 0.05.
2. The four exploratory classes (Table 10): effect.
3. All 98 conditions: P - G-M, P - B3, B3 - B1 and G-M - B1 descriptive differences; number of
   conditions with P - G-M < 0 (reported: 97 of 98); number of conditions whose sign changes for each
   contrast.
4. Share of disturbance draws shared by P and G-M under each key (diagnostic).

## Decision rule, fixed before the run
The reported conclusions are called robust to noise pairing for a variant if (a) every H01-H16 keeps its
sign and its Holm decision, and (b) P - G-M is negative in at least 95 of 98 conditions. Any departure is
reported as found and the manuscript text that depends on it is revised; no result is withheld.

## Expectation, written before the run
The disturbance SD is 0.01 per event and each condition averages about 1,500 learners, so point estimates
should move little; interval widths may change because common random numbers no longer cancel. This
expectation is not a result.

## Validation before production
ORIGINAL must reproduce the recorded per-condition policy means (`DESCRIPTIVE_98_CELL_POLICY_SUMMARY.csv`)
and H01-H16 (`FROZEN_ANALYSIS_EVIDENCE.json`) within 1e-12 (relative). This is checked by
`reproduce_main_results.py --cells all` and by a unit test showing that the new runner with the ORIGINAL
key gives the same outcome rows as the frozen `prepare_supplied_vectors`.

## Compute
CPU only, no paid service. Measured on the author's machine: one condition takes about 86 s on one core,
and the 98-condition reproduction on 5 worker processes ran at about 33 s per condition. Two new variants
x 98 conditions: about 2 hours wall time (estimate from those measurements). Results go to this folder; recorded results elsewhere are not modified.
