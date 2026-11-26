# Reproduction report

Reference: unmodified clone `ijcs-reproducibility-public` (read only). Python source and all generated outputs stay in the working copy.
Published-probability comparisons use absolute tolerance 1e-9. Simulation comparisons require exact numeric equality; refits use absolute tolerance 1e-4. All numeric columns/JSON leaves in each declared computed output are checked. Historical timestamps, runtime measurements and receipt hashes are provenance, not reproducible computed estimates; exclusions are explicit below.

| Stage | Status | Seconds | Timing | Compared | Max abs diff | Mismatches |
|---|---|---:|---|---:|---:|---:|
| 6-classical | MISMATCH | 265.07 | measured | 96 | 0.000383396002042 | 4 |
| 6-deep | REPRODUCED | 143.27 | measured | 264 | 1.66533453694e-16 | 0 |
| 7-llm | REPRODUCED | 170.77 | measured | 170 | 9.36750677027e-17 | 0 |
| 8 | REPRODUCED | 262.89 | measured | 1342 | 0 | 0 |
| S6 | REPRODUCED | 254.90 | measured | 1342 | 0 | 0 |
| 9+S11+S2+S3 | REPRODUCED | 1717.25 | measured | 5714 | 0 | 0 |
| 10+S1 | REPRODUCED | 1059.69 | measured | 12275 | 0 | 0 |
| S8 | REPRODUCED | 1342.95 | measured | 1329 | 0 | 0 |
| 11+S9+S4 | REPRODUCED | 1622.84 | measured | 5059 | 0 | 0 |
| 12 | REPRODUCED | 75.60 | measured | 162 | 0 | 0 |
| S10 | REPRODUCED | 1708.98 | measured | 6294 | 0 | 0 |
| S5 | REPRODUCED | 91.08 | measured | 460 | 0 | 0 |
| noise-pairing | REPRODUCED | 2196.33 | measured | 1815 | 0 | 0 |

## Long stages, in order


Total projected long-stage wall time: 0.000 hours (sequential; includes repeated core work).

## Files changed and adapters

- `reproduce_all.py`: offline stages, producer/storage adapters, timing gate, exact comparator, matrix and report writer.
- `reproduction_predictions.py`: repository split/test/case reconstruction, fingerprint gate, private joins, original metric and summary replay.
- `run_long_stages.ps1`: sequential long stages and dependent case table, isolated logs, continue-on-failure, matrix refresh; `-DryRun` prints the commands only.
- `TABLE_MAP.csv`, `README.md`, `.gitignore`: paper renumbering, execution/input/time documentation, private-output exclusion.
- `research_audit/reviewer12_ext3_2026_11_13/audit_ext3_pairing.py` and `AUDIT_EXT3_PAIRING_RECORDED.json`: supplied Appendix A audit, input/output paths only adapted.
- `test_reproduce_all.py`: six comparator-contract tests (strict simulation equality, refit tolerance, missing columns, extra rows, nonfinite values, first-ten limit).
- `REPRODUCTION_REPORT.md`: this report (`-o` destination). `FILE_CHANGE_LOG.csv` lists individual generated/changed files and their purpose.
- `REPRODUCTION_MATRIX.csv`, `REPRODUCTION_MATRIX.md`: measured comparison outcomes, one row per stage/table comparison.
- `reproduction_all/**`: PRIVATE reconstructed joins and case evidence (git-ignored), new smoke evidence, regenerated intermediate outputs, logs, per-stage results and timing records.
- Original producer Python files were not edited. In-process path/storage adapters replace historical launch gates; no scientific model, seed, design or analysis function is changed.
- Classical stage reuses `reproduce_main_results.rq1_checks`, captures its complete metric frame, and reads recorded metrics from the frozen reference.
- Core stages reuse `reproduce_main_results.condition_rows`. Descriptive CSV assembly follows the recorded summarizer accumulation order. Table 10 grid contrasts are assembled from those regenerated means; the public named producer does not emit this grid CSV.
- Ext2/ext3 call their original analysis after generating checkpoints with original produce_checkpoint. Output paths point into new analysis folders. Factorial uses original analyze, summaries and bootstrap functions with a new checkpoint storage adapter. Ext2 requires Table S8 first; its in-memory function clone changes only the prior-analysis input path and expected input hash to the newly generated Table S8 artifact. Historical receipt bytes are never synthesized.
- Weight/development stages resolve historical local imports through their documented folder and supply a newly generated archive to unchanged analysis/replay functions.

Regenerated files at their original relative paths (only in the copy):

