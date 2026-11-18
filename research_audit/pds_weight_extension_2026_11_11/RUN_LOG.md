# Extension execution ledger

Times are local Windows timestamps (Asia/Bangkok, UTC+7), taken from immutable artifact metadata; the terminal stream was not independently captured as a separate log file. This ledger quotes final command outputs and references raw checkpoint/receipt evidence rather than claiming to be a verbatim full stdout transcript.

| Event | Time | Evidence |
|---|---|---|
| First validation run failed on backup path length | Before 23:05 | `VALIDATION_PATH_INCIDENT.md`; one incomplete . checkpoint, no completion marker. |
| Corrected validation binding created | 23:05:06 | . `validation/binding.json`; source freeze checked. |
| Validation completed | 23:18:27 | 800/800 checkpoints; completion SHA256 `d4ee051a6aa4ee5c1ce074b51b9e494d0ed9d0c7cea5dd6b84e2e1c31abcdb3e`. |
| Selection frozen | 23:21:27 | Alpha 0; selection SHA256 `5bffee8bc1f08ae896720a462f2960bb043a99c227edf4307f925f266e4d2d62`. |
| Held-out binding created | 23:23:28 | Separate seed, source binding and selected-weight SHA. |
| Held-out completed | 23:34:02 | 800/800 checkpoints; completion SHA256 `29208254e59ae0418c578f68e9619669db638708355a472b45402d7ffcea3947`. |
| Held-out report committed | 23:37:06 | Alpha 0 minus G-M = 0; alpha 0.35 minus G-M = -0.000568682; report SHA256 `70012b858135e16e3a491dba3f0a60f7f5008d658547882855db338374f76adb`. |

Both runs used the exact command sequence in `README.md`. The validation command returned `committed=800`, `new_checkpoints=800`, status exit 0; the held-out command returned the same counts and exit 0. Analysis commands returned exit 0. The original Simulation V2 98-cell run was not restarted or modified.

Read-only replay in a fresh Python process rechecked nine extension source hashes and Gate F 39/39, then returned the same selection SHA256 `5bffee8bc1f08ae896720a462f2960bb043a99c227edf4307f925f266e4d2d62` and held-out report SHA256 `70012b858135e16e3a491dba3f0a60f7f5008d658547882855db338374f76adb`. No checkpoint was generated in this replay.

After replay, `selection.json`, `heldout_report.json` and the two corresponding `bootstrap_plan.json` files were copied to both . backup versions under their `analysis/` directories. All eight copy-vs-source SHA256 checks passed. These derived copies do not alter the . completion markers or selection binding.
