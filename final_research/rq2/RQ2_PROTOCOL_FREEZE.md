# RQ2 Final Protocol Freeze

Lane: `RQ2`
Protocol version: `rq2-2.0.0-verified-real`
Status: **FROZEN**
Protocol manifest SHA: `5f965f054090b4d73a20935c93aaca8e79c7ba8ba651c33cdb5f466b4ffa96d2`
Record date: `2026-08-31`

The canonical machine-readable source is
`final_research/rq2/rq2_protocol_manifest.json`. This document is the human
readable freeze record. Final RQ2 outcomes were not generated or inspected
during the freeze.

## Research Question

Does combining learner state with a concept prerequisite graph improve
learning-path quality and traceability relative to simpler baselines, and does
the Priority heuristic add measurable value beyond KT + Graph?

Primary comparisons are `B1 vs B3` for Graph contribution and `B3 vs P` for
Priority contribution. No other comparison belongs to the primary Holm family.

## Verified Real Cohort

- Public source label: `Partner Educational Center A`.
- Source system: `Moodle`.
- Quiz: `HISTORICAL-PACK-1`, version `1.0.0`.
- Provenance: `VERIFIED_REAL`.
- Raw learners: 52.
- Primary complete-case learners: 49.
- Historical responses: 7,350.
- Final scoring responses: 7,252.
- Excluded from the primary comparison: two in-progress and one abandoned
  attempt.
- Experimental and resampling unit: learner.
- Automated comparisons: paired within the same 49 learners.
- Raw release: `RESTRICTED`; identifiers are pseudonymous.

The cohort is authentic empirical substrate and real-domain applicability
evidence. It is not a novel dataset contribution, representative population
benchmark, or evidence of classroom effectiveness.

## Instrument And Graph

- Adjudicated instrument SHA-256:
  `708377c1b3fcd48b2c2296184b17f2fff772310ea621741007d7c6c8eb25b865`.
- Scoring items: 148 of 150.
- Excluded items: `Q017`, `Q026`.
- Adjudicated remaps: `Q005 -> C21`, `Q125 -> C25`.
- Usable-item-set SHA-256:
  `db7fb3558f2128e74c6414e91d195994af0efdf779d5e5bb43d8e4f0ac744338`.
- Graph SHA-256:
  `baa46bb6dd54ac09a28dd5ea82d4745da86167a8433969bcc6d53b3a371b7769`.
- Graph: 28 concepts, 29 hard prerequisite edges, 5 supports edges.
- DAG validation: PASS.
- Supports hard-logic isolation: PASS.

Only `prerequisite` edges may enter ancestry, closure, root-gap,
topological-order, violation, coverage, or PDS logic. Supports are descriptive
and never create hard constraints.

## Interaction Semantics

The fixed interpretation is:

```text
ordered post-assessment diagnostic response evidence
-> learner-state estimation
-> weak/root-gap inference
-> path generation
```

Ordering is event time, raw event number, question position, then item ID. One
attempt per learner cannot support claims about longitudinal progression,
forgetting, repeated learning, path-induced improvement, or intervention
effects.

## Learner-State Transformer

The deterministic transformer is
`research_plan/final_experiments/rq2_learner_state.py`, SHA-256
`4a1427f6b9c90145d36e90eb7c77db8117d4f7f799b8a399d389e67158a8060c`.

It binds:

```text
responses_rq2_scoring_148.csv
-> 49 learners
-> 28 concepts per learner
-> auditable ordered evidence
-> rq2_learner_states.json
```

The materialized learner-state SHA-256 is
`a65576b4e80f2929bf907f76f6f0827c4cf7794283d881847b523e8916b15d03`.
Repeated materialization produced the same hash. Missing concept evidence,
excluded items, wrong remaps, duplicate learner/item responses, or fingerprint
drift fail closed.

## Learner-State Definition

Estimator: fixed BKT, version `bkt-graph-v1`.

