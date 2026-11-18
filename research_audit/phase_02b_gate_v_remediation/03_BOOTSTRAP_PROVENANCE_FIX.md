# GV-03: complete hierarchical bootstrap provenance

`BootstrapPlan` in `simulation_v2/statistics.py` records the derived analysis seed, RNG implementation version, ordered upper-unit IDs, nested replication counts and every `BootstrapDraw`. Each draw retains its selected upper-level indices **and** a separate nested-index tuple for every selected upper-unit occurrence. Thus a graph sampled twice may have two different nested resamples. E80 upper units have one nested replication; G20 upper graph units have four.

`serialize_bootstrap_plan`/`deserialize_bootstrap_plan` provide a JSON-compatible archive interface. `replay_bootstrap_ci` recomputes the percentile CI solely from stored indices and fixture values, with no RNG call or hidden state. It rejects malformed indices, mismatched unit dimensions or runtime version. Tests round-trip the plan and reproduce the exact fixture CI; a separate test checks four nested replications per selected graph.

The production setting remains 4,000 draws under the frozen protocol. Only 5-20 draw fixture plans were evaluated during remediation. No V2 empirical interval was computed.
