# GV-01: transitive prerequisite eligibility

Frozen rule: a Graph-aware policy may select concept `c` only after every **weak-set ancestor** of `c` has been selected. It never inserts non-weak ancestors. `simulation_v2/policies.py` now checks `decision_graph.ancestors(c) & remaining` for B3, P, G-M, G-R and G-PDS, then validates the full path against all weak-set ancestors before returning it. Ranking and exact tie rules are unchanged.

Red-before-fix fixture: toy chain `Z -> M -> A`, with only Z and A weak. Prior direct-parent eligibility selected A before Z under B3; the new fixture failed with `('A','Z')` versus `('Z','A')`. After correction it passes for every Graph-aware policy. An exhaustive test over all 16 weak subsets of a four-node DAG verifies zero direct and transitive violations. RANDOM/B1 remain unconstrained by design.

Weak-set membership, no ancestor insertion and uniqueness are unchanged. Original research Graph was not transformed.
