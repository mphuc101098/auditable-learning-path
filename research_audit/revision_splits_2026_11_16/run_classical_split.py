"""Fit the four classical RQ1 arms on one learner split and score its test learners once.

The frozen RQ1 fitting code and configuration are imported unchanged; only the
learner assignment differs. Usage: run_classical_split.py <split_seed> [output_subdir]
"""
import json
import sys
import time
from pathlib import Path

import pandas as pd

R = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(R))
from research_plan.final_experiments.rq1_orchestrator import (  # noqa: E402
    FINAL_BKT_CONFIG,
    FINAL_PFA_CONFIG,
    MODEL_COLUMNS,
    _baseline_predictions,
)
from research_plan.final_experiments.rq1_training import fit_bkt, fit_regularized_pfa  # noqa: E402

BASE = Path(__file__).resolve().parent
SPLIT = int(sys.argv[1])
O = BASE / (sys.argv[2] if len(sys.argv) > 2 else 'splits') / f'classical_{SPLIT}'
O.mkdir(parents=True, exist_ok=True)

manifest = json.loads((BASE / 'split_assignments.json').read_text())[str(SPLIT)]
assign = {int(u): name for name, ids in manifest['learner_ids'].items() for u in ids}
frame = pd.read_csv(R / 'research_plan/assistments/derived/candidate_kt_dataset.csv', usecols=MODEL_COLUMNS)
frame['learner_split'] = frame.student_id.map(assign)
assert frame.learner_split.notna().all()
parts = {name: group.reset_index(drop=True) for name, group in frame.groupby('learner_split')}
assert {name: len(group) for name, group in parts.items()} == manifest['interactions']
train, validation = parts['train'], parts['validation']

# Test rows sit in memory but are passed to no fit; they are scored once, after both fits are stored.
started = time.time()
pfa = fit_regularized_pfa(train, validation, FINAL_PFA_CONFIG)
bkt = fit_bkt(train, validation, FINAL_BKT_CONFIG)
(O / 'classical_fit.json').write_text(json.dumps(dict(
    split_seed=SPLIT,
    fit_seconds=time.time() - started,
    pfa_selected_c=pfa.selected_c,
    pfa_validation_log_loss=pfa.validation_log_loss,
    bkt_selected_lambda=bkt.selected_lambda,
    bkt_selected_minimum_interactions=bkt.selected_minimum_interactions,
    bkt_validation_log_loss=bkt.validation_log_loss,
    bkt_per_skill_fits=len(bkt.skill_parameters),
    bkt_pooled_fallback_skills=len(bkt.fallback_reasons),
), indent=2), encoding='utf-8')
pd.DataFrame(bkt.parameter_rows()).to_csv(O / 'bkt_parameters.csv', index=False)

test = parts['test']
(O / 'classical_test_evaluation_started.json').write_text(json.dumps(dict(test_evaluations=1, started_at=time.time())), encoding='utf-8')
global_prior, skill_prior = _baseline_predictions(train, test)
pred = test[['student_id', 'skill_id', 'event_sequence_index', 'interaction_order', 'correct']].copy()
pred['global_prior'] = global_prior
pred['skill_prior'] = skill_prior
pred['pfa'] = pfa.model.predict(test)
pred['bkt'] = bkt.predict(test)
pred.to_csv(O / 'classical_test_predictions.csv.gz', index=False)
(O / 'classical_attempt.json').write_text(json.dumps(dict(status='completed', test_evaluations=1, split_seed=SPLIT)), encoding='utf-8')
print('done', SPLIT, len(pred), flush=True)
