# Validation path-length incident

On 2026-11-11 the first validation launch used binding ID `a7bffcfee6dca63c827c0ae65ee38b2fae150e23f42006e33291415007dda583`. It committed only `PDS-VALIDATION-V2-001--g01--r01` to the . archive and then failed before the . checkpoint backup because the pending backup pathname exceeded Windows legacy path handling. The . binding and checkpoint, plus any partial . binding, are preserved unchanged as incomplete incident evidence. This run has no completion marker and is ineligible for selection or held-out analysis.

The corrected archive layout removes a repeated 64-character run ID from the backup path. The new source binding yields run ID `b477a3589c3b70b7c746b7dc43f74dd17a561361373ca98e0c452bc06e8f0c4b`. The new v1 checkpoint pathname is 182 characters, with a 191-character pending pathname. Both v1 and v2 are on ., while the new archive is on .. The corrected source freeze and 25 extension fixture tests passed before restarting. No checkpoint or learner from the incomplete run is copied into the new run.

The original frozen Simulation V2 archive and its backups were not modified by this extension.
