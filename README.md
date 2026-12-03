# Reproducibility materials: auditable learning-path pipeline

Code, data definitions and recorded results for the manuscript "An Auditable Knowledge Diagnosis and Prerequisite-Aware Learning Path Pipeline: Predictive, Structural, and Simulation-Based Evaluation". Included: copied computation code, frozen protocols, synthetic inputs and recorded summary evidence. No full experiment was rerun when this package was assembled.

Folder and file names such as `reviewer12_*`, `revision_*`, `ijcs_*`, `phase_*`, `gate_*` and `step*` are internal labels from the development history of this project. They are kept unchanged because frozen protocols, manifests and scripts refer to these paths and bind many of them by SHA-256 hash.

Start with [RQ1](rq1/README.md), [RQ2](rq2/README.md), [simulation](simulation/README.md). The canonical source hierarchy stays at root to preserve imports and relative artifact lookups. The three lane directories index it without duplicating implementations.

## Environment and quick checks

Python **3.12.10**. Validation used the supplied CUDA Python environment with NumPy 2.5.4, SciPy 1.18.1, pandas 3.1.1 and scikit-learn 1.9.1. Root `requirements.txt` pins those versions found in the source deep-extension lock. For a fresh isolated environment:

```powershell
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements.txt
.venv/Scripts/python -B -m simulation.smoke
.venv/Scripts/python -B -m unittest simulation_v2.tests.test_fixture research_plan.final_experiments.test_rq1_methods research_plan.final_experiments.test_rq1_training -v
```

Files are stored byte for byte (`.gitattributes` disables line-ending conversion), because the simulator checks the SHA-256 hash of each frozen protocol file; a checkout that converts line endings makes those checks fail.

Installation was not performed during assembly. Original simulator pins are separately preserved in `simulation_v2/requirements.txt` (NumPy 2.4.6, SciPy 1.18.0). CPU and CUDA model locks are `research_audit/revision_dkt_2026_11_16/requirements.lock.txt` and `requirements_cuda.lock.txt`; the GPU run used torch 2.5.1+cu118. Use separate environments for incompatible historical locks. Optional DOCX builders need python-docx; CSV/JSON/Markdown results do not.

The smoke command runs **one A0/NONE cell, graph coordinate 1, replication 1, two learners, five actions, seven policies, seed 20261014**, through the copied Extension 2 producer and unchanged simulator primitives. It prints JSON in seconds on the validation machine. First learner G-M primary outcome: `0.017036310639311165`. See `smoke-result.json`. This reduced demonstration is not a manuscript population estimate.

The 40 scientific fixture/classical tests above passed in 4.722 seconds. Eleven additional extension fixtures passed in 0.732 seconds. The full copied simulator suite is retained:

```powershell
python -B -m unittest discover -s simulation_v2/tests -v
```

**Full-suite result: 112/112 passed.** Three tests in `simulation_v2/tests/test_gate_e_runner.py` check refusal paths of the historical production run guards (no archive folder, insufficient disk space, and a reviewed source archive that is excluded from this package because it contains machine paths); each states its reason in a comment and checks that the guard refuses. See `test-results.txt`.

## Offline reproduction

Supply the legally obtained ASSISTments derived file at
`research_plan/assistments/derived/candidate_kt_dataset.csv`, matching the dataset
hash and learner split recorded by the original producers. It is not distributed.
Keep this file and reconstructed joins private. `public_predictions/MANIFEST.json`
contains probability-only exports and ordered key fingerprints; the runner refuses
a panel before joining responses if its fingerprint differs. No training, network,
GPU, API calls or package installation is needed for probability recomputation.
The existing Python environment must provide the repository dependencies.

A run overwrites regenerated output files in the working copy, so recorded values are
read from a second, unmodified copy. Clone the repository twice into the same parent folder:

```powershell
git clone https://github.com/mphuc101098/auditable-learning-path auditable-learning-path
git clone https://github.com/mphuc101098/auditable-learning-path auditable-learning-path-reference
cd auditable-learning-path
python -B reproduce_all.py --list
python -B reproduce_all.py --stage all --workers 5 --reference ../auditable-learning-path-reference -o REPRODUCTION_REPORT.md
```

