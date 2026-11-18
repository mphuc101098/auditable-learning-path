# Historical Pack 1.0.0 Independent Review

Instrument SHA-256:
`42f336443b35954097a9319c427c0074195675258c9b24ca88a17fe3dd0d1292`

This is the exact 150-item instrument used by the primary 100-learner cohort.
It is distinct from v2 and candidate v3.

## Independent workflow

1. The coordinator makes two copies of
   `historical_pack_1_expert_review.csv` before any rating is entered.
2. Reviewer 1 receives only copy 1 and completes the `reviewer_1_*` columns.
3. Reviewer 2 receives only copy 2 and completes the `reviewer_2_*` columns.
4. Reviewers must not see the other review before submitting their own.
5. The coordinator merges both returned copies into the original worksheet,
   calculates agreement, and records adjudication without overwriting either
   raw rating.

## Allowed values

- Correctness: `correct`, `needs_revision`, `incorrect`.
- Ambiguity: `clear`, `minor`, `major`.
- Mapping: `correct`, `partial`, `incorrect`.
- Difficulty: `easy`, `medium`, `hard`, `unable_to_judge`.

Comments are required for every non-`correct` correctness/mapping decision and
for `minor`/`major` ambiguity. Missing cells are missing evidence, never implicit
acceptance.

Reviewers must assess the displayed option content and `keyed_answer_text`, not
assume that answer letter A is always semantically correct. Q136 currently keys
`Promise.all`; reviewers should still rate it independently.

## Freeze outputs

After both reviews, report exact agreement, both-acceptance rate, disputes,
adjudications, and Cohen's kappa where defined. Preserve the raw returned files
with hashes. Do not modify historical learner responses or remap them to v3.
