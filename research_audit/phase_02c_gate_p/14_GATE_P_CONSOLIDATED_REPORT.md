# Gate P consolidated pre-execution report

## A. Executive summary

Gate P was authorized by the project owner for pinned-runtime, source-integrity, RNG, Graph-only materialization, archive/restart, and resource preflight. The submission decision is `GATE_P_READY_FOR_INDEPENDENT_REVIEW`, not an approval of Gate P or Gate E. The independent Gate V reviewer accepted implementation and fixture scope only. All 100 prescribed Graph draws were archived and checked locally. Simulation V2 experimental execution did not occur.

## B. Scope and scientific boundaries

Authorized work comprised P0 integrity reconciliation, P1 runtime/RNG checks, P2 archive setup, P3 exactly 100 frozen Graph draws, P4 validation/replay, P5 fixture recovery and resource checks, and P6 same-workspace technical audit. No research learners, responses, 98-cell experiments, simulated learning outcomes, empirical p-values, confidence intervals, external model calls, or manuscript revisions were produced. `execute_study()` remains guarded by `PermissionError`. The Graph draws are computational perturbations of a frozen source, not expert-validated pedagogical Graphs.

## C. Phase execution timeline

| Stage | Objective and actual activity | Evidence and checks | Result and remaining limit |
|---|---|---|---|
| P0 | Bind current workspace to independent Gate V review and frozen Gate F files before any draw. | `01_PREEXECUTION_SOURCE_AUDIT.md`; 39/39 frozen hashes, 16/16 Gate V manifest entries, 14/14 reviewed scientific source/requirements files, original Graph hash and execution guard checked. | PASS; matching source is not Gate P independent approval. |
| P1 | Verify isolated runtime and domain-separated RNG. | `02_PINNED_RUNTIME_VERIFICATION.md`, `03_RNG_REPRODUCIBILITY_AUDIT.md`; Python 3.12.10, NumPy 2.4.6, SciPy 1.18.0, PCG64, test vectors, 42 fixture tests. | PASS locally; cross-machine bitwise equivalence unverified. |
| P2 | Prepare write-once Graph archive, provenance and resource plan. | `07_ARCHIVE_AND_PROVENANCE_AUDIT.md`, `09_RESOURCE_PREFLIGHT.md`; binding, checksums, completion marker, 8 GiB threshold. | Graph archive ready; future study integration/off-volume backup open. |
| P3 | Materialize only 20 frozen seeded draws for each of five treatments. | `04_GRAPH_MATERIALIZATION_REPORT.md`, `graph_variants/`, `graph_operation_logs/`, `graph_provenance/`, `13_PREEXECUTION_MANIFEST.json`. | 100/100 records, no seed replacement; no experimental cell executed. |
| P4 | Validate transformations and deterministic replay. | `05_GRAPH_TRANSFORMATION_VALIDATION.md`, `06_GRAPH_REPLAY_REPORT.md`, `checksums/replay_verification.json`; separate-process replay and a read-only reconstruction implementation. | 100/100 replay and local technical reconstruction; D03 expert validity open. |
| P5 | Exercise interruption/restart/corruption fixtures and measure resources. | `08_RESTART_AND_FAILURE_TESTS.md`, `09_RESOURCE_PREFLIGHT.md`; 42 fixture tests, compileall, 305-entry snapshot readback. | Fixtures pass; production-scale restart/throughput not measured. |
| P6 | Cross-check source, artifacts and provenance without scientific execution. | `10_INDEPENDENT_VERIFICATION.md`, `11_REMAINING_DISCREPANCIES.md`, `12_GATE_P_READINESS_DECISION.md`; 100 records/logs/sidecars and 60 rejected decisions checked. | Same-workspace technical audit passed; external independent Gate P review still pending. |

## D. Source and configuration integrity

The current frozen Gate F inventory matched 39/39 SHA-256 entries. Gate V's independently reviewed implementation manifest (`17b3279381d0d61eb1306f049f4fff38bad29a14e13cbd4e6633c855752b2d08`) matched 16/16 current files; 14/14 reviewed scientific source/requirements files matched the reviewer ZIP byte-for-byte. Independent reviewer decision and hash-binding SHA-256 are `e65eb3eed6f43acb4009b2936c9257ad344ab9d11a4eee416739b82a364b40bf` and `46b5067509e1cdbd391dcb43902c92f7596a3fb40e2580e8ea7027c5d359f66c`. The original and frozen-copy Graph SHA-256 is `baa46bb6dd54ac09a28dd5ea82d4745da86167a8433969bcc6d53b3a371b7769` (28 nodes, 29 hard prerequisites, five supports). Gate P module hashes are recorded in `13_PREEXECUTION_MANIFEST.json`; the dependency specification SHA-256 is `38881b5beca7e843c663e74ccc68f9626fd04f69c3d1d510998ef6fd229039c6`. The scientific `execute_study()` guard remains active. Hash identity is source-integrity evidence, not a scientific outcome.

