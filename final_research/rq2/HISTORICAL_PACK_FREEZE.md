# RQ2 Historical Instrument Freeze

Freeze date: `2026-08-30`

```text
HISTORICAL_INSTRUMENT_FROZEN = true
HISTORICAL_PACK_FREEZE = PASS
```

## Authority

| Artifact | SHA-256 |
| --- | --- |
| Step 03 official request | `6fa6b283d924060be7958df443701dfdb86ac68358de8bd04a7217728c542955` |
| Step 02 official approval | `5a8068bf44c8a16cbd5928f92e0248f33dbedda66f8a02b222f129da2d889702` |
| Human adjudication decisions | `8f7c21f6fba4fbbbcf51b1b2a3c4882e18cfd49a25467ac85d3ce6296a77acbd` |

## Frozen Binding

| Field | Value |
| --- | --- |
| Historical source | `final_research/rq2/historical_pack_1_administered_snapshot.json` |
| Historical source version | `1.0.0` |
| Historical source SHA-256 | `6f7cb1401337e8378339a6063f807a913f53799660de79939da293531806900d` |
| Frozen adjudicated artifact | `final_research/rq2/adjudicated/historical_pack_1_adjudicated.json` |
| Frozen artifact version | `1.0.0-step02-candidate` |
| Frozen artifact SHA-256 | `708377c1b3fcd48b2c2296184b17f2fff772310ea621741007d7c6c8eb25b865` |
| Historical items preserved | 150 |
| Final scoring items | 148 |
| Usable item-set SHA-256 | `db7fb3558f2128e74c6414e91d195994af0efdf779d5e5bb43d8e4f0ac744338` |

The usable-item hash is SHA-256 over the ascending scoring item IDs, one ID per
line with a final newline. It excludes exactly `Q017` and `Q026`.

The JSON retains its Step 02 candidate role so the validated bytes and hash do
not change. This freeze document is the Step 03 authority that promotes that
exact candidate hash to the frozen input; the Step 02 manifest remains
immutable with its historical `inputFreezeAuthorized=false` value.

## Human Review Binding

| Raw return | SHA-256 |
| --- | --- |
| Reviewer 1 instrument | `1ebe3ffe834b5b56d3b0de3973a1257eac5d60b896acad4810d1eb655132bfd8` |
| Reviewer 2 instrument | `e9a2b3fc42affbf35e051baed81dea07c8b3c3d74634ed5fbc60ccecd66a1462` |
| Pre-adjudication agreement | `dc3878c62667dc4edecf7d0c371d349ef17a62c51b1b8ff9a5e8b090c1d392bd` |

Pre-adjudication instrument agreement was measured on all 150 paired ratings.
The focused adjudication isolated seven non-difficulty question cases.
Difficulty disagreements remain `NOT_USED_IN_FINAL_METHOD`.

## Frozen Decisions

- `Q005`: final mapping `C01 -> C21`.
- `Q017`: historical item preserved; excluded from final scoring/evidence.
- `Q026`: historical item preserved; excluded from final scoring/evidence.
- `Q059`, `Q061`, `Q062`: unchanged and retained.
- `Q125`: final mapping `C24 -> C25`.
- All stems, option order, answer keys, positions, and original mappings remain
  unchanged as historical fields.
- No other question changed.

## Limitations

This instrument is bound to the synthetic 100 x 150 cohort and its exact
administered option order. The freeze does not make the cohort real, validate
causal effectiveness, or authorize final RQ2 execution. Regeneration of
mastery/path inputs must use the 148-item scoring set and the final mappings.
