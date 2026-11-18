# Reviewer-style contribution assessment

## What is established

**Confirmatory (frozen H01-H16):** In the specified synthetic simulator, Graph-constrained B3 generally underperforms mastery-only B1 on the primary true-weak mastery-gain outcome at budget five, despite respecting the decision Graph. Its disadvantage shrinks at budget ten; H11 and H15 are not Holm-significant. Priority P improves the *incremental* P-B3 contrast at most tested cells, but H16 is not Holm-significant. There are 13/16 Holm passes, not a general winner. The frozen statistical unit is E80 or G20, not the learner count alone. Absolute effects are small and have no validated practical-importance threshold.

**Prespecified exploratory:** The frozen strength and mismatch interactions, including B-strong exact versus partial-high9, do not establish a stable nonzero incremental Graph/Priority effect under mismatch. Their descriptive intervals and full values remain in the original `11_EXPLORATORY_RESULTS.md` and `FROZEN_ANALYSIS_EVIDENCE.json`.

**Post-hoc exploratory:** The jointly paired budget interactions show B3-B1 becoming less negative and P-B3 becoming smaller when the action budget doubles. Direct P-B1 is negative in A0 and B-weak and positive in B-strong exact; its direction depends on transition assumptions. The trace evidence records the action schedule and Graph-parent readiness, but mechanism claims remain conditional. The 98-cell grid gives descriptive finite-setting consistency for P-B3, not a universal optimization theorem.

## Interpretation by research question

A. **Prerequisite-aware ordering:** It enforces decision-Graph order, which is an algorithmic property. It does not automatically improve simulated mastery gain; under no/weak prerequisite dependence, B3-B1 is negative. This is a useful negative result, not a failure to suppress.

B. **Priority beyond B3:** It changes order while retaining decision-Graph feasibility and is associated with positive incremental P-B3 effects across the frozen confirmatory cells. The effect is small, H16 is null under Holm, and P does not dominate B1 in all environments. It is a conditional decision rule, not a proven optimal policy.

C. **Limited budget:** Ranking matters most when only a subset of the estimated weak set can be studied. At b10, the same first-five prefixes are extended and policy concept-set overlap grows; the measured policy gaps contract. This supports a bounded-action interpretation rather than a general claim about unlimited practice.

D. **Environmental assumptions:** A0, weak versus strong prerequisite dependence, Graph mismatch, transfer, learning rate, response discrimination and heterogeneity alter magnitude and sometimes sign. The simulator's latent prerequisite readiness is constructed, not calibrated from real students.

E. **Unproven:** No real-student learning gain, durable retention, fairness, or deployment effect is established; the Graph's content validity remains pending expert review. The synthetic profile/Graph mechanism cannot by itself validate actual classroom prerequisite structure. No new KT algorithm is established by this experiment.

F. **Best positioning:** A transparent **conditional policy-evaluation and simulation-methodology study** with a reproducible hierarchical analysis, ablation of decision-Graph/Priority behavior, and explicit negative/heterogeneous results. An algorithmic implementation is part of the contribution, but claims of pedagogical superiority or broad algorithmic novelty would overstate the evidence.

## Reviewer-critical weaknesses

- The primary outcome is hidden latent mastery gain defined by the simulator, not an observed student outcome.
- The transition structure can favor or disfavor an ordering rule by design; its parameters are assumptions, not empirical estimates.
- Graph variants are controlled transformations of a locked, not expert-validated, 28-concept Graph; mismatch conclusions have a narrow domain.
- Many absolute policy differences are below 0.002 on a [-1, 1] outcome, with no prespecified educational significance threshold.
- H01-H16 were frozen, but the budget interactions, direct P-B1, and trace explanation in this package are post-hoc; unadjusted descriptive intervals must not be promoted to familywise claims.
- The E80/G20 upper-unit t approximation deserves clear disclosure, particularly where small p values might be mistaken for bootstrap-tail probabilities.

An editorially defensible manuscript should lead with the conditions and limits, disclose null/adverse cells, and reserve real-learner validation as future work.
