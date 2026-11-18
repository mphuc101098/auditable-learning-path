# Synthetic Generator Audit

## Scope

This audit covers locally available WebDev response generators before creation
of cohort `webdev-synthetic-rq2-v2`. No existing generator was modified. No
BKT, prerequisite-graph, root-gap, or learning-path code was executed.

## Legacy Exact-Recovery Attempt

The registered legacy manifest is preserved at
`final_research/rq2/primary_cohort_manifest.json` with SHA-256
`fab7858f16ad667aebc0c5928177ff1fb2cc2ce7f733ccb1c55d5c748a0ebcc2`.
Its recorded generator and simulator files are unavailable, as are the two
bound data files. The currently available generators target 52 learners and
cannot reproduce the registered 100-learner cohort without changing their
declared behavior. Exact recovery therefore failed without attempting seed
brute force.

Result: `LEGACY_SYNTHETIC_COHORT_DATA_UNAVAILABLE`.

## Generator Inventory

| Path | SHA-256 | Purpose and size | Seed behavior | BKT / graph | Difficulty | Fabricated telemetry | Deterministic 100x150 | Frozen-instrument binding |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `artifacts/local` | `a5b9fc097fc93afa3135e8d1a978b4421513ac54e40734e4b6210bc8864b4bb7` | Realistic-looking 52-learner, 150-item dataset | Per-learner `random.seed`, but profile logic and output contract target 52 | No BKT or prerequisite graph found | Yes | Names, timestamps, fatigue, answer changes, flags, tab switches | No | Uses a runnable pack, but wrong cohort size and excessive realism |
| `artifacts/local` | `5f6a99d01b209377f093003d29a1fd215e5355b3153b5c6c7a20018d254eb521` | Workspace-isolated variant of the 52-learner generator | Per-learner deterministic seed, fixed 52-profile design | No BKT or prerequisite graph found | Yes | Names, timestamps, fatigue, answer changes, flags, tab switches | No | Reads the runnable historical pack, but wrong cohort size and schema |
| `question_review/generate_historical_pack_review.py` | `01a9858458b4a22dce4951fac4f60a08c4b9168fcc31039b5bae26e807fec17b` | Generates question-review material, not learner responses; learner/question counts not applicable | Not applicable | Not a learner simulator | Not applicable | None | No | Instrument-review utility only |

## Selection Decision

No existing generator satisfies the frozen v2 specification. A new minimal
generator is required under
`final_research/rq2_synthetic_v2/generator/generate_webdev_synthetic_v2.py`.
It may read only the adjudicated instrument. It must not read the prerequisite
graph, call BKT, use item difficulty, or generate realistic identity or UI
telemetry.
