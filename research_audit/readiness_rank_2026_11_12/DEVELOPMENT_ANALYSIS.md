# Readiness-ranking development replay: completed, not selected

Recorded 2026-11-12 (Asia/Bangkok). This exploratory, read-only replay tests a distinct **negative PDS coefficient** policy on the prior PDS-extension *validation* split. It is not the frozen P policy, does not amend H01–H16, and must not be presented as an independent held-out or real-student result.

## Integrity and method

- The prospective design is `DEVELOPMENT_PROTOCOL.md`. The rule is `R_beta(c) = (1 - estimated mastery(c)) - beta * direct-parent deficit(c)`, with beta `{0, .175, .35, .525, .70}` and the same weak-set/transitive Graph eligibility and ID tie rule.
- The existing validation completion marker and both backup versions were verified before replay. All 800 checkpoint records were read and rehashed. The original source completion SHA-256 is `d4ee051a6aa4ee5c1ce074b51b9e494d0ed9d0c7cea5dd6b84e2e1c31abcdb3e`.
- Each of the ten focused cells had 1,511 eligible and 89 protocol-defined unavailable learner outcomes. The replay regenerated estimates, paths, disturbances and outcomes from saved pre-action inputs and frozen scientific functions. Beta zero reproduced archived G-M paths and outcomes at learner level; unequal primary availability and Graph violations were rejection conditions.
- Four inert policy tests passed. Code SHA-256: `159ba66efc1f1e568a6a7c6d5db473ed4caf0aa054e723a1c079362c9c5bb9a8`. Result SHA-256: `729411fcd1f747b089443670b8859176bafff1440e1165fcaba6ad38bae62e3d`.
- No earlier PDS held-out outcomes were read for candidate selection; no new research learners or experiment checkpoints were generated. No manuscript was changed.

## Paired primary simulated-gain difference from G-M

Ten cells have equal overall weight; E80/G20 upper-unit aggregation follows the archived design. The family means below are descriptive point estimates, not independent significance tests.

| Beta | A0 | B-weak | B-strong | Equal-ten-cell overall | Meets all-family nonnegative rule? |
| ---: | ---: | ---: | ---: | ---: | --- |
| 0 | 0 | 0 | 0 | 0 | Yes, but no improvement |
| 0.175 | -0.000105635 | +0.000094953 | +0.000629917 | +0.000268821 | No: A0 adverse |
| 0.35 | -0.000265786 | +0.000046837 | +0.000924201 | +0.000335258 | No: A0 adverse |
| 0.525 | -0.000400485 | -0.000017718 | +0.001073201 | +0.000342096 | No: A0 and B-weak adverse |
| 0.70 | -0.000457960 | -0.000045044 | +0.001143011 | +0.000347595 | No: A0 and B-weak adverse |

**Decision:** No positive beta satisfies the prespecified all-family safety rule. `selected_beta_for_future_independent_test` is `null`. The overall positive means must not be called a successful policy result because the A0 family is harmed by every positive beta. No fresh held-out run was started.

## Mechanistic implication and limits

The gain formula in B-weak/B-strong multiplies an action's gain by parental readiness, whereas A0 does not. Penalizing estimated parent deficit is therefore mechanistically plausible in B families; the observed signs are consistent with that mechanism but do not prove it outside this simulator. A0's negative values are not noise to discard. A separate read-only audit rehashed and compared the complete pre-action learner vectors across all **80 matched Graph/replication coordinates and all ten focused cells**. Each matched coordinate had the same 20 learner baselines, observations and learner parameters in every cell (`PREACTION_IDENTITY_AUDIT.json`: `all_focused_preaction_vectors_identical=true`). Inspection of the frozen sampler likewise shows its focused-core pre-action inputs are generated from coordinate and seed, not environment family. Thus a policy receiving only pre-action responses/mastery and the decision Graph cannot identify the hidden synthetic transition family from those inputs. Giving it the simulator's family label would define a scenario-informed/oracle policy, not a fair deployable baseline unless independently justified course-level strength information is supplied.

This replay reused a previously examined validation population, so it is development evidence only. It has no fresh held-out interval or independent statistical review. The strict goal of better mean gain with no adverse A0/B-weak/B-strong family **remains unachieved**. The next scientifically defensible route is to establish an observable, pre-decision measure of prerequisite strength or revise the policy objective through an explicit new owner decision, then predefine one independent evaluation. It would be invalid to cherry-pick B-strong, relabel the overall positive mean as success, or repeatedly retune on the same held-out set.

The owner subsequently reaffirmed the strict all-family rule. `STRICT_CRITERION_FEASIBILITY.md` records the resulting evidence gate and the independent inputs or separately justified universal policy needed before another evaluation. No objective change was made.
