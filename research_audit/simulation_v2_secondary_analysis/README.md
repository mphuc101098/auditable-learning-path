# Simulation V2 secondary analysis

Read-only analysis of completed run `2834b46361280021aa9aaa9d9827c752367b3d60cf4111b00b5d67c08eb3737e`. This directory contains derivative scripts/tables and nine reports; it does not contain or overwrite the immutable research checkpoints, frozen statistical output, Paper or Thesis.

## Reproduction on the bound Windows host

From the `edtech-platform` repository root, using the pinned Python/NumPy/SciPy environment of the frozen run:

```powershell
python -B -m research_audit.simulation_v2_secondary_analysis.audit_and_contrasts
python -B -m research_audit.simulation_v2_secondary_analysis.mechanism_and_sensitivity
python -B -m research_audit.simulation_v2_secondary_analysis.executed_graph_validity
python -B -m research_audit.simulation_v2_secondary_analysis.graph_draw_heterogeneity
```

The scripts deliberately create derivative tables with exclusive `x` mode and refuse to overwrite existing derivative outputs. For an independent replay, use a fresh *copy of this analysis directory without the generated CSV/JSON outputs* and leave all frozen inputs untouched. The scripts expect the canonical completed archive at `artifacts/SimulationV2/runs/<run_id>/research-study`; a missing or SHA-mismatched input fails closed. `audit_and_contrasts.py` verifies the published run/output/source hashes and each focused checkpoint against the completion inventory; the other scripts repeat checkpoint and Graph-record SHA checks for the data they consume. The 98-cell sensitivity table is derived from the already verified, SHA256-bound frozen descriptive CSV and is explicitly descriptive.

## Outputs and claim classes

| Files | Meaning |
| --- | --- |
| `H01_H16_REPRODUCTION.csv`, `01_STATISTICAL_QA.md` | Reconstruction of the frozen confirmatory family; no new hypothesis definitions. |
| `BUDGET_INTERACTIONS.csv`, `02_BUDGET_INTERACTION.md` | Post-hoc paired difference-in-differences, descriptive intervals only. |
| `CORE_TRACE_MECHANISM.csv`, `WITHIN_BUDGET_PREFIX_OVERLAP.csv`, `CROSS_BUDGET_PREFIX.csv`, `03_POLICY_MECHANISM.md` | Archived action/path/readiness descriptions; no mediation claim. |
| `EXECUTED_GRAPH_VALIDITY.csv`, `MISMATCH_GRAPH_DRAW_EFFECTS.csv`, `CROSS_CONDITION_INTERACTIONS.csv`, `04_GRAPH_DEPENDENCE_AND_MISMATCH.md` | Decision/environment Graph distinction and heterogeneity. |
| `P_VS_B1_EXPLORATORY.csv`, `05_EXPLORATORY_P_VS_B1.md` | Direct post-hoc P-B1 comparison, no p values. |
| `FROZEN_GRID_DESCRIPTIVE_CONTRASTS.csv`, `06_SENSITIVITY_SYNTHESIS.md` | Learner-weighted descriptive differences across all 98 cells; not the H upper-unit estimand. |
| `07_RESEARCH_CONTRIBUTION.md`, `08_RESULTS_DISCUSSION_DRAFT.md`, `09_FINAL_DECISION.md` | Scientific interpretation for human review, not incorporated into manuscript. |
| `INPUT_AND_QA_BINDING.json`, `DERIVATIVE_SHA256_MANIFEST.csv` | Input identities and derivative artifact hashes. |

`DERIVATIVE_SHA256_MANIFEST.csv` intentionally omits itself to avoid self-hashing. No additional simulation run, external API call, study checkpoint or H01-H16 replacement was created.
