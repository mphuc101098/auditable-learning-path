# Required implementation checks before any V2 outcome run

Status: `TEST_DESIGN_ONLY / NOT_EXECUTED`. The following checks are acceptance criteria for a future independently reviewed implementation, not claims that code or tests already exist.

| ID | Check / failure criterion |
|---|---|
| V01 | Latent initialization and transition have no import/data dependency on BKT posterior, policy name, `PDS` or Priority score. Static interface and perturbation tests: alter BKT config/score while holding latent draws and chosen action fixed; transition output must not change. |
| V02 | Every policy gets bitwise-identical pre-state, responses, estimates and weak set within a paired learner. Assert after independent cloning, not by object identity alone. |
| V03 | Each policy executes exactly `min(b,|W|)` unique actions. No extra prerequisite lesson, repeat, adaptive bonus or silent budget fill. |
| V04 | Policy interface rejects `z`, `T`, future outcomes and `G_E`; no pretarget observation depends on post-state. Canary hidden-future changes leave path unchanged. |
| V05 | Exact/missing/extra/reverse/partial graph operations reach required integer counts, preserve 28 nodes, no duplicate/self-loop, remain DAG and serialize operation log/hash. An impossible requested transform fails closed. |
| V06 | A0 transition is invariant to every change in `G_E`; B changes with a parent-readiness fixture; C updates a direct child and no unrelated node. A0 is a real negative control, not `gamma=0` with graph still used elsewhere. |
| V07 | Re-running a hand-constructed fixture with identical seed/config produces identical row hashes; changing one RNG domain leaves unrelated streams unchanged. V2 does not need to run for this design-phase check. |
| V08 | All `z` and `M` finite in `[0,1]`; no NaN hides in reported means. Clipping is explicit; logit input remains interior for generated baseline values. |
| V09 | Empty `W`, empty `T`, one weak concept, missing ancestor, multiple eligible nodes, exact ties, path length 28, five and ten action caps have defined outputs. `T` empty is missing primary only; `W` empty yields zero actions for all. |
| V10 | P, G-M, G-PDS and B3 share the identical eligible set at each step. Fixture with equal need but unequal PDS distinguishes P from G-M; fixture with PDS equal distinguishes need effect. |
| V11 | Replication is the inferential unit: a duplicated learner row within a replication must not double cluster count or shrink CI as if independent. Budget and graph contrasts jointly resample the same replication IDs. |
| V12 | Unfavorable/zero cells, negative paired effects, transport-independent failures and undefined outcomes remain in complete condition manifest; a deliberate sign-reversing fixture must be reportable without filtering. |
| V13 | Against `G_D`, every graph-constrained full path and prefix has zero evaluable hard-order violations; against mismatched `G_E`, violations may be nonzero and are reported separately. Missing prerequisites have coverage counts. |
| V14 | Paired outcomes can be recomputed independently from preserved `z_pre`, `z_post`, `T`, executed path and graph hashes; manifests bind source/config/script before execution and raw outputs afterward. |

Falsification cases include: (a) A0 may make B3 worse than B1; (b) a reversed/extra-edge environment may make P worse than simpler ordering; (c) P and G-M can be equal when PDS is equal; (d) under C, off-target transfer may change the policy ranking. These are *possible fixture expectations*, not desired findings. Do not modify the simulator when a real V2 cell disfavors P. Any failed structural/independence check blocks the outcome run until a reviewed new hash is frozen. `NOT_EXECUTED`.
