# Comparator contracts and fairness

Status: `DESIGN_ONLY / NOT_EXECUTED`.

All seven methods use the *same* estimated weak set `W={c:M_c<.50}` and select a permutation of exactly `W`, with unique concepts and maximum length 28. No policy sees true latent `z`, true-weak set `T`, future responses, `G_E`, another policy's path or reward. `G_D` contains only the 29 hard edges for ordering. Graph constraints apply only when **both endpoints are in `W`**; non-weak prerequisite concepts are not inserted as extra study actions. Missing weak-set ancestors are reported as coverage limitations, not silently taught. This matches the RQ2 B1/B3/P set contract in `research_plan/final_experiments/rq2_methods.py`.

| Policy | Eligible next action | Selection among eligible | Primary use |
|---|---|---|---|
| RANDOM | Every remaining `W` node | Uniform random permutation from its own prespecified RNG stream | Unconstrained stochastic benchmark |
| B1 | Every remaining `W` node | Lowest estimated `M_c`, then concept ID ascending | Mastery-only order |
| B3 | Graph-topologically eligible nodes (all weak-set ancestors already chosen) | Concept ID ascending | Deterministic structural baseline |
| P | Same graph eligibility | Highest `(1-M_c)+.35*PDS(c)`, then ID ascending | Proposed ranking |
| G-M | Same graph eligibility | Highest `1-M_c`, then ID ascending | Isolate PDS addition beyond need |
| G-R | Same graph eligibility | Uniform draw among eligible from policy-specific RNG | Graph-aware stochastic benchmark |
| G-PDS | Same graph eligibility | Highest `PDS(c)`, then ID ascending | Isolate PDS alone |

`PDS(c)` is the mean `1-M_p` over direct hard prerequisite parents of `c` in `G_D`; root PDS is zero. The score uses **all direct parents' estimates**, even if a parent is outside `W`, while topology is induced only on `W`. Exact double-precision scores are used; tie is exact numerical equality, then ID. This copies the implemented Priority definition, with fixed weight .35, not a tuned optimum. All graph policies recompute the eligible set after choosing each node but keep baseline `M` fixed; no post-study feedback reaches policy.

For budget `b=5` or `10`, each policy executes the first `min(b,|W|)` concepts of its complete permutation. `W` empty means an empty path and zero actions for **all** policies, including RANDOM. Concepts never repeat within the intervention; the experiment tests ordering rather than spaced repetition. No policy may fill unused capacity with non-weak content, remedial ancestor insertions, or an additional activity. Same action count and same rate/transition model hold for every paired policy. Budget exhaustion stops immediately; retain full path separately for structural diagnostics and executed prefix for gains. 

Prespecified ablations: B3-B1 (ordering constraint); P-B3 (overall ranking change within graph); P-G-M (added prerequisite-deficiency term with the same need component); P-G-PDS (need term beyond graph/PDS); B3-G-R (deterministic ID versus randomized eligible choice); B1-RANDOM (need ranking versus random). A comparison is meaningful only under the same condition, seed-derived learner and action cap. Path differences without positive latent-gain differences do not imply educational benefit. `NOT_EXECUTED`.
