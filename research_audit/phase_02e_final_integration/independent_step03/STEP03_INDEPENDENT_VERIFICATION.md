# Step 03 — Independent producer-integration verification

**Reviewer date:** 2026-10-17  
**Disposition:** `STEP_03_VERIFIED_FOR_SOURCE_AND_FIXED_FIXTURE_SCOPE`  
**Authorization:** `GATE_E_NOT_AUTHORIZED / SIMULATION_V2_NOT_EXECUTED`

## 1. Reviewed submission

- Submitted archive: `Simulation_V2_Step03_Review.zip`
- Submitted archive SHA256: `8687076b2057904a35bcb022667e6bfae8dd838844df006c600b75ea5b732b95`
- ZIP CRC: PASS; all paths extracted in isolated workspace.
- `STEP_03_REVIEW_SHA256SUMS.txt`: **232 of 232 file checksums match**, no mismatches.
- New `preexecution_producer.py` SHA256: `793f9e5b2133a3ec7798690a2580dd814537583c1ad3a8bb865116ce90353983`.
- New `test_preexecution_producer.py` SHA256: `ca729d1d30f3f3fbac4f746cad730031d3530969b472e79b65edfd8e76348ed1`.
- Prior Step 02 reviewer Markdown SHA256: `9973433b6716b3cad14013ee804c0f10092fe719d4bca6cca3b41ebada73a0f4`.
- Prior independent Gate P audit Markdown SHA256: `b9ecc3512dc43f2f95687f1c0d099786e51225564d0acd80ead8dd069ae05dde`.

## 2. Independently verified integrity and runtime

| Invariant | Result |
|---|---|
| Gate F frozen inventory | **39/39 verified** by `verify_frozen_snapshot()` |
| Gate V scientific/source inventory | **16/16 independently SHA-checked** |
| Gate P source inventory | **9/9 independently SHA-checked** |
| Prescribed Graph draw records | **100/100 independently SHA-checked** |
| Original Graph SHA256 | `baa46bb6dd54ac09a28dd5ea82d4745da86167a8433969bcc6d53b3a371b7769` |
| Frozen cell manifest | 98 cells validated via `load_manifest()` |
| Study guard | `execute_study()` raises `PermissionError` |
| Python compilation | PASS (`python -m compileall -q simulation_v2`) |

Independent test runtime: Python **3.13.5**, NumPy **2.3.5**, SciPy **1.17.0**. The owner's pinned Windows runtime **3.12.10 / 2.4.6 / 1.18.0** was reported by Codex, not recreated here. Cross-machine **bitwise** equivalence is NOT VERIFIED.

## 3. Regression tests

Tests passed by independently executing the isolated source in **separate module runs**, not a single uninterrupted command:

| Test module | Independently passed |
|---|---:|
| `test_fixture` | 32 |
| `test_fixture_backup` | 14 |
| `test_gate_p_archive` | 5 |
| `test_gate_p_chunk_archive` | 3 |
| `test_gate_p_preflight` | 2 |
| `test_preexecution_analysis_archive` | 3 |
| `test_preexecution_outcome_archive` | 11 |
| `test_preexecution_producer` | 6 |
| `test_preexecution_vector_adapter` | 20 |
| **Total** | **96/96** |

Two attempts at running the entire suite in one container process exceeded environment time limits; this is **not** recorded as an all-in-one PASS. Each module separately returned exit code 0 in successful runs; the adapter module recorded `Ran 20 tests in 32.754s / OK`, and the producer module recorded `Ran 6 tests / OK`. See accompanying module logs and adapter log. This is regression evidence on fixed artificial records, **not study outcomes**.

## 4. Source inspection — actual Step 03 boundary

`draw_input_for_cell()` maps frozen `learner_rate_width` and `response_discrimination` cell sensitivity values to the unchanged `draw_baseline()` and `draw_observations()` samplers. `eta` is bound downstream by the existing archive transition configuration. Only small, controlled toy inputs exercised sampler wiring; no complete research cohort was drawn.

`prepare_supplied_vectors()` requires **20 explicitly supplied learners** with a 28-node latent and observation domain and six responses per concept. Its production-shaped fixed fixtures use frozen `estimate()`, `estimated_weak()`, `full_path()` for the seven policies, frozen `prefix()`, `event_disturbances()`, `transition()` and `evaluate()`, and forward traces to a versioned write-once archive. The code constructs `PolicyView` only from estimated mastery/weak set plus Decision Graph; Environment Graph is passed to transition only. The test fixtures exercise budget pairing and empty true-weak missingness. No second mathematical implementation was seen in this bridge.

The newer archive validations and tests still reject incomplete/duplicate/corrupt paths, wrong policy paths, mismatched learner/replication parameters and inconsistent replayed outcomes. These facts substantiate the **fixed-fixture integration**, not fidelity of yet-to-be-enabled production sampling.

## 5. What remains before enabling Gate E

**Execution blocker requiring engineering and a separate review/owner decision:** A production study orchestrator which draws each of the 20 learners from the frozen generator under the **correct cell, graph, replication, seed and sensitivity**, runs all seven policies, atomically archives/checkpoints/restarts, and backs up the resulting research archive is **not implemented/validated as an enabled runner**. Step 03 explicitly leaves `draw_input_for_cell()` unconnected to that future executor. A good fixture bridge alone does not authorize bypassing the guard. Prepare this runner with a fail-closed preflight, and distinguish harmless contract-only dry run from actual study execution.

**Owner operational decision outstanding:** Confirm backup retention of at least two completed versions until 90 days after manuscript completion; no automatic deletion may occur without separate approval. artifacts/local are separate disks but share one host; off-host disaster recovery remains unverified.

**Conditions to enforce during separately authorized Gate E:** runtime/disk rechecks; frozen source/hash and 100 Graph record identity; reproducible seed/key binding; checkpoint checksums and write-once completion; real producer sampling provenance; interruption/restart and backup integrity; retention of errors/missingness; complete 7,840 checkpoints before final H01-H16 statistics.

**Scientific limitations, not fixed by engineering:** Graph D03 expert content review pending, synthetic transition parameters not calibrated with real learners, and no evidence of educational benefit in real people. Cross-machine bitwise whole-study reproduction/full-scale throughput remain unverified.

## 6. Final disposition

`STEP_03_VERIFIED_FOR_SOURCE_AND_FIXED_FIXTURE_SCOPE` — **PASS**. No new concrete scientific-boundary defect identified in the reviewed fixed-fixture path. Do not open another remediation round absent a new demonstrated failure.

This is **not** `GATE_E_READY`, `GATE_E_AUTHORIZED`, or simulation execution. Next: install this reviewer report into the Codex workspace and consolidate the Gate E request around the **production orchestration/runbook**, retention decision, failure-stop rules and exact frozen source bindings. Codex must update `research_audit/RESEARCH_MASTER_STATUS.md` and produce one comprehensive Gate E decision pack; the owner must authorize execution separately.
