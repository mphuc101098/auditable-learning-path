# P4 deterministic replay

A second pinned-runtime process ran `python -m simulation_v2.gate_p_preflight replay`. It re-derived all 100 child seeds, re-applied the frozen Graph transform to the original source, and compared the full accepted/rejected operation list, resulting edge set, canonical hash, direct/transitive diagnostics and duplicate annotation with the archived payload. Result: 100/100 exact matches. `checksums/replay_verification.json` records the per-draw record hashes; the independent read-only auditor separately reconstructed the candidate sequence for 100/100 draws.

No additional experimental seed was chosen, and no Graph draw was replaced on replay. Replay does not imply policy effectiveness or cross-machine bitwise equivalence.
