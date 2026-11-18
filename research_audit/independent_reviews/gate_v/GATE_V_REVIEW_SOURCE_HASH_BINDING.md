# Gate V independent decision: source and hash binding addendum

**Date:** 2026-10-15  
**Related final independent reviewer decision:** `GATE_V_FINAL_INDEPENDENT_VERIFICATION.md`  
**Scope:** Source identity and manifest reconciliation only; this addendum does not expand the earlier Gate V approval or authorize Simulation V2 execution.

## Authoritative independently reviewed evidence

- Reviewer decision: `GATE_V_VERIFIED_FOR_IMPLEMENTATION_AND_FIXTURE_SCOPE / GATE_E_NOT_AUTHORIZED / V2_NOT_EXECUTED`.
- Final reviewer Markdown SHA256: `e65eb3eed6f43acb4009b2936c9257ad344ab9d11a4eee416739b82a364b40bf`.
- Reviewed source ZIP: `Gate_V_Final_Verification.zip`.
- Reviewed source ZIP SHA256: `cca5c14b60530f4b6d24a9d5a7f999108cffc251d6cfb829e95ddced00369ee0`.
- Updated remediation manifest at `phase_02b_gate_v_remediation/07_UPDATED_IMPLEMENTATION_MANIFEST.json` in the reviewed ZIP; canonical workspace path is `research_audit/phase_02b_gate_v_remediation/07_UPDATED_IMPLEMENTATION_MANIFEST.json`.
- Remediation manifest SHA256: `17b3279381d0d61eb1306f049f4fff38bad29a14e13cbd4e6633c855752b2d08`.
- Frozen Graph SHA256 in reviewed decision and remediation manifest: `baa46bb6dd54ac09a28dd5ea82d4745da86167a8433969bcc6d53b3a371b7769`.

The 16 manifest-listed files below were checked **byte-for-byte against the reviewed source ZIP in the present session**. No mismatches were found. The reviewed ZIP uses shortened top-level directories for research audit content. The normalized `research_audit/` prefix is reinstated below for canonical workspace matching. No source byte content was changed for this check.

| Manifest path | SHA256 | Verification |
|---|---|---|
| `simulation_v2/contracts.py` | `0645358271921024b0de1a7488ba466ac5cfb4da04eadd7f0ca2eaf10f1be495` | MATCH |
| `simulation_v2/learner.py` | `c093d691d421b5a6b115c9b3bfee112651a974b5cfbeccf6c636594301b37e4a` | MATCH |
| `simulation_v2/policies.py` | `61d5ce5409884bdc9e3afea339e4e7aead8299e985d3fade95ae5b3f237e1367` | MATCH |
| `simulation_v2/rng.py` | `049ed5f63de5943411b0ee8b42097ad01181b45a1539eb3965f298c559650621` | MATCH |
| `simulation_v2/statistics.py` | `abc640c2e8fa9402b826e03321e923e4e41f7a2bbc1eb06b83d009c2ae737b65` | MATCH |
| `simulation_v2/tests/test_fixture.py` | `a9c7405ba50ebec27ce486c20e6bf7b38b54d1f55fe292513b74432a33919e90` | MATCH |
| `research_audit/phase_02b_gate_v_remediation/00_REMEDIATION_SUMMARY.md` | `ff251036492da1356a5a5cada970b7924c9c5854b02db2ff009c5c124fae2694` | MATCH |
| `research_audit/phase_02b_gate_v_remediation/01_GRAPH_ANCESTOR_FIX.md` | `7f64f8eb22fbcc312fd8aca1174e2e56aa791993a9536cce8aa7c5fa3122dc69` | MATCH |
| `research_audit/phase_02b_gate_v_remediation/02_CELL_BINDING_FIX.md` | `18511931e44637b800f4ba87c210edd7670beae970908de562f4a892c5f052d4` | MATCH |
| `research_audit/phase_02b_gate_v_remediation/03_BOOTSTRAP_PROVENANCE_FIX.md` | `ef53470b79dcae267a6ad2edbd26edf36d9010faff53afd274e870c47e285e0a` | MATCH |
| `research_audit/phase_02b_gate_v_remediation/04_JOINT_RESAMPLING_FIX.md` | `bca20a8018f903cf62ce512883b12205e908e35d3c7487500c5701d4e38aff05` | MATCH |
| `research_audit/phase_02b_gate_v_remediation/05_RNG_RECONCILIATION.md` | `32ff5440678b1f36ca31474ba8ea409d9f2b61ff1cf370fa5d69abc4d8c07f24` | MATCH |
| `research_audit/phase_02b_gate_v_remediation/06_REGRESSION_TEST_REPORT.md` | `875485431358eee5578ed039dca7bcfd13b400ff2c6de049bd70c67feadd07de` | MATCH |
| `research_audit/phase_02b_gate_v_remediation/08_GATE_V_REVIEW_READINESS.md` | `01259f54d31257fd43ca0560593dcee4c6bf65664d1ed668748dacb032aa34b0` | MATCH |
| `research_audit/phase_02b_gate_v_remediation/09_GV07_GV08_TARGETED_REMEDIATION.md` | `83a71b428a5f0b491fd2689506b2fb03c7e3ce10716377992488b3379771d6c7` | MATCH |
| `research_audit/phase_02b_gate_v_remediation/10_TARGETED_DISCREPANCY_REGISTER.md` | `589a80b8bd6b41ae5059c5dc518340ec755170b15090e370d9c0fa12f2fb71ed` | MATCH |

## Additional frozen artifact fingerprints in reviewed ZIP

| File in reviewed ZIP | SHA256 |
|---|---|
| `phase_02_frozen/PROTOCOL_V2_FROZEN.md` | `a7712bbb94af07cb09b1a21f45e236528d55663b235a9bb94c3c23cdf18b8fcf` |
| `phase_02_frozen/EXPERIMENT_MANIFEST.json` | `cf311250a64ed9f61c7a5ca610fa47c5792ae28374ff41c69839ce26566f539f` |
| `phase_02_frozen/FREEZE_SHA256_MANIFEST.md` | `e1c6200bfaffbec48425d24c21ef9146a8e044601dd842440a9e47c62f5149dd` |

The earlier independent review records 39/39 frozen entries verified, and 32/32 fixed-fixture tests passed on the audit runtime. These results are **not** a new pinned-runtime verification; Gate P must repeat relevant checks on the target machine.

## Requirements for re-running Gate P P0

1. Copy the original final independent review Markdown and this addendum into a non-frozen audit evidence folder. Do not alter the original review's bytes.
2. Compare the **current workspace** source and manifest hashes to the reviewed hashes above. Reconcile renamed ZIP paths carefully without modifying the frozen source.
3. If current scientific implementation modules or the reviewed manifest differ, **stop**, identify the difference and request independent re-review before generating Graph variants. It is not acceptable to infer approval from a report alone.
4. Treat this decision as **Gate V implementation-and-fixture-scope verified**, not runtime, production archive/restart or real-Graph feasibility verified. Those remain separate Gate P obligations.
5. Only after a successful P0 source reconciliation, continue the previously owner-authorized Gate P stages P1–P6. No V2 learners, experimental cells, policy outcomes, empirical tests, Paper or Thesis updates are authorized.

**Not an authorization for Gate E.** Scientific execution remains `SIMULATION_V2_NOT_EXECUTED`.
