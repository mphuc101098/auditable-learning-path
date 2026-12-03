# ASSISTments RQ1 Research Plan

This folder contains the reproducible research pipeline for auditing the
ASSISTments 2009-2010 Skill Builder dataset for RQ1.

## Boundaries

- ASSISTments is used to evaluate knowledge-tracing components on real
  sequential learner interactions.
- It is not used to validate or manufacture the Web Development prerequisite
  graph.
- Synthetic Web Development data remains separate and is reserved for
  controlled experiments with known latent ground truth.
- The source CSV is read-only and is not copied or modified.

## Run

From the repository root:

```powershell
python research_plan/assistments/analyze_dataset.py `
  --input "path\to\skill_builder_data.csv"
```

Optional output overrides:

```powershell
python research_plan/assistments/analyze_dataset.py `
  --input "path\to\skill_builder_data.csv" `
  --reports-dir "docs\reports\assistments" `
  --derived-dir "research_plan\assistments\derived"
```

The run regenerates all audit reports, tables, figures, and the normalized KT
dataset. Randomized learner split assignment uses seed `20260818`.

## Output ownership

- `docs/reports/assistments/`: human-readable reports, audit tables, and figures.
- `research_plan/assistments/derived/`: machine-readable normalized KT data.

