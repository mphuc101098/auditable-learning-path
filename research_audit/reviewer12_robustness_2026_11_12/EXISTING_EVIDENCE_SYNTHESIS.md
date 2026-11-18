# Reviewer robustness questions: evidence already available

Recorded 2026-11-12. This is a read-only synthesis, not a new experiment or a revision of the frozen H01-H16 family.

| Reviewer issue | Existing evidence | Defensible conclusion | Remaining gap |
| --- | --- | --- | --- |
| PDS coefficient | `../pds_weight_extension_2026_11_11/RESULT_AND_12_REVIEW_ITEMS.md` | Five weights were tested on ten focused synthetic settings. Zero was selected on validation; the prespecified 0.35 reference was below G-M on held-out. | No optimal real-learner coefficient; no claim beyond the tested grid. |
| P versus G-M over all conditions | `../../outputs/ijcs_scientific_response_2026_11_11/P_VS_GM_98_CELL_HIERARCHICAL_REPORT.md` and its paired CSV | P-G-M was negative in 97/98 cells; 82/98 unadjusted descriptive intervals lay wholly below zero. | Post-hoc comparison; not a new multiplicity-controlled H test. |
| Learning rate, heterogeneity, response discrimination | `../simulation_v2_secondary_analysis/06_SENSITIVITY_SYNTHESIS.md` and `FROZEN_GRID_DESCRIPTIVE_CONTRASTS.csv` | Sixty prespecified one-factor cells cover two levels each of eta, learner-rate width and discrimination. P-B3 was positive in these cells, while P-B1 was mixed. | No factorial interaction or transition-noise variation. |
| Prerequisite dependence and Graph mismatch | `../simulation_v2_secondary_analysis/04_GRAPH_DEPENDENCE_AND_MISMATCH.md`, `CROSS_CONDITION_INTERACTIONS.csv`, `MISMATCH_GRAPH_DRAW_EFFECTS.csv` | Strong/weak/no dependence and several exact/mismatched Graph modes were assessed. B3-B1 can reverse sign; mismatch results vary across Graph draws. | Graph variants are design-defined synthetic edits, not a representative sample of real Graph error. D03 expert validity is pending. |

The 98 cells are related design points, not 98 independent replications. Their descriptive intervals are unadjusted. Synthetic latent gain is not observed learning gain. The new experiment is limited to the missing factorial and transition-noise question; none of these source analyses will be rerun or overwritten.
