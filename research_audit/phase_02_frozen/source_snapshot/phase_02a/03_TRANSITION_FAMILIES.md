# Predeclared artificial transition families

Status: `DESIGN_ONLY / NOT_EXECUTED`. Parameters below are proposed values requiring independent approval, not fitted learner effects. At each action only the named concept is studied; non-studied concepts change only in C's explicit transfer mechanism. All updates are clamped to `[0,1]`; transition noise is independent of pre-assessment Bernoulli draws and is keyed by learner, step, target concept (and affected concept for C).

## A: no prerequisite dependency (negative control)

`z'_c = clip(z_c + eta * L_c * (1-z_c) + eps_c)`; all other coordinates unchanged. `G_E` is the empty hard-edge graph and is never read by the transition. The decision graph remains frozen and nonempty, so any graph-policy advantage here cannot be ascribed to a genuine prerequisite mechanism. Baseline `eta=.09`, `eps ~ Normal(0,.01)`.

## B: direct-prerequisite dependency

`R_E(c,z)=1` for environment roots; otherwise the mean current `z_p` over **direct hard parents in `G_E`**. `z'_c = clip(z_c + eta * L_c * R_E(c,z)^gamma * (1-z_c) + eps_c)`; other coordinates unchanged. Weak dependence `gamma=.25`, strong `gamma=2.5`. This deliberately shares V1's *family* of equations so that changing `G_E` and adding gamma=0/A0 have interpretable connections to V1; it is not presented as an independent family. When `G_E` is mismatched, no computation may accidentally fall back to `G_D`.

## C: alternative nonlocal transfer and nonlinear gap

Let `R_E` be as above but use it linearly with a nonzero direct-study floor: `h_c=.25+.75*R_E(c,z)`. First update studied `c` by `z'_c=clip(z_c + eta*L_c*(1-z_c)^2*h_c + eps_c)`. Then, using the **pre-action** state for all non-studied coordinates and this just-updated `z'_c`, simultaneously update each direct hard child `d` of `c` in `G_E` as `z'_d=clip(z_d + tau*eta*L_d*z'_c*(1-z_d)+eps_(c,d))`, with `tau=.15`; all other coordinates unchanged. Children outside `W_i` may gain through environment transfer although policies never study them. This is not a parameter change to B: the squared mastery gap and off-target multi-concept transfer change the state-transition topology. The mechanism is plausible as an artificial spillover stress test, **not** an established pedagogical law.

For C, use the same `eta=.09`, transition-noise SD `.01`, and sensitivity variations as A/B; a child cannot be updated twice by one action. For B/C, only hard prerequisite edges enter `G_E`; the five `supports` edges never become causal by default. Transition noise may yield negative gain in any family, enabling adverse outcomes. C's transfer may favor studying high-degree concepts, but it does not read policy identity, PDS, or Priority score. No outcome-dependent adjustment of `tau`, floors or exponents is permitted after freeze. `NOT_EXECUTED`.
