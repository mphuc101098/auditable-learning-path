# Local run evidence and limits

Recorded 2026-11-12 (Asia/Bangkok). This note is reconstructed from the verified local archive, filesystem timestamps and commands observed in the current Codex session; it is **not** a verbatim persisted terminal transcript.

| Check | Observed result |
| --- | --- |
| Pinned runtime | Python 3.12.10, NumPy 2.4.6, SciPy 1.18.0, PCG64 |
| Frozen integrity | 39 Gate F entries, 14 reviewed scientific sources, exact original Graph SHA256 |
| New run schedule | 9 profiles x 10 focused templates x 20 Graph coordinates x 4 replications = 7,200 IDs |
| New run ID | `1b34b605b1499c970a415cc29e595380d2586b79d5f4294d96aaf723680b061c` |
| . archive | 7,200 checkpoint JSON files; completion marker written 2026-11-12 09:41:42 +07:00 |
| . backup v1 | 7,200 checkpoint JSON files, 7,200 receipts, completion marker |
| . backup v2 | 7,200 checkpoint JSON files, 7,200 receipts, completion marker |
| Completion SHA256 | `e98963a3f1901b2082661461c04aa7e6e6e45239159f5c6167f4b476dfc1345e` |
| Analysis | 270 cell-contrast and 21,600 upper-unit rows; analysis JSON written 2026-11-12 10:08:42 +07:00 |
| Analysis SHA256 | `762b937e239d9fe6450b9d0879633fb9fbd1d5a840ea0262cad21fd44f445904` |
| Fixture suite after run | 6/6 passed |
| Post-run source preflight | passed, with original Graph and frozen source hashes unchanged |
| Prior PDS validation / held-out completion | hashes unchanged: `d4ee051a6aa4ee5c1ce074b51b9e494d0ed9d0c7cea5dd6b84e2e1c31abcdb3e` / `29208254e59ae0418c578f68e9619669db638708355a472b45402d7ffcea3947` |

Commands used:

```powershell
py -3.12 -m unittest research_audit.reviewer12_robustness_2026_11_12.test_factorial_extension -v
py -3.12 -m research_audit.reviewer12_robustness_2026_11_12.factorial_extension preflight
py -3.12 -m research_audit.reviewer12_robustness_2026_11_12.factorial_extension run
py -3.12 -m research_audit.reviewer12_robustness_2026_11_12.factorial_extension analyze
py -3.12 -m research_audit.reviewer12_robustness_2026_11_12.summarize_factorial
```

The original per-checkpoint stdout stream was displayed in the session but was not redirected to a durable log file. Do not claim it exists. The immutable checkpoint wrappers, SHA256 receipts, matching completion markers, source freeze and analysis JSON are the durable machine-verifiable evidence. Independent replay on a separate machine and independent statistical assessment remain open.

## Subsequent descriptive bootstrap audit

The completed 21,600-row upper-unit analysis was later resampled with 4,000 joint E80/G20 hierarchical draws, seed 20261115. The full resampling indices and draw cube are retained in `results/bootstrap_plan.npz` and `results/bootstrap_draws.npz`; `results/BOOTSTRAP_PROVENANCE.json` binds their hashes to the completed analysis and source. Five bootstrap fixture tests passed. `replay_bootstrap.py` independently reproduced nine selected saved draws and the F04 P-G-M profile percentile interval from the stored indices and upper-unit rows. This is local arithmetic replay, not an independent cross-machine replication or a new confirmatory test.