## E. Graph materialization results

Counts below are from all 100 rows of `13_PREEXECUTION_MANIFEST.json`, reconciled with archived records. Accepted/rejected values count candidate edit decisions, not draws. Every treatment had 20/20 exact replay matches and zero structural validation failures.

| Treatment | Seeded records | Accepted edits | Rejected candidates | Validation failures | Duplicate derived hashes in run | Exact replay |
|---|---:|---:|---:|---:|---:|---:|
| MISSING6 | 20 | 120 | 0 | 0 | 0 | 20/20 |
| EXTRA6 | 20 | 120 | 19 | 0 | 0 | 20/20 |
| REVERSE6 | 20 | 120 | 27 | 0 | 0 | 20/20 |
| PARTIAL_LOW3 | 20 | 60 | 4 | 0 | 0 | 20/20 |
| PARTIAL_HIGH9 | 20 | 180 | 10 | 0 | 0 | 20/20 |
| **Total** | **100** | **600** | **60** | **0** | **0** | **100/100** |

There are 100 independently seeded draws and, coincidentally in this run, 100 unique resulting Graph hashes. The protocol requires retention of duplicate seeded draws if collisions occur; uniqueness is an observation, not a selection criterion. All five support edges were excluded from hard-edge transformation input. D03 remains `pending_review`.

## F. Test results

The recorded pinned-runtime command `python -m unittest discover -s simulation_v2/tests -q` ran **42 tests: 42 passed, 0 failed, 0 skipped**. `python -m compileall -q simulation_v2` passed. The following functional grouping is based on inspected test bodies; a fixture may exercise more than one group, so rows are not additive:

| Function | Actual fixture behavior |
|---|---|
| Scientific contracts | Logistic/BKT, transition equations, outcome and missingness/range/counter invariants, frozen cell identity and study guard. |
| Graph algorithms | Chain/diamond/disconnected/cycle, six-edit toy transforms, reversal rejection, duplicate retention, independent cycle check. |
| Policies | Weak-set membership, transitive ancestor gating, ranking/ties/budget and exhaustive toy weak subsets. |
| RNG | Frozen domain/vector checks, isolation, transition noise pairing, deterministic toy generation. |
| Statistics | Paired aggregation, H01-H16 binding, cross-budget learner alignment, hierarchical resampling/replay, Holm and exploratory contrasts. |
| Archive and provenance | Atomic checksum/archive, Graph record serialization, complete marker, source/seed binding and corruption rejection. |
| Restart and recovery | Interrupted writes, partial restart, failed-draw/chunk preservation, overwrite rejection and chunk archive completion. |

The 32 Gate V tests were independently run on the reviewer's different runtime; the 10 Gate P tests and 42-test pinned-runtime suite were run locally. Neither suite is a research-scale execution test.

## G. Reproducibility

Local environment: Windows 10 Pro build 19045, AMD64, Python 3.12.10, NumPy 2.4.6, SciPy 1.18.0, PCG64. `simulation_v2/rng.py` canonicalizes UTF-8 JSON with sorted keys, compact separators and no NaN, then takes the first 16 SHA-256 bytes as an unsigned big-endian child seed. The seven frozen domains are checked; legacy `response` and `analysis_bootstrap` are rejected. `03_RNG_REPRODUCIBILITY_AUDIT.md` records deterministic vectors, including `graph_transform/MISSING6/1 = 303437984183511185803462972523559799245`. All 100 child seeds are serialized as decimal strings in `13_PREEXECUTION_MANIFEST.json`. A separate pinned-runtime process replayed all 100 records exactly; the same-workspace auditor independently reconstructed edit choices without calling the transform. **Cross-machine bitwise reproducibility is not verified.** No research bootstrap indices were drawn.

## H. Failure and restart readiness

The Graph archive has immutable binding, write-once records, SHA-256 checksums, append-only failure provenance and an explicit completion marker. Incomplete/changed/corrupt fixtures fail closed; verified records cannot be overwritten. `graph_archive_snapshot.zip` contains 305 entries and was re-read entry-by-entry with 305/305 matching bytes (SHA-256 `2252191ce42428192f2a380f2508556dcc298b9d872eb8dec6388332565eb9e4`). `study_archive_plan.json` lists only 98 planned cell IDs, 1,124 condition-Graph rows and 7,840 planned replication checkpoints; no future study payloads exist. Chunk archive restart is fixture-tested, but is not integrated with disabled `execute_study()`. No off-volume backup, full-scale throughput or experimental restart has been demonstrated.

