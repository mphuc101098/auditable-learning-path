# Separate exploratory factorial extension: prospective specification

Specified before any extension research outcomes are generated. This extension does not modify Simulation V2, Gate F, H01-H16, the original Graph or a manuscript. All results, including adverse and null results, must be retained.

## Question and claim boundary

Assess whether the conditional policy contrasts change when transition noise, learning rate and response discrimination vary jointly, beyond the frozen one-factor grid. This is a *synthetic scenario study*. It neither calibrates these values to real learners nor establishes educational effectiveness. It cannot identify a globally optimal policy or PDS weight.

## Fixed design

- Ten focused factor templates from the frozen 98-cell manifest, preserving A0, B_WEAK and B_STRONG, exact and PARTIAL_HIGH9 modes, and budgets five and ten.
- One center profile: eta 0.09, response discrimination 1.2, transition noise SD 0.01.
- Eight factorial corners: eta {0.04, 0.16} x discrimination {0.7, 1.8} x transition noise SD {0.005, 0.02}.
- Learner-rate width fixed at 0.20; all other frozen transition constants unchanged.
- New master seed 20261114. At every profile and template, use 20 Graph coordinates x four replications x 20 learners. Budgets share learner identities; the same domain-separated random coordinates are reused across profiles (common random numbers). There are 9 x 10 x 80 = 7,200 write-once checkpoints.
- Policies: frozen B1, B3, P (alpha 0.35) and G-M. No policy fitting, PDS re-selection or adaptive design.

The baseline and observation functions, estimator, policies, transition equation and outcome formula are imported from frozen Simulation V2 source. Only the three listed configuration parameters vary. Original Graph transformations are regenerated from the new extension seed, not copied from the completed run. The old run remains a separate evidence layer.

## Prespecified analysis

For every profile/template/policy, retain complete responses, baseline, estimated mastery, path, executed actions, disturbances, states and outcome. Primary contrast order is P-G-M, P-B3 and B3-B1. Evaluate only learners with a nonempty baseline true-weak set; verify identical missingness and learner identities across all four policies, both budgets and all profiles. A positive true-weak count with missing primary is a hard failure. Reject outcomes outside [-1,1].

Within each cell, first average paired learner differences within a replication. For NONE/EXACT modes, average the 80 replication means equally (E80). For PARTIAL_HIGH9, average four replications per Graph draw and then 20 Graph draws equally (G20). Give the ten focused templates equal weight for profile summaries. Report the complete 9 x 10 table, family summaries, all signs and adverse cases. Prespecified factorial interaction summaries are differences of policy contrasts across the eight corners, including noise x eta, noise x discrimination, eta x discrimination and the three-way interaction. Report the center separately. Any interval is descriptive and unadjusted; do not add tests to H01-H16 or call the nine profiles independent cohorts. Bootstrap seed 20261115, with paired joint resampling of corresponding upper units across profiles and budgets if intervals are produced. If joint bootstrap is not implemented and verified, report point estimates only and label uncertainty unavailable.

## Integrity and stop rules

Bind source hashes, frozen manifest hash, original Graph hash, seed, profiles, template IDs and destination to a separate write-once archive. Keep two checksum-verified backup versions on ., archive on .. Verify source/runtime/Graph and at least 24 GiB free on both volumes before sampling. On failure, preserve committed checkpoint bytes and failure evidence, stop without overwriting. Completion requires all 7,200 checkpoints and two complete backup versions. No manuscript update or claim of independent statistical validation is authorized by this protocol.
