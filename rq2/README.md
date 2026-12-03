# Controlled structural study

The canonical files retain the source hierarchy:

- Decision graph: `final_research/rq2/adjudicated/knowledge_graph_adjudicated.json`.
- SHA-256: `baa46bb6dd54ac09a28dd5ea82d4745da86167a8433969bcc6d53b3a371b7769`; 28 concepts, 29 hard prerequisites, five support edges. Checked against `simulation_v2/gate_p_preflight.py`.
- Adjudicated question–concept mapping: `final_research/rq2/adjudicated/historical_pack_1_adjudicated.json`; administered mapping snapshot: `final_research/rq2/historical_pack_1_administered_snapshot.json`.
- Candidate review, independent pseudonymous ratings, disagreements and adjudication: `graph_validation/`, `question_review/`, `final_research/rq2/review/`.
- Profile generator: `final_research/rq2_synthetic_v2/generator/generate_webdev_synthetic_v2.py`; seed 20260901; specification and cohort manifest in its parent directory.
- Synthetic response matrix and scored interaction rows: `final_research/rq2_synthetic_v2/`.
- Path execution: `research_plan/final_experiments/rq2_synthetic_v2_execution.py`; structural analysis: `rq2_path_semantics_audit.py`; path functions: `rq2_methods.py`.
- Recorded paths, selected cases, summaries, audits and weight sensitivity: `final_research/rq2_synthetic_v2/{execution,audit,sensitivity}/`.

The candidate graph review is not an independent review of the final adjudicated graph. This study has 100 artificial profiles and no intervention outcomes. Earlier Moodle-cohort records in `final_research/rq2/` are superseded; see [its README](../final_research/rq2/README.md).
