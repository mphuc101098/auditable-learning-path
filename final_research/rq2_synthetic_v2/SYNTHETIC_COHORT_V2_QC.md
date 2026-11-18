# Synthetic Cohort V2 Quality Control

## Scope

This is a pre-RQ2 generator quality-control audit. It does not contain learner
states, weak concepts, root gaps, paths, structural method metrics, or expert
outcomes.

## Shape And Binding

| Check | Result |
| --- | --- |
| Cohort ID | `webdev-synthetic-rq2-v2` |
| Explicit synthetic marker | PASS; every record is `synthetic=true` |
| Learners | PASS; 100 unique IDs `SYN2-001..SYN2-100` |
| Raw matrix rows | PASS; 100 |
| Administered interaction rows | PASS; 15,000 |
| Administered items per learner | PASS; 150 unique recognized items |
| Scoring interaction rows | PASS; 14,800 |
| Q017/Q026 | Present in raw; absent only from scoring |
| Q005 mapping | PASS; C21 |
| Q125 mapping | PASS; C25 |
| Unknown item IDs | 0 |
| Duplicate learner/item pairs | 0 |
| Invalid selected options | 0 |

## Generator Diagnostics

Learner raw accuracy across all 150 administered responses:

| Statistic | Value |
| --- | ---: |
| Mean | 0.582000 |
| Sample SD | 0.186762 |
| Minimum | 0.133333 |
| Q1 | 0.426667 |
| Median | 0.586667 |
| Q3 | 0.748333 |
| Maximum | 0.893333 |

Synthetic generation parameters:

| Statistic | Value |
| --- | ---: |
| Probability minimum | 0.050000 |
| Probability mean | 0.575865 |
| Probability maximum | 0.950000 |
| Parameters clamped at 0.05 | 19 |
| Parameters clamped at 0.95 | 111 |

Observed concept response rates ranged from 0.552000 (C22) to 0.618000
(C02). No concept had zero correctness variance.

## Degeneracy Checks

- Unique 150-response patterns: 100/100.
- All-correct learners: 0.
- All-wrong learners: 0.
- Concepts with zero response variance: 0.
- Cohort shape or option-value errors: 0.

The first canonical output passed the frozen QC contract. No generator
parameter was changed after these diagnostics.

## Prohibited Computation Confirmation

- BKT execution: NO.
- Learner-state estimation: NO.
- Prerequisite/root-gap computation: NO.
- B1/B3/P path generation: NO.
- Outcome-based tuning: NO.
- Real-learner labeling: NO.

