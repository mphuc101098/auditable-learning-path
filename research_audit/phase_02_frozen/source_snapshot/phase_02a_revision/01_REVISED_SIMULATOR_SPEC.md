# Revised independent simulator and transition analysis

Status: `DESIGN_ONLY / NOT_EXECUTED`. All parameters are **scenario assumptions**, not fitted learner parameters. They were chosen before any V2 outcomes and must not be adjusted to make B3 or P win. V1 remains unchanged; this is a separately versioned population.

## Separation and generation

For replication `r`, draw concept difficulty `d_rc ~ N(0,.5)` and bounded concept learnability `L_rc ~ Uniform(.8,1.2)`. For learner `i`, draw ability `a_ri ~ N(0,.7)`, concept deviation `e_ric ~ N(0,.35)`, and a **learner-specific** rate factor `H_ri ~ Uniform(1-h,1+h)`. Baseline `h=.20`; sensitivity `.05/.40`. Let `z_ric,0=logistic(a_ri-d_rc+e_ric)`. Generate six pre-intervention Bernoulli answers per concept with probability `logistic(D*(logit(z)-item_d))`, `item_d~N(0,.35)`, baseline `D=1.2`, low/high noise settings `1.8/.7`. Use a stable logit/exp implementation; generated initial values are interior `(0,1)` and must not be silently replaced by BKT output. Fixed BKT `L0=.30,T=.09,G=.20,S=.10` maps responses to estimated `M`, which alone sets `W={c:M_c<.50}` and informs policies. Hidden baseline true-weak set `T={c:z_c,0<.50}` is for evaluation only. No post-intervention response is observed or used to rerank.

The proposed bounded `L` and `H` replace the earlier unbounded lognormal `L` specifically to make the learning coefficient `k=eta*L*H` bounded. This is a **design revision**, not an empirical correction or V1 rerun. It adds genuine learner-level learning-rate heterogeneity beyond the concept-shared V1 factor. Baseline `eta=.09`; low/high `.04/.16`. Thus `0<k<=.16*1.2*1.4=.2688` over the proposed grid. The bounds are mathematical; any biological plausibility is unverified.

## Candidate constants and behavior

| Constant | Role/scale | Selection rationale before outcomes | Bound, limit and possible policy bias |
|---|---|---|---|
| `eta=.09` (`.04/.16`) | Fractional gain per studied action before readiness and remaining-gap factors | Reuses V1's low/base/high rate grid for interpretability, not fitting | `k<=.2688`; higher eta magnifies ordering differences but cannot privilege a named policy. |
| A0 dependency `0` | No causal graph in transition | Necessary falsification control missing in V1 | Environment graph ignored; B3/P can still differ through action order, so zero policy contrast is not guaranteed. |
| B `gamma=.25,2.5` | Exponent on environment-parent readiness `R in [0,1]` | V1 weak/strong endpoints retained as contrasting assumptions, not discovered optima | `R^gamma` increases with R; at `R=.5`, factors are approximately `.841` and `.177` (analytic examples, not V2 results). Strong setting can suppress nonroot direct gain when R is near zero; neither exponent reads Priority. |
| C floor `.25` and weight `.75` | `h_c=.25+.75R`, dimensionless direct-study readiness | Ensures direct study can work even if parent readiness is low; weights sum to one | `h_c in [.25,1]`. May soften Graph's advantage relative to B, but this is an assumption, not a tuned result. |
| C `tau=.15` | Fraction of one-action coefficient delivered as direct-child transfer | Modest nonlocal perturbation intended to stress-test single-node dynamics | Each child coefficient `<=.15*.2688=.04032`; high-degree nodes may benefit, potentially favoring graph-aware order even without Priority. Report that bias. |
| C squared gap exponent `2` | `(1-z_c)^2` instead of V1's linear remaining gap | Structurally changes dynamics and attenuates gain near mastery ceiling | For fixed readiness/noise, studied-state derivative `>=1-2*.2688=.4624`; no reversal of mastery ordering due solely to the deterministic update. |
| Transition noise SD `.01` | Additive latent-state disturbance per affected coordinate/action | V1 medium noise retained to isolate new graph/family factors | Gaussian tails can cause harm or clipping; cannot guarantee monotone *realized* trajectories. Hold at `.01` in V2; V1 varied noise separately. |
| `D=1.2` (`.7/1.8`) | Response discrimination, inverse observation noise | V1's medium/high/low settings reused | For fixed latent state, higher D sharpens responses away from the item threshold; not a claim of realistic test reliability. |
| `L in [.8,1.2]`, `H in [1-h,1+h]` | Concept and learner rate multipliers | Bounded, mean-one draws prevent extreme unbounded learning coefficients | Low/high learner heterogeneity is varied directly; values are not estimated from human data. |
| Threshold `.50`, six responses/concept, fixed BKT | Defines estimated/true weak sets and information before decision | Carries V1/RQ2 operational semantics into V2 | May misclassify hidden truth; rates and weak-set prevalence must be reported, not optimized. |

## Transition families

Let `R_E(c,z)=1` for environment roots, otherwise mean pre-action `z_p` over direct hard parents of `c` in **environment graph** `G_E`. Let `clip` mean clipping to `[0,1]`. All policies start from identical `z_0` and receive equal action caps.

- **A0, no prerequisite:** studied coordinate `z'_c=clip(z_c+k_c(1-z_c)+eps_c)`; all others unchanged. It never reads `G_E`. For fixed common noise the deterministic map is nondecreasing in `z_c` because derivative `1-k_c>=.7312`.
- **B-weak/B-strong:** `z'_c=clip(z_c+k_c R_E(c,z)^gamma(1-z_c)+eps_c)`; others unchanged. `R^gamma in [0,1]`; studied-state derivative for fixed parent states/noise is at least `.7312`. At `R=0`, direct gain vanishes (except noise); roots always have `R=1`. For `R>0`, A0 has the same algebraic gain as the `gamma=0` limit; A0 is implemented independently so no graph is accidentally read and no undefined `0^0` case arises.
- **C-transfer:** first `z'_c=clip(z_c+k_c(1-z_c)^2(.25+.75R_E(c,z))+eps_c)`; then every direct hard child `d` of `c` in `G_E` gets `z'_d=clip(z_d+tau*k_d*z'_c*(1-z_d)+eps_(c,d))`, simultaneously from its pre-action state. Nonchildren unchanged. Child self-derivative for fixed `z'_c` is at least `.95968`; C is structurally nonlocal, unlike A/B. Studying a high-degree concept can spill gain to non-weak children; that is an environmental assumption to report, not a direct reward for PDS.

All three families use `G_E` only where specified, never the policy's Priority value. Clipping is monotone, but noisy realized updates can be negative; the protocol must retain them. The environment does not implement `(1-M)+.35*PDS`, BKT filtering, or a policy-name switch. The evaluator computes true latent gain independently of policy rank. Graph-dependent benefit in B/C would be *conditional on these invented transition rules*, not validation of the original graph. `NOT_EXECUTED`.