The default run executes short stages and smoke-projects stages above 30 minutes.
Use `--full` to run the long comparisons. `--reference PATH` defaults to a sibling folder named `auditable-learning-path-reference`.
Restore the working copy with `git checkout -- .` afterwards if needed.
`--reports-only` rebuilds both matrix formats from the per-stage comparison records that a run
writes under `reproduction_all/` (not distributed), so it works only after a run.
`TABLE_MAP.csv` maps each manuscript table to its producer and recorded result; its `old_table`
column holds the table identifiers used inside the producer scripts.

| Stage (table numbers) | Comparison |
|---|---|
| 6-classical | Refitted classical pooled and macro metrics, tolerance 1e-4 |
| 6-deep | Fingerprinted DKT/AKT probability metrics, seed runs, paired learner intervals, tolerance 1e-9 |
| 7-llm | Rebuilt balanced cases, Claude and Gemini paired metrics and intervals, including the Gemini transport-recovery rows |
| 8 | H01-H16 estimates, tests and intervals |
| S6 | Four-cell exploratory policy summaries (same computation as stage 8; its 1,342 values are the same comparison) |
| S8 | Nine-profile factorial summaries and hierarchical intervals |
| 9+S11+S2+S3 | Dependence, heterogeneity, profile and factorial contrasts; requires S8 |
| 10+S1 | Full-grid descriptive contrasts and Priority differences |
| 11+S9+S4 | Privileged shares, gap decomposition, and Appendix A equal-action audit |
| 12 | Every scientific learner-case cell from regenerated ext3 checkpoints and verified probabilities; requires 11+S9+S4 |
| S10 | Validation/held-out weight selection and development replays |
| S5 | All five split panels, pooled/macro metrics, aggregates and descriptive rules |
| noise-pairing | Original paired-noise extension outputs |

Simulation outputs require exact numeric equality. Metadata receipts and historical
runtime are distinguished from scientific values. Only a completed passing
comparison is marked REPRODUCED. Tables 1-5, A1 and S7 are editorial, design or
analytic mappings in TABLE_MAP rather than separate replay stages.

