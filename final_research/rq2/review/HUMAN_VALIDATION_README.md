# RQ2 Human Validation Package

Status: **BLANK FORMS - HUMAN JUDGMENT REQUIRED**

These files are prepared for two independent Web Development reviewers. Codex
has not filled and must not fill any technical judgment field.

## Files To Send

Reviewer 1 receives only:

- `forms/historical_pack_reviewer_1.csv`
- `forms/graph_reviewer_1.csv`
- this instruction file

Reviewer 2 receives only:

- `forms/historical_pack_reviewer_2.csv`
- `forms/graph_reviewer_2.csv`
- this instruction file

Do not send one reviewer's completed file to the other reviewer.

## Bound Inputs

- Administered historical instrument:
  `final_research/rq2/historical_pack_1_administered_snapshot.json`
- Instrument SHA-256:
  `6f7cb1401337e8378339a6063f807a913f53799660de79939da293531806900d`
- Graph candidate:
  `graph_validation/knowledge_graph_vFinal_candidate.json`
- Graph SHA-256:
  `7ac83d1bc625705dd8b9de5e5294dc666cad156897abfbe021ab17c6a928cf1b`
- Graph shape: 28 concepts, 32 prerequisites, 3 supports.

The older `question_review/historical_pack_1_expert_review.csv` is superseded
for this cohort because it uses an answer-reordered all-A representation rather
than the exact option labels used by the response matrix.

## Reviewer Metadata

Enter each metadata value at least once in its column, preferably in the first
data row. Repeating the same value on all rows is also accepted.

- `reviewer_id`
- `expertise`
- `years_experience`
- `review_date` in `YYYY-MM-DD`
- `independence_statement`
- `conflict_disclosure`

Suggested independence statement:

> I completed this review independently and did not inspect the other reviewer's ratings before submitting my own evaluation.

## Historical Instrument Values

`technical_correctness`:

- `Correct`
- `Needs revision`
- `Incorrect`
- `Unable to judge`

`ambiguity`:

- `Clear`
- `Minor ambiguity`
- `Major ambiguity`
- `Unable to judge`

`concept_mapping`:

- `Correct`
- `Partially aligned`
- `Incorrect`
- `Unable to judge`

`difficulty_rating`:

- `Easy`
- `Medium`
- `Hard`
- `Unable to judge`

Use `comment` for reasoning, proposed corrections, or uncertainty.

## Graph Values

For `prerequisite`, `relation_decision` must be one of:

- `Yes`
- `Partially / Context-dependent`
- `No`
- `Unable to judge`

For `supports`, `relation_decision` must be one of:

- `Yes`
- `Partially`
- `No`
- `Unable to judge`

`confidence_1_to_5` must be an integer from 1 to 5. A supports relation is not a
hard prerequisite.

## Return And Preservation

Return all four completed CSV files separately. Do not merge, rename columns,
sort rows, or overwrite the blank originals. Completed raw files become
immutable evidence and must be hashed before agreement analysis.

After all four files are returned, run:

```powershell
.\.venv-rq1\Scripts\python.exe -m research_plan.final_experiments.rq2_review_workflow `
  --question-reviewer-1 <completed-question-r1.csv> `
  --question-reviewer-2 <completed-question-r2.csv> `
  --graph-reviewer-1 <completed-graph-r1.csv> `
  --graph-reviewer-2 <completed-graph-r2.csv> `
  --output-dir final_research\rq2\review
```

The command refuses blank/incomplete metadata, computes agreement before
adjudication, and creates `adjudication_decisions.csv` containing disagreements
only. Humans must fill adjudication decisions.