```text
P(L0) = 0.30
P(T)  = 0.09
P(G)  = 0.20
P(S)  = 0.10

gap:        mastery < 0.50
developing: 0.50 <= mastery < 0.80
strong:     mastery >= 0.80
```

This is the unique current EIS configuration and is frozen without consulting
final path outcomes. On this cohort it is a post-assessment state estimator,
not proof that BKT recovered true latent mastery.

## Weak And Root-Gap Rules

- Weak: state is `gap` or `developing`.
- Needs review: the `developing` subset.
- Strong: state is `strong`.
- Root gap: weak concept with no weak transitive hard prerequisite.
- Root-gap ancestry uses hard prerequisite edges only.
- B2 alone inserts full hard-prerequisite closure.
- B0, B1, B3, and P preserve the weak set and insert no non-weak concept.
- Strong prerequisites constrain order when present and are inserted only by
  B2 closure.

## Methods

- `B0 Random`: random permutation of the weak set using seeds `20260824`
  through `20260828`; average its five metric records per learner.
- `B1 Mastery-only`: ascending mastery, then ascending concept ID.
- `B2 Graph-only`: weak targets plus transitive hard-prerequisite closure in
  topological order, with concept-ID ties.
- `B3 KT + Graph`: weak set only in hard-topological order, with concept-ID
  ties.
- `P KT + Graph + Priority`: the B3 set and topology, but descending Priority
  among currently eligible concepts. Runtime name: `PROPOSED`.

## Priority Formula

```text
Priority(c) = (1 - M_c) + 0.35 * PDS(c)
```

`PDS(c)` is mean `1 - M_p` over direct hard prerequisites, or zero when there
are none. There is no normalization. Higher values come first only among
topologically eligible concepts. Exact ties use ascending concept ID. Hard
topology overrides Priority and supports are excluded.

## Path Rules

- Candidate sets follow the method definitions.
- Hard closure is B2-only.
- B2, B3, and P obey hard-topological order.
- Concepts are unique; duplicates are removed before ordering.
- Maximum concept path length is 28.
- `concept_path_length` means number of unique concepts.
- `instructional_action_count` is separate and must never be reported as path
  length.

## Metrics

Frozen metrics:

- `need_alignment_at_5`
- `expansion_ratio`
- `root_gap_coverage_at_5`
- `concept_path_length`
- `instructional_action_count`
- `prerequisite_concepts_added`
- `non_weak_path_percentage`
- `prerequisite_violation_rate`
- `prerequisite_evaluable_pairs`
- `prerequisite_required_pairs`
- `prerequisite_coverage`
- `traceability_coverage`

`NeedAlignment@5` is the priority-sensitive early-path metric. Metrics fixed by
construction, including zero violation under topological methods or complete
traceability under a valid trace contract, are structural invariant checks and
not evidence of educational effectiveness.

## Statistical Plan

- Paired unit: learner, N=49.
- Primary differences: first named method minus second named method.
- Primary family: only `B1 vs B3` and `B3 vs P`.
- Paired learner bootstrap: 1,000 repetitions, seed `20260824`.
- Confidence interval: percentile 95% CI of mean paired difference.
- Descriptive differences: mean and median.
- Confirmation: two-sided Wilcoxon signed-rank when at least 10 non-zero pairs.
- Effect size: rank-biserial correlation.
- Multiplicity: Holm within each metric across the two primary comparisons.
- Missing values: exclude NA/non-finite pairs metric-by-metric and report counts.
- No valid pairs: emit explicit `NA`, `nPairs=0`, and a reason.
- P versus B0/B2 remains secondary and outside the primary Holm family.

## Sensitivity Plan

Priority weights are `0`, `0.175`, `0.35`, `0.525`, and `0.70`; `0.35` is the
pre-specified reference. Track Spearman order stability, Jaccard@5,
Levenshtein-based path-order stability, concept path length, NeedAlignment@5,
and prerequisite coverage. Sensitivity is robustness analysis and cannot
select a post-hoc winning weight.

