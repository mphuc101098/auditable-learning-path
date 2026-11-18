# Final Simulation V2 QA

Status: `PASS_WITH_SCIENTIFIC_LIMITATIONS`.

- Exact run ID and five installed source/control hashes matched the approved finalization preflight; frozen Gate F/V/P, 100 Graph records and original Graph SHA were checked before the restart.
- Production runner exit 0; finalization monitor had no alert. All five 7,840-file checkpoint/copy/receipt sets remained unchanged; zero failures and interrupted staging files were observed.
- Local, v1 and v2 completion markers have identical SHA256 `17dbe4c0376b9ea35a79ca03b3eb7eff10adc2daa28004fdbb6a50445c1835d0`.
- Independent PO-01 recheck and analysis-artifact full archive validation passed; H01-H16 and exploratory analysis exited 0. Write-once analysis artifact SHA256 `9fbef8d0865448453a0fb7047ad2433926ae605b6e82fd35bd32145a9fd7b74e`. The wrapper printed `ARCHIVE_FULL_INSPECT_PASSED` before PO-01, so that progress label is not treated as inspection evidence; the source is preserved unchanged for exact-run provenance.
- The exact result JSON has 16 hypotheses, 1,501 eligible paired learners per contrast, one Holm family and two preserved 4,000-draw hierarchical resampling plans. H11, H15 and H16 are non-significant after Holm; H16's unadjusted descriptive CI is not presented as familywise evidence.
- All 16 rounded Markdown effect, raw-p and Holm-p cells were checked against the exact JSON values; zero numeric mismatches were found at the stated display precision. Both bootstrap plan file SHA256 values match the evidence JSON.
- The descriptive CSV has 686 rows (98 cells x 7 policies) and represents 1,097,600 policy-outcome records. Each checkpoint byte SHA256 was compared with the frozen marker before aggregation. Missing primary outcomes were retained, not imputed.
- The historical 67-checkpoint installation remained separate; its 338-file saved SHA256 inventory was rechecked after finalization with 338 matches and zero mismatches.
- Scientific limits remain: synthetic transitions, D03 expert validity pending, no real learner outcome claim, two backups on one physical . volume, and no cross-machine bitwise equivalence proof.

Human scientific review is required before inserting the result prose into Paper or Thesis. Neither manuscript was modified.