## I. Resource readiness

Final measured free disk was **112,401,817,600 bytes (104.68 GiB)** on ., above the frozen **8 GiB** threshold. The archive is under `research_audit/phase_02c_gate_p/` on that same volume. At measurement the host had 16,701,700 KiB RAM installed and 3,161,320 KiB free, with six logical CPU cores. These are point-in-time readings; no workload timing or throughput pilot was performed. Repeat disk check and establish an off-volume backup before any separately authorized Gate E.

## J. Discrepancy register

| Issue | Current disposition |
|---|---|
| Missing Gate V decision at first P0 attempt | CLOSED after owner supplied two reviewer documents; both hashes and current source reconciled before draws. |
| D-I-05 | RESOLVED ONLY FOR FROZEN 100 DRAWS: feasibility, validation, archive and replay passed; arbitrary transforms/content validity not established. |
| D-I-06 | PARTIAL: Graph-stage provenance/archive/restart verified; study chunk interface fixture-tested only. Study integration, throughput and off-volume backup open. |
| D-I-07 / GV-06 | PARTIAL: pinned local runtime and vectors verified; cross-machine bitwise verification open. |
| D03 | OPEN: expert Graph content validity pending. |
| New Gate P source drift | None found for 39 frozen, 16 reviewer-bound manifest, 14 reviewed scientific source/requirements files at P0/P6. New Gate P support modules are separately hashed in `13_PREEXECUTION_MANIFEST.json`. |
| External Gate P review | OPEN. Same-workspace technical audit does not constitute external review. |
| Gate E | NOT_AUTHORIZED; no V2 learner/outcome execution. |

The historical Gate I/V defect registers remain preserved; the Gate V reviewer disposition applies only to implementation/fixture scope.

## K. Claim and evidence matrix

| Claim | Evidence file and record/test | Verification status | Limit |
|---|---|---|---|
| Frozen and reviewed scientific source unchanged at P0 | `01_PREEXECUTION_SOURCE_AUDIT.md`, Gate F SHA manifest, Gate V binding | Hashes matched locally; Gate V source independently reviewed for fixtures | Not Gate P external review. |
| Original Graph identity retained | Frozen `source_snapshot/knowledge_graph_adjudicated.json`, `13_PREEXECUTION_MANIFEST.json` | SHA-256 matched locally | D03 content validity open. |
| 100 prescribed draws materialized | `graph_variants/*.json`, `13_PREEXECUTION_MANIFEST.json` | 100/100 local record/hash checks | Graphs only; no learner outcomes. |
| Edits and constraints conform | `graph_operation_logs/*.json`, `05_GRAPH_TRANSFORMATION_VALIDATION.md` | Local reconstruction 100/100; 60 rejections checked | No pedagogical claim. |
| Reproducible on pinned local runtime | `03_RNG_REPRODUCIBILITY_AUDIT.md`, `checksums/replay_verification.json` | Separate-process replay 100/100 | Cross-machine bitwise open. |
| Archive and fixture recovery work | `07_ARCHIVE_AND_PROVENANCE_AUDIT.md`, `08_RESTART_AND_FAILURE_TESTS.md`, `graph_archive_snapshot.zip` | 305/305 snapshot entries, relevant fixture tests pass | No off-volume backup or full study integration. |
| No experiment executed | `12_GATE_P_READINESS_DECISION.md`, execution guard, `study_archive_plan.json` | Guard inspected; only ID/count plan present | Negative claim limited to inspected Gate P artifacts/workflow. |

The machine-readable `15_GATE_P_EVIDENCE_MANIFEST.json` maps individual artifacts to hashes and reviewer status; it deliberately does not claim external verification of Gate P outputs.

## L. Scientific interpretation

Gate P establishes pre-execution computational integrity for the prescribed Graph transformations under one pinned local runtime and fixture-level readiness for archival/restart. It **does not** establish that policy P improves student learning, causal learning gains, real-learner effectiveness, expert validation of Graph relations, cross-machine bitwise reproducibility or any result from the 98 experimental conditions. Graph hash uniqueness is not evidence of pedagogical diversity. No empirical comparisons, p-values or confidence intervals exist from this phase.

## M. Gate decision

`GATE_P_READY_FOR_INDEPENDENT_REVIEW`

`GATE_E_NOT_AUTHORIZED / SIMULATION_V2_NOT_EXECUTED`

An independent reviewer must inspect this package, resolve or explicitly accept the open D-I-06, D-I-07/GV-06 and D03 limitations as appropriate, and the project owner must separately authorize any Gate E activity. The report and evidence manifest are the durable phase record; conversation summaries are not substitutes.