For an unattended sequential run, use
`powershell -NoProfile -ExecutionPolicy Bypass -File run_long_stages.ps1 -Reference ..\auditable-learning-path-reference`.
It runs long stages and their dependent case table with five workers, continues
on failure, and saves individual logs under ignored `reproduction_all/logs/`.
`-DryRun` prints arguments without launching stages. On the authors' six-core
CPU machine (five worker processes) the whole reproduction took about three hours (26 November 2026;
`REPRODUCTION_MATRIX.md` gives each stage's measured time and result). Full-run
checkpoints require substantial local disk space.

Result of that run: every stage REPRODUCED (simulations exactly; probability-based
metrics within 1.7e-16) except 6-classical, where four per-skill macro metrics of
PFA differ from the recorded values by at most 3.8e-4 after refitting, without
changing any ordering; the paper reports this difference.

`graph_validation/curriculum_check/` compares the 29 final prerequisite edges with
the lesson order of MDN Learn web development and javascript.info (a coarse
consistency check, not independent validation; the concept-to-lesson mapping is
the authors').


## Earlier main-results runner


```powershell
python -B reproduce_main_results.py                # RQ2 + RQ1 (if data present) + the 8 conditions behind H01-H16 and 2 exploratory conditions
python -B reproduce_main_results.py --cells all    # also all 98 conditions and the 97-of-98 count
```

The script regenerates results from source and compares each value with the recorded file; it writes nothing into the repository and exits with status 0 only if every value agrees.

- **Controlled path study (RQ2, Section 5.2).** Reruns the 100-profile execution and requires the path, profile-path, paired-comparison and summary files to be byte-identical to `final_research/rq2_synthetic_v2/execution/` (5.37 reversed pairs for B1, 0 for B3 and P, Priority changes the order in 86 of 100 profiles). A few seconds.
- **Classical prediction (RQ1, Table 6).** If `research_plan/assistments/derived/candidate_kt_dataset.csv` exists with the expected SHA-256 ([RQ1](rq1/README.md)), the four classical models are refitted on train and validation with the frozen settings and scored once on the test split; AUC, log loss, Brier score, RMSE and accuracy are compared with `final_research/rq1/final_run/model_metrics.csv` (tolerance 1e-4). The deep models (GPU) and the language-model baselines (paid provider calls) are not rerun.
- **Simulation (Tables 8, 10, S6 and S1).** Each condition is regenerated at master seed 20261014 with the frozen producer functions: 20 graph draws x 4 replications x 20 learners x 7 policies. The per-condition policy means are compared with `DESCRIPTIVE_98_CELL_POLICY_SUMMARY.csv`, H01-H16 (effect, 95% interval, Holm p) and the exploratory classes are recomputed with `simulation_v2/statistics.py` and compared with `FROZEN_ANALYSIS_EVIDENCE.json` (relative tolerance 1e-12), and with `--cells all` the number of conditions in which P - G-M is negative must be 97.

**Recorded run of this script (23 November 2026).** Windows 10, six-core CPU, five worker processes, Python 3.12.10, NumPy 2.4.6, SciPy 1.18.0, pandas 3.0.3, scikit-learn 1.9.0. `--cells all` took 52 minutes and all 885 compared values agreed: the 860 simulation values (686 policy means, 98 P - G-M differences, H01-H16 effects, intervals and Holm p, 12 exploratory effects) were bit-identical to the recorded ones; P - G-M was negative in 97 of 98 conditions; the four RQ2 files were byte-identical; and the RQ1 metrics of the global prior, skill prior and BKT were identical, while PFA differed by at most 6.3e-5 (accuracy), as expected from the SciPy version noted below. The default run (10 conditions, including the RQ1 refit) took 10 minutes, and its 171 compared values all agreed. The RQ2 runner checks the SHA-256 of the original question-concept mapping file; the public copy differs from it only in one redacted machine path (`packPath`), so the script supplies the hash of the public copy, and the regenerated outputs otherwise match.

**Noise-pairing sensitivity (23 November 2026).** `research_audit/revision_noise_pairing_2026_11_23/` holds the protocol (fixed before the run), the runner, the raw results and `FINDINGS.md`. It reruns the 98 conditions with the transition disturbance keyed by concept instead of step, and with no draw shared between policies. The prespecified robustness criterion was not met by either key (H11, H13 or H15 change; P - G-M negative in 98 and 91 of 98 conditions); see `FINDINGS.md`. Run with `python -B -m research_audit.revision_noise_pairing_2026_11_23.runner run` (about 45 minutes on five workers).

## Inputs and replay boundaries

No ASSISTments response rows are distributed. Follow [RQ1 download/derivation instructions](rq1/README.md). Expected derived CSV SHA-256: `0f5314ef183a7fe480f9d6f577c6a1261c48f7215827ba6388b2b0fcdb944502`. `assign_learner_splits` is in `research_plan/assistments/analyze_dataset.py` (seed 20260818). The requested `split_manifest.json` and five-split `split_assignments.json` retain pseudonymous benchmark learner membership, without names or response histories.

Decision graph SHA-256: `baa46bb6dd54ac09a28dd5ea82d4745da86167a8433969bcc6d53b3a371b7769`, as pinned in `simulation_v2/gate_p_preflight.py`. The graph and the 39-file frozen protocol snapshot are unchanged. RQ2 profiles are synthetic (generator seed 20260901). Reviewer biography/attestation columns are omitted; decisions retain pseudonymous IDs.

Summary files support inspection of every reported result without large checkpoints, and `reproduce_main_results.py` regenerates the main results from source (section above). Refitting the predictive models needs independently obtained ASSISTments data. The original write-once launchers keep their historical source, runtime and launch-authorization guards and are kept as records of how the reported runs were made; they are bound to the original machine and are not the route for a new run. Machine paths now use relative `artifacts/` paths. Do not overwrite summaries or relabel new results as historical receipts.

LLM prompt, normalization and scoring code and paired metric summaries are included; raw responses, request caches, credentials and learner-level provider panels are excluded. Re-querying providers is not offline replay and cannot guarantee historical outputs. No provider call was made.

## Recorded runtimes and deviations

| Run | Timing recorded in source | Evidence |
| --- | --- | --- |
| Original 98 conditions / 7840 checkpoints | Prior 12-hour window ended before final content verification; not an end-to-end runtime claim | `research_audit/simulation_v2_final/01_EXECUTION_REPORT.md` |
| DKT CPU | 374.47857427597046 wall seconds; 736.828125 CPU seconds; test 13.135581016540527 seconds | `research_audit/revision_dkt_2026_11_16/RESULTS.json` |
| AKT CPU / GKT CPU | Stopped; 30-epoch CPU projections 19363.642986 / 66635.64690420561 seconds, excluding validation | Same result JSON and runtime projection files |
| AKT GPU | 24 epochs, 580.0930895805359 wall seconds; 30-epoch projection 784.2692255973816 seconds | `research_audit/revision_dkt_2026_11_16/RESULTS_GPU_2.json` |
| GKT GPU | 30-epoch projection 75689.38673257828 seconds; no completed test score | Same result JSON |
| Nine-profile factorial | Approximately 94 minutes inferred from freeze/completion timestamps; not captured full stdout | `research_audit/reviewer12_ext2_2026_11_13/PROTOCOL.md` |
| Dependence/heterogeneity extension | Estimated 3.884028 hours including margin | Same protocol |
| Privileged reference | Estimated 2.9948190537591777 hours | `research_audit/reviewer12_ext3_2026_11_13/LAUNCH.json` |
| Weight validation / held-out | 23:05:06–23:18:27 / 23:23:28–23:34:02, source local timestamps | `research_audit/pds_weight_extension_2026_11_11/RUN_LOG.md` |

GPU training-parity deviation: the registered 1e-5 absolute tolerance failed (DKT validation log-loss difference 0.000505950069). Later fixed-weight inference agreement was below 1e-6; continuation is a recorded deviation, not a passed training-parity check. See the deep preregistrations, `dkt_gpu_parity.json`, `diag_dkt_inference_parity.json` and `RESULTS_GPU_2.json`.

The earlier pooled-only SciPy refit check changed PFA metrics by at most **6.3e-5**; global prior, skill prior and BKT reproduce to six decimals. See `research_audit/revision_splits_2026_11_16/RESULTS_SPLITS.json` and `reproduction/classical_20260818/`. The full reproduction script `reproduce_all.py` also compares the per-learner and per-skill macro metrics: four PFA macro-skill values differ by at most 0.000383 (macro skill RMSE 0.451713 against 0.451556), without changing any ordering; see `REPRODUCTION_REPORT.md`.

## Manuscript tables

Definitions and computed results are distinguished below. Tables 1–2 are narrative synthesis, Table A1 (Appendix A) an analytic power illustration. Supplementary S1–S4 Markdown snapshots are under `outputs/ijcs_reviewer12_r3_2026_11_13/`; S5 is under `outputs/ijcs_v2_2026_11_16/`. Machine-readable index: [TABLE_MAP.csv](TABLE_MAP.csv).

| Table | Content | Producer or definition | Recorded result |
|---|---|---|---|
| 1 | Component/contribution inventory | Editorial synthesis<br>no computation | RQ1, RQ2 and simulation protocols indexed in README |
| 2 | Prior-approach comparison | Literature synthesis<br>no numerical benchmark | Manuscript references<br>not a computed table |
| 3 | Data and units | research_plan/final_experiments/rq1_orchestrator.py<br>research_plan/final_experiments/rq2_synthetic_v2_execution.py<br>simulation_v2/experiment.py | final_research/rq1/data_validation.json<br>final_research/rq2_synthetic_v2/execution/execution_summary.json<br>research_audit/phase_02_frozen/EXPERIMENT_MANIFEST.json |
| 4 | Seven policies | simulation_v2/policies.py | research_audit/phase_02_frozen/PARAMETER_AND_SEED_MANIFEST.json |
| 5 | Simulation parameters | simulation_v2/learner.py<br>simulation_v2/transition.py<br>simulation_v2/estimation.py | research_audit/phase_02_frozen/PARAMETER_AND_SEED_MANIFEST.json |
| 6 | Predictive models | research_plan/final_experiments/rq1_orchestrator.py<br>research_audit/revision_dkt_2026_11_16/assemble_results.py<br>research_audit/revision_dkt_2026_11_16/finalize_gpu_2.py | final_research/rq1/final_run/model_metrics.csv<br>research_audit/revision_dkt_2026_11_16/RESULTS.json<br>research_audit/revision_dkt_2026_11_16/RESULTS_GPU_2.json |
| 7 | Provider-valid paired prediction | research_plan/final_experiments/rq1_llm_paper_closure.py | final_research/rq1_llm_baseline/paper_ready_step12n/RQ1_LLM_FINAL_PREDICTIVE_TABLE.csv |
| 8 | H01-H16 estimates, tests and bootstrap intervals | simulation_v2/statistics.py<br>research_audit/simulation_v2_final/run_frozen_analysis.py | research_audit/simulation_v2_secondary_analysis/H01_H16_REPRODUCTION.csv<br>research_audit/simulation_v2_final/FROZEN_ANALYSIS_EVIDENCE.json |
| 9 | Dependence sweep | research_audit/reviewer12_ext2_2026_11_13/runner.py | research_audit/reviewer12_ext2_2026_11_13/CELL_RESULTS.csv |
| 10 | Full-grid Priority contrast | research_audit/simulation_v2_secondary_analysis/audit_and_contrasts.py | research_audit/simulation_v2_secondary_analysis/FROZEN_GRID_DESCRIPTIVE_CONTRASTS.csv |
| 11 | Privileged reference attained shares | research_audit/reviewer12_ext3_2026_11_13/analysis.py | research_audit/reviewer12_ext3_2026_11_13/FAMILY_SUMMARY.csv<br>research_audit/reviewer12_ext3_2026_11_13/SHARE_RESULTS.csv |
| 12 | Selected learner illustrations | outputs/ijcs_reviewer12_r3_2026_11_13/pass12_cases.py<br>research_plan/final_experiments/rq2_case_study_evidence.py | outputs/ijcs_reviewer12_r3_2026_11_13/PASS12_CASES.json<br>final_research/rq2_synthetic_v2/execution/detailed_cases/ |
| A1 | Readiness multiplier | simulation_v2/transition.py (readiness raised to gamma<br>analytic illustration) | research_audit/phase_02_frozen/source_snapshot/phase_02a/03_TRANSITION_FAMILIES.md |
| S1 | Complete supplementary results | research_audit/simulation_v2_secondary_analysis/audit_and_contrasts.py | research_audit/simulation_v2_secondary_analysis/FROZEN_GRID_DESCRIPTIVE_CONTRASTS.csv |
| S2 | Complete supplementary results | research_audit/reviewer12_ext2_2026_11_13/runner.py | research_audit/reviewer12_ext2_2026_11_13/CELL_RESULTS.csv (Part A) |
| S3 | Complete supplementary results | research_audit/reviewer12_ext2_2026_11_13/runner.py | research_audit/reviewer12_ext2_2026_11_13/CELL_RESULTS.csv (Part B)<br>PROFILE_RESULTS.csv<br>FACTORIAL_EFFECTS.csv |
| S4 | Complete supplementary results | research_audit/reviewer12_ext3_2026_11_13/analysis.py | research_audit/reviewer12_ext3_2026_11_13/CELL_RESULTS.csv<br>SHARE_RESULTS.csv<br>FAMILY_SUMMARY.csv |
| S5 | Complete supplementary results | research_audit/revision_splits_2026_11_16/finalize_splits.py<br>outputs/ijcs_v2_2026_11_16/build_supplement_s5.py | research_audit/revision_splits_2026_11_16/RESULTS_SPLITS.json |
| S6 | Four-cell exploratory policies | research_audit/simulation_v2_final/summarize_verified_outcomes.py | research_audit/simulation_v2_final/DESCRIPTIVE_98_CELL_POLICY_SUMMARY.csv |
| S7 | Sensitivity coverage | Design synthesis: simulation_v2/experiment.py and extension design functions | research_audit/phase_02_frozen/EXPERIMENT_MANIFEST.json<br>research_audit/reviewer12_ext2_2026_11_13/DESIGN.json<br>research_audit/reviewer12_ext3_2026_11_13/DESIGN.json |
| S8 | Nine-profile factorial | research_audit/reviewer12_robustness_2026_11_12/summarize_factorial.py<br>research_audit/reviewer12_robustness_2026_11_12/hierarchical_bootstrap.py | research_audit/reviewer12_robustness_2026_11_12/results/PROFILE_SUMMARY.csv<br>research_audit/reviewer12_robustness_2026_11_12/results/BOOTSTRAP_PROFILE_CI.csv |
| S9 | Reference gap decomposition | research_audit/reviewer12_ext3_2026_11_13/analysis.py | research_audit/reviewer12_ext3_2026_11_13/FAMILY_SUMMARY.csv<br>research_audit/reviewer12_ext3_2026_11_13/DESCRIPTIVE_SUMMARY.json |
| S10 | Validation weight sweep | research_audit/pds_weight_extension_2026_11_11/selection.py<br>research_audit/pds_fine_grid_2026_11_12/offline_development.py | research_audit/pds_weight_extension_2026_11_11/results/selection.json<br>research_audit/pds_fine_grid_2026_11_12/DEVELOPMENT_RESULT.json |
| S11 | Heterogeneity half-fraction | research_audit/reviewer12_ext2_2026_11_13/runner.py | research_audit/reviewer12_ext2_2026_11_13/PROFILE_RESULTS.csv<br>research_audit/reviewer12_ext2_2026_11_13/CELL_RESULTS.csv |

## Numeric claim groups

Repeated abstract/conclusion figures map to the same evidence as these sections. Groups follow calculations and sources, rather than treating repeated numbers as independent experiments. [CLAIM_MAP.csv](CLAIM_MAP.csv) also identifies associated tables. No causal or real-learner outcome reproduction is claimed.

| Location | Numeric claim group | Producer | Recorded result |
| --- | --- | --- | --- |
| 3.2<br>4.1<br>5.1 | Dataset counts, split sizes, hashes, model bounds, clipping and metrics | research_plan/final_experiments/rq1_methods.py<br>research_plan/final_experiments/rq1_training.py<br>research_plan/assistments/analyze_dataset.py | final_research/rq1/data_validation.json<br>final_research/rq1/split_manifest.json<br>final_research/rq1/final_run/ |
| 3.2<br>5.1 | Deep pooled/macro metrics, seed ranges and SDs, split gains and ranges, paired bootstrap, runtime/parity checks | research_audit/revision_dkt_2026_11_16/finalize_seeds.py<br>research_audit/revision_splits_2026_11_16/finalize_splits.py | research_audit/revision_dkt_2026_11_16/RESULTS_SEEDS.json<br>paired_learner_bootstrap.json<br>diag_dkt_inference_parity.json<br>dkt_gpu_parity.json<br>research_audit/revision_splits_2026_11_16/RESULTS_SPLITS.json |
| 3.3<br>5.2<br>7 | 28 concepts, 29 hard/5 support, 29/32 graph agreement, mapping and difficulty agreement | research_plan/final_experiments/rq2_pre_adjudication.py<br>research_plan/final_experiments/rq2_review_workflow.py | final_research/rq2/review/results/pre_adjudication_agreement.md<br>final_research/rq2/adjudicated/ |
| 5.1 | LLM valid-row denominators, paired AUC/calibration, operational reliability | research_plan/final_experiments/rq1_llm_paper_closure.py | final_research/rq1_llm_baseline/paper_ready_step12n/RQ1_LLM_FINAL_PREDICTIVE_TABLE.csv<br>RQ1_LLM_FINAL_OPERATIONAL_TABLE.csv |
| 5.2 | 100 profiles/14800 scored responses<br>zero violations, B1 mean 5.37<br>86/100 order changes<br>weight structure | research_plan/final_experiments/rq2_synthetic_v2_execution.py<br>research_plan/final_experiments/rq2_path_semantics_audit.py<br>research_plan/final_experiments/rq2_step06_sensitivity.py | final_research/rq2_synthetic_v2/execution/execution_summary.json<br>audit/<br>sensitivity/ |
| 5.3<br>5.4 | H01-H16, Holm, four exploratory cells, 97/98 negative and condition-family counts | research_audit/simulation_v2_final/run_frozen_analysis.py<br>research_audit/simulation_v2_secondary_analysis/audit_and_contrasts.py | research_audit/simulation_v2_final/FROZEN_ANALYSIS_EVIDENCE.json<br>research_audit/simulation_v2_secondary_analysis/FROZEN_GRID_DESCRIPTIVE_CONTRASTS.csv |
| 5.3<br>5.5 | Dependence sign brackets<br>nine-profile counts, F04 exceptions and intervals<br>joint heterogeneity counts | research_audit/reviewer12_ext2_2026_11_13/runner.py<br>research_audit/reviewer12_robustness_2026_11_12/hierarchical_bootstrap.py | research_audit/reviewer12_ext2_2026_11_13/DESCRIPTIVE_SUMMARY.json<br>research_audit/reviewer12_robustness_2026_11_12/results/ |
| 5.6<br>Supplementary Note S6.3 | Reference ranges, attained-share ratios, gap decomposition and graph-treatment values | research_audit/reviewer12_ext3_2026_11_13/analysis.py | research_audit/reviewer12_ext3_2026_11_13/DESCRIPTIVE_SUMMARY.json<br>FAMILY_SUMMARY.csv<br>SHARE_RESULTS.csv |
| 6.5 | Illustrative paths, noisy individual gains, response probabilities, mean true-weak count | outputs/ijcs_reviewer12_r3_2026_11_13/pass12_cases.py | outputs/ijcs_reviewer12_r3_2026_11_13/PASS12_CASES.json |
| Appendix A | Readiness powers, coefficient bound 0.2688, 98/38/60 conditions, E80/G20, graph-edit burdens and unique draws | simulation_v2/experiment.py<br>simulation_v2/graph.py<br>simulation_v2/transition.py | research_audit/phase_02_frozen/EXPERIMENT_MANIFEST.json<br>PARAMETER_AND_SEED_MANIFEST.json<br>research_audit/phase_02c_gate_p/13_PREEXECUTION_MANIFEST.json |
| Supplementary Note S6.4 | Weight validation/heldout, fine/microgrid and negative-weight development replay | research_audit/pds_weight_extension_2026_11_11/runner.py<br>research_audit/pds_microgrid_2026_11_12/offline_development.py<br>research_audit/readiness_rank_2026_11_12/ | research_audit/pds_weight_extension_2026_11_11/results/<br>research_audit/pds_fine_grid_2026_11_12/DEVELOPMENT_RESULT.json<br>research_audit/pds_microgrid_2026_11_12/DEVELOPMENT_RESULT.json<br>research_audit/readiness_rank_2026_11_12/ |
| Supplementary Notes S6.2 and S6.5 | One-factor signs, factorial eta-by-discrimination, h main effects, aliased interactions, 78/80 sign agreement | research_audit/reviewer12_robustness_2026_11_12/hierarchical_bootstrap.py<br>research_audit/reviewer12_ext2_2026_11_13/runner.py | research_audit/reviewer12_robustness_2026_11_12/results/BOOTSTRAP_INTERACTION_CI.csv<br>research_audit/reviewer12_ext2_2026_11_13/FACTORIAL_EFFECTS.csv<br>PRIOR_SIGN_COMPARISON.csv |

## License

Code is released under the MIT License ([LICENSE](LICENSE)). The prerequisite graph, question–concept mapping, synthetic profiles and recorded result files are released under CC BY 4.0 ([LICENSE-DATA.md](LICENSE-DATA.md)). ASSISTments response data are not redistributed; obtain them from the original source. Third-party model code is listed in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