## Real-Cohort Case Studies

Freeze four descriptive cases. Select one learner nearest each weak-count
quartile target, with ascending SHA-256 of learner ID as the tie-break. The
selection may use frozen learner states and hard-graph root-gap counts but no
method outcome. Cases explain evidence to state to weak concept to root gap to
B1/B3/P path differences. They are descriptive, not inferential.

## Expert Path Review

- Cases: exactly 15, within the approved 12-20 range.
- Sampling: five seeded learners from each total-score third.
- Root-gap coverage: at least five cases when available, with same-stratum
  replacement by ascending hashed learner ID.
- Reviewers: two independent Web Development experts.
- Method labels: blinded and independently randomized.
- Fields: appropriateness, prerequisite ordering, personalization/weakness
  match, efficiency/path-length reasonableness, usefulness, overall rating,
  preferred path, and comment.
- Final expert package: not generated in Step 04.

Expert ratings support path/domain validity, not academic learning gain.

## Claim Boundary

Allowed only if supported by final evidence: authentic WebDev application,
learner-specific outputs, traceability, graph contribution, Priority
contribution, and expert-rated path quality.

Forbidden: novel benchmark-dataset claims, population representativeness, true
latent-mastery recovery, causal learning improvement, faster learning,
classroom effectiveness, and cross-domain generalization. Negative or null
findings must be retained without method tuning.

## Canonical Gate

The final gate reads `rq2_protocol_manifest.json` directly; no independently
editable `rq2_experiment_registry.json` is used. It validates all 19 bound
artifact fingerprints. Final execution additionally requires a separate
`STEP_05_AUTHORIZATION.json` bound to this protocol version and manifest SHA.
That authorization artifact does not exist at Step 04, so final execution
remains fail-closed without modifying this freeze.

## Frozen Runtime

- CPython: `3.12.10`
- NumPy: `2.4.6`
- SciPy: `1.18.0`
- Methods SHA-256:
  `7ff72861ba5f1d225bbcc3cb169c9cc1a2b460b41bcbe24af20a6d404dbb190b`
- Orchestrator SHA-256:
  `32271315f9078085949ce83e5345d7e87b36d6dd040467d001965407b6c35a21`
- Statistics SHA-256:
  `d1190fb3dc2dfe45174112ac282a1aa6df8b19d26d869faa5cfeabb063a112ef`
- Sensitivity SHA-256:
  `0f407ea59c4b6d93dcc46c09a64d75bf21a502efc4e7652daf7f148fbe93be43`
- Expert-review SHA-256:
  `645944944be1de74405a1dfd9e6e5c06986c5f2924196506a9f5f60b64315443`
- Protocol-gate SHA-256:
  `a8c2c6abf38b9da4e90deebae784828a433c424858a9b66f7722a3ec671e4c3b`

## Freeze Rules

No result-driven change is permitted to cohort, response evidence, graph,
mapping, exclusions, estimator, thresholds, weak/root rules, methods, formula,
weight, metrics, comparisons, seeds, statistics, sensitivity grid, case
selection, expert contract, or claim boundary. A necessary correction requires
a versioned amendment and contamination disclosure before final execution.

## Final Gate Status

```text
VERIFIED_REAL_COHORT_BINDING = PASS
INSTRUMENT_BINDING = PASS
GRAPH_BINDING = PASS
RESPONSE_TO_STATE_BINDING = PASS
RUNTIME_PROTOCOL_PARITY = PASS
CANONICAL_PROTOCOL_GATE = PASS
FINAL_RQ2_OUTCOMES_INSPECTED = NO
CONTAMINATION_RISK = NO
RQ2_PROTOCOL = FROZEN
READY_FOR_STEP_05_REVIEW = YES
FINAL_RQ2_EXECUTION_AUTHORIZED = NO
STEP_05_AUTHORIZED = NO
```
