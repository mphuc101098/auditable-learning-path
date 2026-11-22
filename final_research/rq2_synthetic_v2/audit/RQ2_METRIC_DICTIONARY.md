# RQ2 Metric Dictionary

Audit outcome: `VALID_BUT_METRIC_LABELS_MISLEADING`.

| Metric | Numerator | Denominator | Zero-denominator convention | Scope | Guaranteed by design | Scientific interpretation | Known limitation |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Path length | Unique recommended concepts | n/a | `0` for an empty path | learner x method | Path uniqueness and maximum 28 are enforced | Recommendation-set size | It is not instructional-action count; mean 10 is not fixed length |
| Prerequisite violation count/rate | Evaluable ancestor pairs in reverse order | Hard ancestor pairs whose endpoints both occur in the path | Rate `0` when no pair is evaluable | learner x method | B3/P zero by topological construction | Hard-order structural compliance | Missing prerequisites are not violations under this denominator |
| All-weak concept coverage | Weak concepts in path | All concepts with mastery `<0.50` | `NOT_APPLICABLE` when no weak concepts | learner x method | B1/B3/P full coverage by set contract | Whether all declared targets are retained | Frozen Step 07S stored `1.0` for empty targets, which is vacuous rather than substantive coverage |
| Root-gap coverage | Root gaps in full path | All root gaps | `NOT_APPLICABLE` when no root gaps | learner x method | Full under the current all-weak set contract | Whether detected root-gap targets occur anywhere in path | This is not `RootGapCoverage@5`; frozen Step 07S stored `1.0` for empty targets |
| Trace completeness | Trace records with state-trace ID, justification codes, and position | Actual recommendations, equal to the sum of path lengths | `NOT_APPLICABLE` for an empty path; aggregate denominator uses actual recommendations | learner x method and aggregate | Required fields are emitted by construction | Auditability of every generated recommendation | A value of 1 does not validate pedagogical quality |
| Learner-evidence backing | Recommendations with positive concept evidence count | Actual recommendations | `NOT_APPLICABLE` for an empty path | learner x method | Positive evidence is expected from the 148-item scoring contract | Every recommendation links to observed synthetic response evidence | Evidence is synthetic and does not establish true mastery |
| Graph justification coverage | Applicable graph-mediated recommendations with explicit hard-edge rationale | Recommendations for which graph rationale is applicable | `NOT_APPLICABLE` when none are graph-mediated | learner x graph-aware method | Not established by the frozen broad field-presence metric | Completeness of explicit graph reasoning where graph materially mediates order | Frozen `graph_justification_rate` checks `hard_graph_scope` on every B3/P trace, so its label is broader than the protocol meaning |
| Non-weak detour count/rate | Path concepts with mastery `>=0.50` | Count uses no denominator; rate uses actual path length | Count `0`; rate `NOT_APPLICABLE` for empty path | learner x method | Zero for B1/B3/P by the all-weak no-insertion contract | Efficiency check for non-target insertions | Does not measure omitted prerequisites or instructional detours outside the concept path |
| Normalized path-order distance | Discordant concept pairs | All unordered pairs in the shared path membership | `0` for fewer than two concepts | learner x method comparison | No | Magnitude of order difference on identical membership | It does not imply that one order is pedagogically better |

## Terminology Corrections

- Report `all-weak concept coverage`, not an unspecified coverage target.
- Report zero-target coverage as `NOT_APPLICABLE`, not substantive 100% coverage.
- Keep full-path root-gap coverage distinct from `RootGapCoverage@5`.
- Rename the frozen broad graph field-presence check to `graph-scope metadata completeness` unless applicability is recomputed.
