# RQ2 Difficulty Usage Audit

Date: 2026-08-29

Decision: **DIFFICULTY_STATUS = NOT_USED_IN_FINAL_METHOD**

## Scope

This audit traces whether historical item difficulty enters the final RQ2
learner-state, path-generation, metric, or statistical-comparison pipeline.
It does not adjudicate whether individual items are intrinsically easy, medium,
or hard.

## Protocol Trace

The normative RQ2 protocol defines inputs as learner response evidence,
question-to-concept mapping, learner concept mastery/state, the frozen hard
prerequisite graph, and priority configuration. Item difficulty is not a final
method input.

- Weak concepts are selected from learner states `gap` or `developing`.
- Root gaps are weak concepts without a weak transitive prerequisite.
- B0 uses the weak set and random seeds.
- B1 uses the weak set and mastery.
- B2 uses the weak set and prerequisite closure.
- B3 uses the weak set and hard graph.
- Proposed uses the weak set, mastery, hard graph, and the fixed priority
  formula `Priority(c) = (1 - M_c) + 0.35 * PDS(c)`.
- Metrics use path membership/order, mastery, root gaps, hard graph relations,
  instructional action counts, and traceability evidence.

## Implementation Trace

| Surface | Difficulty consumed? | Evidence |
| --- | --- | --- |
| Learner input validation | No | `rq2_orchestrator._validate_learner` consumes learner ID, mastery, states, evidence, score, and mapping version. |
| Mastery input | No | RQ2 receives a concept-level mastery mapping; no item-difficulty field is accepted. |
| Weak-concept detection | No | `_validate_learner` selects `gap` and `developing` states. |
| Root-gap detection | No | `rq2_methods.root_gaps` uses weak concepts and hard graph ancestors. |
| Priority | No | `rq2_methods.priority_score` uses mastery and direct prerequisite deficiency only. |
| Baseline ordering | No | B0/B1/B2/B3 use weak concepts, mastery, seeds, and/or the hard graph. |
| Proposed path | No | `proposed_path` uses weak concepts, mastery, graph, and fixed weight `0.35`. |
| RQ2 metrics | No | `concept_path_metrics` uses path, weak/root sets, mastery, graph, actions, and traceability. |
| Paired statistics | No | `rq2_statistics.run_paired_comparisons` consumes emitted metric records. |
| Sensitivity | No | `rq2_sensitivity` varies only the priority weight over mastery/graph inputs. |

Repository search found `difficulty` in the administered instrument snapshot,
provenance reconstruction, review forms, and review workflow. No reference is
present in the final RQ2 method, baseline orchestrator, metrics, or comparison
implementation.

## Decision For The 81 Disagreements

- Do not send the 81 difficulty disagreements for individual human
  adjudication in the current gate.
- Preserve both reviewers' raw ratings and the pre-adjudication result.
- Report raw agreement `0.4600` and Cohen's kappa `0.1512` as descriptive
  evidence and a limitation of the instrument's difficulty labeling.
- Do not use either reviewer's difficulty labels to alter mastery, weak-concept
  detection, root gaps, Priority, path generation, metrics, or final statistics.
- Difficulty disagreement does not block historical-instrument freeze under the
  current final RQ2 method contract.

If a future protocol introduces difficulty-weighted mastery, adaptive item
selection, or difficulty-weighted Priority, that is a new method version and
requires a new protocol decision before execution. It must not retroactively
change this pre-adjudication decision.

DIFFICULTY_STATUS = NOT_USED_IN_FINAL_METHOD
