# Response prediction

The source import hierarchy is retained at repository root so copied modules resolve their original imports.

- Derivation and `assign_learner_splits`: `research_plan/assistments/analyze_dataset.py`.
- Classical fitting/scoring: `research_plan/final_experiments/rq1_{orchestrator,training,methods,evaluation}.py`.
- Frozen split, protocol and final summaries: `final_research/rq1/`.
- Deep runners, preregistrations, seed summaries, parity checks and dependency locks: `research_audit/revision_dkt_2026_11_16/`.
- Five split assignments, preregistration, runners and results: `research_audit/revision_splits_2026_11_16/`.
- AKT/GKT source consumed by the adapters: `artifacts/revision_dkt_2026_11_16/untrusted_source/`.
- LLM prompt construction: `research_plan/final_experiments/rq1_llm_pilot.py`, `rq1_llm_balanced_subset.py`, `rq1_llm_heldout_balanced.py`; normalization: `rq1_llm_output_normalization_v2.py`; offline scoring: `rq1_llm_paper_closure.py`.
- Provider-valid paired summaries: `final_research/rq1_llm_baseline/heldout_balanced_5000/`; final manuscript tables: `paper_ready_step12n/` beside it.

No ASSISTments response rows or provider response caches are distributed. The expressly requested learner split IDs are retained. A fresh LLM run requires independent credentials and may produce different outputs; no provider call was made while assembling this folder.

Download the **2009–2010 Skill Builder** source from the [official ASSISTments dataset page](https://sites.google.com/site/assistmentsdata/home/2009-2010-assistment-data), subject to its terms. Obtain the Skill Builder CSV rather than a different ASSISTments release. Then run from repository root:

```powershell
python research_plan/assistments/analyze_dataset.py --input path/to/skill_builder_data.csv
python -c "import hashlib,pathlib; p=pathlib.Path('research_plan/assistments/derived/candidate_kt_dataset.csv'); print(hashlib.sha256(p.read_bytes()).hexdigest())"
```

Expected derived SHA-256: `0f5314ef183a7fe480f9d6f577c6a1261c48f7215827ba6388b2b0fcdb944502`.

Expected train/validation/test rows: 237291/52789/47921; learners: 2914/624/625; split seed: 20260818. Verify the hash before fitting. The derivation was copied but not rerun here because the raw data are excluded.

Inspect CLI options with `python -m research_plan.final_experiments.rq1_orchestrator --help`. Historical one-shot result directories already exist: do not overwrite them. Historical protocol gates bind original source hashes. Portable copies with path/privacy edits need a separately recorded new run binding, not relabelled historical receipts. Deep scripts also consume historical budget/deadline JSON; a new run needs a fresh budget record. No model was retrained during assembly.
