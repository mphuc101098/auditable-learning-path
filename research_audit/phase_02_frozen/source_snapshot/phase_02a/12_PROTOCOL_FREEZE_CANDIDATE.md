# Simulation V2 pre-execution freeze candidate

State: `CANDIDATE_FOR_INDEPENDENT_REVIEW / NOT_FROZEN / NOT_EXECUTED`.

This document is **not** a freeze manifest and does not authorize a run. The intended freeze sequence, only after explicit human approval, is:

1. Review and resolve `13_OPEN_DECISIONS.md`; publish a numbered final protocol/version, recording departures from this candidate *before outcomes*.
2. Implement simulator, graph transformer, policies and the validity fixtures in a new V2 code path. Keep V1, RQ1, RQ2, frozen graph, Paper and Thesis immutable. Review source independently. No exploratory parameter search to increase P gains.
3. Run only hand-constructed deterministic unit fixtures and static audits needed to verify code contracts. Do **not** draw study learners or inspect policy outcomes at this stage.
4. Materialize graph variants from the approved deterministic transformer; validate exact edit counts, DAG, 28-node catalog, and log/hash each. Variant generation must not access learning outcomes.
5. Create a pre-execution manifest binding SHA-256 of the approved protocol files, config, all simulator/policy/analysis code, dependency/runtime manifest, baseline graph, altered graph files and transform logs; record master/child seed rules, 98-cell matrix, policy versions, 16-test Holm family, 4,000 cluster-bootstrap draws, output schema and failure/restart policy.
6. Two-person or independent-agent review verifies manifest hashes and no V2 outcome exposure, then a **new explicit human execution approval** opens a one-shot fixed run. Outcome inspection before this gate invalidates “pre-specified” status and must be disclosed.
7. Later, hash and archive raw per-learner/pre-post outputs, cluster aggregates, intervals, complete negative-result tables and logs. Label all outcomes `SIMULATED LEARNING GAIN`, never real-learner efficacy.

Freeze candidate IDs: `simulation_v2_protocol_candidate_2026-10-14`, base graph SHA `baa46bb6dd54ac09a28dd5ea82d4745da86167a8433969bcc6d53b3a371b7769`, proposed master seed `20261014`, source V1 manifest `simulation_v1/SIMULATION_REPRODUCIBILITY_MANIFEST.json`. Exact finalized hashes for V2 implementation/config/variants **do not exist yet** and must never be invented in this candidate.

No manuscript claims, V1 results or graph validation metadata change through this document. `NOT_EXECUTED`.