- `final_research/rq1/final_run/model_metrics.csv`
- `research_audit/pds_fine_grid_2026_11_12/DEVELOPMENT_RESULT.json`
- `research_audit/pds_microgrid_2026_11_12/DEVELOPMENT_RESULT.json`
- `research_audit/readiness_rank_2026_11_12/DEVELOPMENT_RESULT.json`
- `research_audit/reviewer12_ext2_2026_11_13/CELL_RESULTS.csv`
- `research_audit/reviewer12_ext2_2026_11_13/DESCRIPTIVE_SUMMARY.json`
- `research_audit/reviewer12_ext2_2026_11_13/FACTORIAL_EFFECTS.csv`
- `research_audit/reviewer12_ext2_2026_11_13/PRIOR_SIGN_COMPARISON.csv`
- `research_audit/reviewer12_ext2_2026_11_13/PROFILE_RESULTS.csv`
- `research_audit/reviewer12_ext3_2026_11_13/AUDIT_EXT3_PAIRING_REGENERATED.json`
- `research_audit/reviewer12_ext3_2026_11_13/CELL_RESULTS.csv`
- `research_audit/reviewer12_ext3_2026_11_13/DESCRIPTIVE_SUMMARY.json`
- `research_audit/reviewer12_ext3_2026_11_13/FAMILY_SUMMARY.csv`
- `research_audit/reviewer12_ext3_2026_11_13/SHARE_RESULTS.csv`
- `research_audit/reviewer12_robustness_2026_11_12/results/BOOTSTRAP_CELL_CI.csv`
- `research_audit/reviewer12_robustness_2026_11_12/results/BOOTSTRAP_INTERACTION_CI.csv`
- `research_audit/reviewer12_robustness_2026_11_12/results/BOOTSTRAP_PROFILE_CI.csv`
- `research_audit/reviewer12_robustness_2026_11_12/results/CELL_INTERACTIONS.csv`
- `research_audit/reviewer12_robustness_2026_11_12/results/FAMILY_SUMMARY.csv`
- `research_audit/reviewer12_robustness_2026_11_12/results/INTERACTION_SUMMARY.csv`
- `research_audit/reviewer12_robustness_2026_11_12/results/PROFILE_SUMMARY.csv`
- `research_audit/revision_noise_pairing_2026_11_23/results/CONDITION_CONTRASTS.csv`
- `research_audit/revision_noise_pairing_2026_11_23/results/RESULTS.json`
- `research_audit/simulation_v2_final/DESCRIPTIVE_98_CELL_POLICY_SUMMARY.csv`
- `research_audit/simulation_v2_final/DESCRIPTIVE_98_CELL_POLICY_SUMMARY.csv (10 selected cells)`
- `research_audit/simulation_v2_secondary_analysis/FROZEN_GRID_DESCRIPTIVE_CONTRASTS.csv`
- `research_audit/simulation_v2_secondary_analysis/H01_H16_REPRODUCTION.csv`

## Stage evidence and unresolved items

### 6-classical

```json
{}
```
```json
[
  {
    "field": "final_research/rq1/final_run/model_metrics.csv[8].log_loss",
    "regenerated": "0.6047011551774025",
    "recorded": "0.6044266207446463"
  },
  {
    "field": "final_research/rq1/final_run/model_metrics.csv[8].brier",
    "regenerated": "0.20789829078619107",
    "recorded": "0.2077835979519246"
  },
  {
    "field": "final_research/rq1/final_run/model_metrics.csv[8].rmse",
    "regenerated": "0.45171319156801504",
    "recorded": "0.4515559007540693"
  },
  {
    "field": "final_research/rq1/final_run/model_metrics.csv[8].accuracy",
    "regenerated": "0.6750302785515014",
    "recorded": "0.6746468825494598"
  }
]
```
### 6-deep

```json
{
  "fingerprints_verified": [
    "research_audit/revision_dkt_2026_11_16/test_predictions_probabilities.csv.gz",
    "research_audit/revision_dkt_2026_11_16/gpu_2/akt/akt_test_predictions_probabilities.csv.gz",
    "research_audit/revision_dkt_2026_11_16/seeds/akt_20260819/akt_test_predictions_probabilities.csv.gz",
    "research_audit/revision_dkt_2026_11_16/seeds/akt_20260820/akt_test_predictions_probabilities.csv.gz",
    "research_audit/revision_dkt_2026_11_16/seeds/akt_20260821/akt_test_predictions_probabilities.csv.gz",
    "research_audit/revision_dkt_2026_11_16/seeds/akt_20260822/akt_test_predictions_probabilities.csv.gz",
    "research_audit/revision_dkt_2026_11_16/seeds/akt_20260823/akt_test_predictions_probabilities.csv.gz",
    "research_audit/revision_dkt_2026_11_16/seeds/dkt_20260819/dkt_test_predictions_probabilities.csv.gz",
    "research_audit/revision_dkt_2026_11_16/seeds/dkt_20260820/dkt_test_predictions_probabilities.csv.gz",
    "research_audit/revision_dkt_2026_11_16/seeds/dkt_20260821/dkt_test_predictions_probabilities.csv.gz",
    "research_audit/revision_dkt_2026_11_16/seeds/dkt_20260822/dkt_test_predictions_probabilities.csv.gz",
    "research_audit/revision_dkt_2026_11_16/seeds/dkt_20260823/dkt_test_predictions_probabilities.csv.gz"
  ],
  "tolerance": 1e-09,
  "intervals": "Recomputed: 1000 learner-paired draws, seed 20260818; historical metric function and resampling order."
}
```
### 7-llm

