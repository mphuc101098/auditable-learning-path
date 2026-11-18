# CSEAL [9] benchmark feasibility and closest-method comparison

Assessment recorded 2026-11-12. Source: Liu et al., *Exploiting Cognitive Structure for Adaptive Learning*, KDD 2019, DOI 10.1145/3292500.3330922, https://arxiv.org/html/1905.12470v1 . This is a methodological feasibility audit, not a numerical benchmark.

| Element | CSEAL as described by its authors | Current study | Consequence |
| --- | --- | --- | --- |
| Knowledge state | Recurrent-network knowledge tracing updated along a learning session | Fixed BKT estimate from pre-action responses in the Web Development simulation | Different state estimator and update semantics. |
| Action space | Sequential learning-item recommendation conditioned on a target | Ordering of estimated-weak concepts, then a fixed five/ten-action prefix | Item-to-concept mapping and target choice would need a common contract. |
| Graph mechanism | Cognitive Navigation chooses candidate items near a central focus and target | Hard weak-ancestor eligibility among selected weak concepts | Neither mechanism is a reimplementation of the other. |
| Decision policy | Actor-critic trained from simulated reward | Deterministic B1/B3/P/G-M policies without reinforcement-learning training | A label-only or heuristic stand-in is not a CSEAL benchmark. |
| Environment and outcome | Authors train/evaluate with system simulators and session-level examination promotion | Frozen synthetic latent-transition outcome, fixed Graph variants and budgets | Fair comparison requires a shared environment, action budget, reward and held-out unit. |

The paper reports Junyi Academy logs and a prerequisite graph for its setting. That does **not** make its trained policy directly transferable to the 28-concept Web Development Graph or to the current frozen synthetic simulator. A direct comparison needs (a) an auditable CSEAL implementation and training recipe, (b) a specified common item/concept action mapping, target and reward, (c) an outcome-blind train/validation/test split with no held-out tuning, (d) the same learner coordinates, budgets and environment for both methods, and (e) computational and provenance logs. Any policy trained against the current simulator must be clearly identified as a new *adaptation*, not a reproduction of the paper's original result.

**Disposition:** `DIRECT_CSEAL_NUMERICAL_BENCHMARK_NOT_EXECUTED`. The current B1/B3/P/G-M evidence is a within-study baseline comparison, not a comparison to CSEAL. No unsupported numerical CSEAL result or claim of superiority should enter the manuscript. A defensible immediate response to the reviewer is a component-level method comparison and explicit benchmark limitation. If a direct benchmark is required for submission, it is a separate preregistered study requiring implementation validation and a training budget; it must not alter frozen H01-H16 or retrospectively relabel a baseline.
