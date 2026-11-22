# RQ2 Focused Human Adjudication Guide

Status: **HUMAN VERIFY REQUIRED**

Review only `adjudication_decisions.csv`. It contains all question text,
options, current key/mapping, graph endpoints/rationale, both reviewer values,
comments, algorithmic impact, and a recommended human question.

## Workload

- Questions: 7
- Graph edges: 3
- Total deduplicated cases: 10
- Difficulty cases included: NO
- Difficulty disagreements preserved but excluded: 81

## Human decision

Fill `human_decision` with exactly one value:

- `ACCEPT_REVIEWER_1`
- `ACCEPT_REVIEWER_2`
- `REVISE`
- `REMOVE`
- `THIRD_EXPERT`

For question cases, also fill `research_action` with exactly one value:

- `KEEP_HISTORICAL`
- `RETAIN_WITH_LIMITATION`
- `EXCLUDE_FROM_FINAL_SCORING`
- `CORRECT_MAPPING_BEFORE_FREEZE`
- `RESCORE_FROM_RAW_OPTIONS`
- `THIRD_EXPERT`

For graph cases use `KEEP_HISTORICAL`, `REVISE`, `REMOVE`, or `THIRD_EXPERT`
as the research action. Always provide `human_comment`, `adjudicator_id`, and
`adjudication_date` in `YYYY-MM-DD` format.

Do not edit reviewer raw files. Do not change pre-adjudication agreement. Do
not select the more favorable value merely to improve RQ2 outcomes. If a
critical case cannot be resolved, choose `THIRD_EXPERT`.

After return, Codex will preserve and hash the completed file, validate every
decision, generate `ADJUDICATION_REPORT.md`, and only then prepare candidate
instrument/graph freeze artifacts. Final RQ2 remains unauthorized now.