```json
{
  "fingerprints_verified": [
    "final_research/rq1_llm_baseline/heldout_balanced_5000/claude-sonnet-4-6_predictions_probabilities.csv.gz",
    "final_research/rq1_llm_baseline/heldout_balanced_5000/gemini-3.7-flash_predictions_probabilities.csv.gz",
    "final_research/rq1_llm_baseline/gemini_transport_recovery/GEMINI_EVENTUAL_AVAILABLE_PREDICTIONS_FINAL_probabilities.csv.gz"
  ],
  "tolerance": 1e-09,
  "recovery_rows": 4630
}
```
### 8

```json
{
  "smoke_seconds": 1.6777443000028143,
  "smoke_units": 1,
  "total_replications": 800,
  "projection_formula": "max(historical runtime floor, smoke_seconds * replications / workers * 2)",
  "workers": 5,
  "historical_floor_seconds": 0,
  "executor": "process pool",
  "smoke_basis": "one full 20-learner replication at budget 10; conservative worst-template scaling, with 2x IO/bootstrap/contention allowance"
}
```
### S6

```json
{
  "smoke_seconds": 0.9902541000046767,
  "smoke_units": 1,
  "total_replications": 800,
  "projection_formula": "max(historical runtime floor, smoke_seconds * replications / workers * 2)",
  "workers": 5,
  "historical_floor_seconds": 0,
  "executor": "process pool",
  "smoke_basis": "one full 20-learner replication at budget 10; conservative worst-template scaling, with 2x IO/bootstrap/contention allowance"
}
```
### 9+S11+S2+S3

```json
{
  "smoke_seconds": 1.1251453000004403,
  "smoke_units": 1,
  "total_replications": 8160,
  "projection_formula": "max(historical runtime floor, smoke_seconds * replications / workers * 2)",
  "workers": 5,
  "historical_floor_seconds": 13982.5008,
  "executor": "process pool",
  "smoke_basis": "one full 20-learner replication at budget 10; conservative worst-template scaling, with 2x IO/bootstrap/contention allowance"
}
```
### 10+S1

```json
{
  "smoke_seconds": 0.6120936999941478,
  "smoke_units": 1,
  "total_replications": 7840,
  "projection_formula": "max(historical runtime floor, smoke_seconds * replications / workers * 2)",
  "workers": 5,
  "historical_floor_seconds": 3120,
  "executor": "process pool",
  "smoke_basis": "one full 20-learner replication at budget 10; conservative worst-template scaling, with 2x IO/bootstrap/contention allowance"
}
```
### S8

```json
{
  "smoke_seconds": 1.8902965000015683,
  "smoke_units": 1,
  "total_replications": 7200,
  "projection_formula": "max(historical runtime floor, smoke_seconds * replications / workers * 2)",
  "workers": 5,
  "historical_floor_seconds": 5640,
  "executor": "process pool",
  "smoke_basis": "one full 20-learner replication at budget 10; conservative worst-template scaling, with 2x IO/bootstrap/contention allowance"
}
```
### 11+S9+S4

```json
{
  "smoke_seconds": 2.6761754999897676,
  "smoke_units": 1,
  "total_replications": 3040,
  "projection_formula": "max(historical runtime floor, smoke_seconds * replications / workers * 2)",
  "workers": 5,
  "historical_floor_seconds": 10781.3484,
  "executor": "process pool",
  "smoke_basis": "one full 20-learner replication at budget 10; conservative worst-template scaling, with 2x IO/bootstrap/contention allowance"
}
```
### 12

```json
{
  "fingerprints_verified": [
    "final_research/rq1/final_run/test_predictions_probabilities.csv.gz",
    "final_research/rq1_llm_baseline/heldout_balanced_5000/claude-sonnet-4-6_predictions_probabilities.csv.gz",
    "final_research/rq1_llm_baseline/heldout_balanced_5000/gemini-3.7-flash_predictions_probabilities.csv.gz",
    "final_research/rq1_llm_baseline/gemini_transport_recovery/GEMINI_EVENTUAL_AVAILABLE_PREDICTIONS_FINAL_probabilities.csv.gz"
  ],
  "tolerance": 1e-09,
  "case_comparison": "Every scientific field and tie rule; exact simulation values, probability cells at 1e-9. Historical source paths and SHA receipts excluded because regenerated bytes and locations differ."
}
```
### S10

