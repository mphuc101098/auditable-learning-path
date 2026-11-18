# Simulation V2 research backup verification

Status: `TWO_BACKUP_VERSIONS_AND_PO01_VERIFIED`.

The reviewed production finalization verified all 7,840 checkpoint bytes and receipts in each of v1/v2, then committed both completion markers before the local marker. Zero `.pending` files were observed. Both backups share the . physical disk; they are not independent off-volume disaster recovery.

Backup v1 completion marker SHA256: `17dbe4c0376b9ea35a79ca03b3eb7eff10adc2daa28004fdbb6a50445c1835d0`.

Backup v2 completion marker SHA256: `17dbe4c0376b9ea35a79ca03b3eb7eff10adc2daa28004fdbb6a50445c1835d0`.

PO-01 statistical handoff: the reviewed production runner called `analysis_handoff_sha256()` and exited 0. The independent read-only analysis call returned `17dbe4c0376b9ea35a79ca03b3eb7eff10adc2daa28004fdbb6a50445c1835d0` and then completed H01-H16. The three completion-marker bytes are identical. Backup v1/v2 are separate immutable versions on the same . volume, not independent physical-site backups.
