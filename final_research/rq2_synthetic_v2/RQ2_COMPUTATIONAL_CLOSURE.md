# RQ2 Computational Evidence Closure

Status: **PRELIMINARY CLOSED - COMPUTATIONAL LANE ONLY**

## Research Question

How does integrating estimated learner knowledge state with prerequisite
relations change the structure and traceability of generated learning paths
under controlled WebDev learner profiles compared with mastery-only
recommendations, and what incremental effect does the Priority mechanism
introduce?

## Evidence Scope

This closure uses frozen `CONTROLLED_SYNTHETIC_ALGORITHMIC_EVIDENCE`. The 100
profiles are deterministic simulations, not authentic learners. No experiment,
learner-state estimate, path, graph, or model was regenerated for this closure.

## Fixed Post-Assessment BKT Setup

```text
L0 = 0.30
T  = 0.09
G  = 0.20
S  = 0.10

weak       < 0.50
developing = 0.50 to <0.80
strong     >= 0.80
```

These are post-assessment concept-state estimates. They are not longitudinal
learning change and are not ground-truth latent mastery.

## Methods

- **B1:** mastery-only ordering of every concept with mastery below 0.50.
- **B3:** the same weak-concept membership ordered under the frozen 29-edge hard prerequisite DAG.
- **P:** the same weak-concept membership and hard constraints, with Priority used among topologically eligible concepts.

The five `supports` edges are descriptive and never act as hard constraints.

## Observed Synthetic Result

| Finding | Frozen result |
| --- | ---: |
| Controlled synthetic profiles | 100 |
| Concept states per profile | 28 |
| Scoring interactions | 14,800 |
| Mean weak concepts | 10.00 |
| Mean root gaps | 4.23 |
| Mean B1 prerequisite violations | 5.37 |
| Mean B3 prerequisite violations | 0.00 |
| Mean P prerequisite violations | 0.00 |
| B1 to B3 active corrections | 68/100 |
| B1 to B3 topological/tie-break-only changes | 19/100 |
| B1 equals B3 | 13/100 |
| B3 to P order changed | 86/100 |
| B3 equals P | 14/100 |
| B1/B3/P membership equal: 100/100 | Confirmed |

Coverage is substantively complete for 99 profiles. `SYN2-041` has zero weak
and root-gap targets, so its coverage is N/A and all three paths are empty.

## Guaranteed By Design

- B1, B3, and P return every and only concept with mastery below 0.50.
- B3 and P enforce hard prerequisite order and exclude support edges from hard logic.
- P preserves B3 membership and hard structural compliance.
- Every path is bounded by the 28-concept catalog.
- Every emitted recommendation has a machine-readable evidence trace.

These are algorithmic contracts, not empirical learning-effect findings.

## Traceability Chain

```text
response evidence
-> concept mapping
-> concept state
-> weak concept
-> graph/prerequisite evidence where applicable
-> ordering rule
-> final path position
```

## Negative And Null Findings

- Graph did not change path membership.
- Priority did not change path membership.
- Priority did not improve structural compliance beyond B3.
- Root-gap detection did not add, remove, or reorder concepts in this lane.
- Some profiles had no Graph effect or no Priority effect.
- Pedagogical superiority has not been established.
- Educational effectiveness and learning gain were not evaluated.

## Allowed Claims

1. The frozen framework transforms learner-state estimates into deterministic,
   fully traceable WebDev concept-order recommendations.
2. Hard prerequisite constraints remove active prerequisite-order violations
   relative to mastery-only ordering in controlled synthetic profiles.
3. The Priority term changes ordering among topologically eligible weak
   concepts for many controlled profiles.
4. The decision process is machine-traceable.

## Forbidden Claims

The current evidence does not support better student learning, learning-gain
improvement, real-world effectiveness, causal benefit, population superiority,
authentic learner personalization, cross-domain generalization, or
expert-confirmed pedagogical superiority.

## Closure Decision

The current RQ2 computational evidence lane is preliminarily closed. RQ2 is not
fully closed. Formal expert path-quality evidence and authentic learner
illustrative cases remain supervisor-controlled future branches.