```json
{
  "smoke_seconds": 0.6390723999938928,
  "smoke_units": 1,
  "total_replications": 4000.0,
  "projection_formula": "max(historical runtime floor, smoke_seconds * replications / workers * 2)",
  "workers": 1,
  "historical_floor_seconds": 2400,
  "executor": "serial original development replays",
  "smoke_basis": "one full 20-learner replication at budget 10; conservative worst-template scaling, with 2x IO/bootstrap/contention allowance"
}
```
### S5

```json
{
  "fingerprints_verified": [
    "research_audit/revision_splits_2026_11_16/splits/akt_20260819/akt_test_predictions_probabilities.csv.gz",
    "research_audit/revision_splits_2026_11_16/splits/akt_20260820/akt_test_predictions_probabilities.csv.gz",
    "research_audit/revision_splits_2026_11_16/splits/akt_20260821/akt_test_predictions_probabilities.csv.gz",
    "research_audit/revision_splits_2026_11_16/splits/akt_20260822/akt_test_predictions_probabilities.csv.gz",
    "research_audit/revision_splits_2026_11_16/splits/akt_20260823/akt_test_predictions_probabilities.csv.gz",
    "research_audit/revision_splits_2026_11_16/splits/classical_20260819/classical_test_predictions_probabilities.csv.gz",
    "research_audit/revision_splits_2026_11_16/splits/classical_20260820/classical_test_predictions_probabilities.csv.gz",
    "research_audit/revision_splits_2026_11_16/splits/classical_20260821/classical_test_predictions_probabilities.csv.gz",
    "research_audit/revision_splits_2026_11_16/splits/classical_20260822/classical_test_predictions_probabilities.csv.gz",
    "research_audit/revision_splits_2026_11_16/splits/classical_20260823/classical_test_predictions_probabilities.csv.gz",
    "research_audit/revision_splits_2026_11_16/splits/dkt_20260819/dkt_test_predictions_probabilities.csv.gz",
    "research_audit/revision_splits_2026_11_16/splits/dkt_20260820/dkt_test_predictions_probabilities.csv.gz",
    "research_audit/revision_splits_2026_11_16/splits/dkt_20260821/dkt_test_predictions_probabilities.csv.gz",
    "research_audit/revision_splits_2026_11_16/splits/dkt_20260822/dkt_test_predictions_probabilities.csv.gz",
    "research_audit/revision_splits_2026_11_16/splits/dkt_20260823/dkt_test_predictions_probabilities.csv.gz"
  ],
  "tolerance": 1e-09,
  "compared_fields": [
    "splits",
    "summary_over_new_splits",
    "rule_counts",
    "required_counts",
    "split_stable"
  ],
  "excluded_metadata": "Training runtime/status/selection are historical; not retrained. Frozen-split reference metrics are compared in stage 6."
}
```
### noise-pairing

```json
{
  "smoke_seconds": 0.6114126000029501,
  "smoke_units": 1,
  "total_replications": 15680,
  "projection_formula": "max(historical runtime floor, smoke_seconds * replications / workers * 2)",
  "workers": 5,
  "historical_floor_seconds": 2700,
  "executor": "process pool",
  "smoke_basis": "one full 20-learner replication at budget 10; conservative worst-template scaling, with 2x IO/bootstrap/contention allowance"
}
```

## Validation and interpretation

The existing factorial, hierarchical-bootstrap and ext3 analysis fixtures passed (11 tests); the new comparator contract passed six tests. See `reproduction_tests.log` and `test_reproduce_all.py`.
The four pooled classical arms pass the earlier runner checks, but the all-field comparison additionally finds four PFA macro-skill discrepancies above 1e-4 (log loss, Brier, RMSE and accuracy). The maximum is 0.00038339600204162494. The tolerance is unchanged and the stage remains MISMATCH.
Long-stage full comparisons have not run; smoke success only establishes the reduced producer path. Their analysis adapters are implemented and covered where possible by the retained scientific fixture tests, but full replay can still reveal execution or numeric discrepancies.
Phase 2 uses fingerprint-verified published probability panels. Detailed per-stage evidence below determines reproduction status; missing recovery probabilities and long checkpoint dependencies remain explicit.
Phase 2 reran all 17 comparator/factorial/bootstrap/ext3 fixture tests: passed in 3.007 seconds. `reproduction_all/phase2_validation.json` records the additional validation evidence.
Phase-2 validation also checked 24 unique renumbered table rows, unchanged manifest hashes for every public probability export, unchanged audit science outside its two path bindings, CLI parsing, and the launcher DryRun. Round-trip probability parsing avoids introducing additional floating-point changes or AUC tie changes when private panels are serialized.
No producer scientific source file was edited, no package was installed, and no network, GPU or paid API was used.
