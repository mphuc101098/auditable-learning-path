# PDS weight extension: implementation status

2026-11-11. The owner chose validation selection by mean simulated gain subject to an adverse-environment constraint. This is a separate prospective synthetic extension, not a rerun or amendment of the frozen Simulation V2 analysis.

## Verified in this workspace

- The frozen Gate F inventory passed 39/39 entries. The original Graph SHA256 remains `baa46bb6dd54ac09a28dd5ea82d4745da86167a8433969bcc6d53b3a371b7769`.
- All ten selected factor templates match the frozen manifest, including `V2-013/014 = B_WEAK` and `V2-025/026 = B_STRONG`. An initial mistaken test-only grouping of `V2-013/014` was detected and corrected before any research sampling.
- `weighted_path` reproduces frozen G-M at alpha 0 and frozen P at alpha 0.35 on a hand-constructed graph. The selection function is deterministic, fails closed on incomplete/nonfinite data, and rejects a candidate with a negative environment-family mean.
- Before the first live run, ten fixture tests passed with no extension learners or outcomes. The first validation launch committed one . checkpoint, then stopped before its . backup because the Windows path was too long. This incomplete run is preserved unchanged as incident evidence and is not eligible for selection or held-out use.

## Not yet completed

- The exact extension seed derivation, independent validation/test split and source hash bindings are not frozen.
- The separately versioned checkpoint writer, two-version research backup, full paired-input audit and restart path are not implemented.
- The proposed strict nonnegative family constraint and equal weighting of the ten cells require pre-execution methodological review. They are explicit candidate choices, not a result from data.
- No validation coefficient has been selected. The held-out test has not been run. No paper/thesis claim should be changed on the basis of this package.

## Next executable phase

Implement and fixture-test the isolated runner and complete data/analysis contracts; pin seeds and artifacts; obtain independent protocol/source review and owner execution decision; run validation; freeze the selected alpha and validation report hash; run held-out confirmation exactly once; report all positive and negative outcomes. Preserve the completed 98-cell study and all historical research archives unchanged.

Historical status when this report was first written: `PREPARATION_ONLY / VALIDATION_NOT_STARTED / HELDOUT_UNSEEN`.

Current outcome (2026-11-11): the initial path-length incident was preserved, a new source-bound run completed validation and held-out, and read-only replay reproduced both report SHA256 values. See `RESULT_AND_12_REVIEW_ITEMS.md` for current scientific status; this earlier readiness report remains as an audit snapshot.
