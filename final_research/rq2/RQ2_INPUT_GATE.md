# RQ2 Input Gate

Decision date: `2026-08-30`

## Gate Decision

```text
HISTORICAL_INSTRUMENT_FROZEN = true
GRAPH_FROZEN = true
PROVENANCE = SYNTHETIC
RQ2_INPUT_GATE = OPEN_SYNTHETIC
```

The three required input conditions are satisfied. This opens only the next
protocol-freeze review. It does not authorize final RQ2 execution.

## Bound Inputs

| Input | SHA-256 |
| --- | --- |
| Adjudicated historical instrument | `708377c1b3fcd48b2c2296184b17f2fff772310ea621741007d7c6c8eb25b865` |
| Usable 148-item set | `db7fb3558f2128e74c6414e91d195994af0efdf779d5e5bb43d8e4f0ac744338` |
| Adjudicated graph | `baa46bb6dd54ac09a28dd5ea82d4745da86167a8433969bcc6d53b3a371b7769` |
| Primary response matrix | `492362f51a7bf8cb67678b8f94c8c61bce2e2d7813d619bf6bf2a2338c0030c7` |
| Primary cohort manifest | `fab7858f16ad667aebc0c5928177ff1fb2cc2ce7f733ccb1c55d5c748a0ebcc2` |
| Step 03 official request | `6fa6b283d924060be7958df443701dfdb86ac68358de8bd04a7217728c542955` |

## Allowed Claims

- Controlled algorithmic comparison.
- Ablation and sensitivity behavior.
- Traceability and structural behavior.
- Expert path-quality evidence.

## Forbidden Claims

- Real learner effectiveness.
- Real-world personalization effectiveness.
- Authentic observational learner evidence.
- Causal learning improvement.

## Authorization State

```text
HUMAN VERIFY REQUIRED = YES
RQ2 FINAL PROTOCOL AUTHORIZED = NO
FINAL RQ2 EXECUTION AUTHORIZED = NO
```

The next operation may only prepare and review `RQ2_PROTOCOL_FREEZE.md` after
human verification of these Step 03 artifacts.

