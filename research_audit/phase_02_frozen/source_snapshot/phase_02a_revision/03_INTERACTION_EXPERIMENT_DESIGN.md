# Targeted dependency-strength x graph-mismatch experiment

Status: `DESIGN_ONLY / NOT_EXECUTED`.

## Focused conditions nested in the fixed design

Use the same unmodified decision graph `G_D` throughout. The **10 focused scenario-budget cells** are: A0/unperturbed decision graph at budgets 5 and 10 (2); B-weak with exact and partial-high `G_E` at both budgets (4); B-strong with exact and partial-high `G_E` at both budgets (4). For A0, `G_E` has no causal edges, so an “exact match” of environment to a nonempty decision graph is logically impossible. This is a zero-dependency negative control, not a graph-match treatment. The exact B cells use the original hard graph as latent environment; partial-high uses the same predeclared 20 variants (three deletions, additions and reversals each).

The focus is **already contained in** the 38 core cells, so it adds zero cells and no after-the-fact condition selection. The other 28 core cells (C-transfer; additional mismatch types) and 60 one-factor sensitivity cells are predeclared exploratory stress tests. No full Cartesian grid is claimed. The focused comparison explicitly includes absent, weak and strong dependency and exact versus incorrect graph where dependency exists.

Let `D_s,m,b,g` be the mean within-learner primary-outcome policy contrast in dependency setting `s`, environment graph treatment `m`, budget `b`, graph variant `g`, after averaging the four nested learner replications. For each budget and for both B3-B1 and P-B3, predefine interaction

`I_b,g = [D_strong,partial-high,b,g - D_strong,exact,b,g] - [D_weak,partial-high,b,g - D_weak,exact,b,g]`.

The exact counterpart for `g` is evaluated on the same learners but is not counted as an independent new exact graph. Average `I_b,g` equally over 20 graph variants; use graph-level hierarchical bootstrap CI and display all 20 variant effects. This is a **preplanned exploratory interaction estimand**, not one of the 16 Holm tests. It can have either sign. The comparison `D_strong,exact - D_A0` at each budget is separately descriptive and conditional on different transition assumptions; do not call it an isolated real-world causal effect of prerequisites.

Expected diagnostic behavior, not a mandated ranking: A0 removes the *environmental prerequisite mechanism*, but does **not** imply equal expected gain across policies. B1/B3/P may select different concepts under limited budgets because of estimated mastery, learner heterogeneity and concept difficulty. Partial-high mismatch may hurt, help or leave graph methods unchanged; a persistent advantage under gross mismatch would weaken a simple “correct prerequisites caused the gain” explanation. C-transfer may reward high-degree actions without replicating Priority, testing sensitivity to nonlocal dynamics. At budget 5, truncated ordering can matter more; at budget 10, differences may shrink or grow. Lower eta reduces absolute gain opportunities; high eta can amplify clipping. None of these statements is a V2 result or hard-coded assertion.

Falsification reporting: publish the A0 policy contrasts, strong-match/strong-mismatch sign changes, interaction `I`, family C contrasts, each variant's direction, empty paths and negative effects. An A0 policy advantage or disadvantage is **not itself a validity failure**; an A0 transition that reads `G_E` or rewards prerequisite readiness is a validity failure. Inspect such structural failures **without suppressing the observed cell**. If a graph variant fails integrity before outcome execution, halt the treatment and revise/freeze again; never substitute a favorable seed. `NOT_EXECUTED`.
