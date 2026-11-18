# GV-02: confirmatory cell binding

`simulation_v2/statistics.py` resolves each H01-H16 environment, graph mode and budget to exactly one **core** cell in the hash-verified frozen `EXPERIMENT_MANIFEST.json`. Every submitted outcome row must carry that exact `cellId`, the exact factor tuple `(core, environment, graphMode, budget, None, None, None)`, and the same budget. Identity/factors are validated even for fixture-size analysis; only 80/20 replication-count checks are waived for toy tests.

The regression fixture uses otherwise valid H01-H16 toy rows and then substitutes an unknown ID, a sensitivity-cell ID, wrong environment, wrong budget or sensitivity factors. Each is rejected. Mixed cells and duplicate policy rows are rejected. Exact core binding prevents a same-sized but scientifically different cell from being reported as an H test.

The remaining production validation still requires complete seven-policy vectors, 20 raw learners per replication, E80/G20 hierarchy and equal actions. This remediation changes no H definition or frozen factor.
