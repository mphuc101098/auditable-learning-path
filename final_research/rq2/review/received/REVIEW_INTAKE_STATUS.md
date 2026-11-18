# RQ2 Expert Review Intake Status

Date: 2026-08-29

## Reviewer 1

Status: **ROW-LEVEL REVIEW RECEIVED AND STRUCTURALLY VALID**

Standalone validation run: **PASS on 2026-08-28**. See
`reviewer_1/REVIEWER_1_STANDALONE_VALIDATION.md`. This is a structural and
descriptive validation only; it does not compute inter-rater agreement or open
the RQ2 gate.

Received evidence:

- `reviewer_1/historical_pack_reviewer_1.csv`
- `reviewer_1/graph_reviewer_1.csv`
- `reviewer_1/EXPERT_VALIDATION_REPORT_REVIEWER_1.md`

Validation results:

- Question rows: 150.
- Graph rows: 35.
- Bound question fields changed from the blank form: 0.
- Bound graph fields changed from the blank form: 0.
- Required reviewer metadata is present.
- Question SHA-256:
  `1EBE3FFE834B5B56D3B0DE3973A1257EAC5D60B896ACAD4810D1EB655132BFD8`.
- Graph SHA-256:
  `7311BFEFB24770A234143F881FCE79B907CC88AF8E41A4B53D9B8C9209D38BFA`.
- Report SHA-256:
  `480741EBB71E68287E9F478EA2B08D253B1C93830E8C1184B8443177A76B6DAE`.

Observed ratings:

- Technical correctness: 150 `Correct`.
- Ambiguity: 149 `Clear`, 1 `Minor ambiguity` at Q026.
- Concept mapping: 150 `Correct`.
- Difficulty: 43 `Easy`, 92 `Medium`, 15 `Hard`.
- Graph decisions: 32 prerequisite `Yes`, 3 supports `Yes`.
- Graph confidence: 29 ratings of 5 and 6 ratings of 4; mean = 4.83.

Report correction required before citation: the Reviewer 1 Markdown report
states graph confidence mean = 4.86, while the submitted CSV computes to 4.83.
The raw CSV remains authoritative and has not been altered.

## Reviewer 2

Status: **ROW-LEVEL REVIEW RECEIVED AND STRUCTURALLY VALID**

Received evidence:

- `reviewer_2/EXPERT_VALIDATION_REPORT_REVIEWER_2_NARRATIVE.md`.
- `reviewer_2/historical_pack_reviewer_2.csv`.
- `reviewer_2/graph_reviewer_2.csv`.

Validation results:

- Question rows: 150 with complete allowed ratings.
- Graph rows: 35 with complete allowed decisions and confidence.
- Bound question fields changed from the blank form: 0.
- Bound graph fields changed from the blank form: 0.
- Required metadata is present and consistent after the documented date-format
  normalization used only in the analysis copy.
- Question raw SHA-256:
  `E9A2B3FC42AFFBF35E051BAED81DEA07C8B3C3D74634ED5FBC60CCECD66A1462`.
- Graph raw SHA-256:
  `F54C25C74C100C79A16327138DAEE86FD0706968D5EE54188F6E8CDDE32A0C32`.

The narrative remains supplemental qualitative evidence. No narrative-only
observation was converted into a rating.

## Gate decision

Pre-adjudication agreement is **COMPLETE** with zero missing rating pairs. See
`../results/pre_adjudication_agreement.md`.

The pre-adjudication workflow recorded 91 dimension-level disagreements:

- 88 question-dimension disagreements covering 83 questions.
- 3 graph prerequisite disagreements.
- 81 of the question disagreements concern difficulty rating. The final RQ2
  method does not consume difficulty, so these remain descriptive evidence and
  are excluded from the focused human gate.

Focused extraction leaves 10 deduplicated human cases: 7 questions and 3 graph
edges. The RQ2 human-validation gate remains **CLOSED PENDING ADJUDICATION**.
Humans must complete `../adjudication_decisions.csv` according to
`../HUMAN_ADJUDICATION_GUIDE.md`; no final ratings may be inferred or chosen
automatically. The 91-row file under `../results` is retained as immutable
pre-adjudication evidence, not as the current human working form.
