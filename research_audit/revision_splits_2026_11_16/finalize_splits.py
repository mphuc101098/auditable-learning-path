"""Assemble the split-stability results from the per-row test predictions of each run."""
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

R = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(R))
from research_plan.final_experiments.rq1_methods import binary_metrics  # noqa: E402

O = Path(__file__).resolve().parent
SPLITS = [20260819, 20260820, 20260821, 20260822, 20260823]
ARMS = ['global_prior', 'skill_prior', 'pfa', 'bkt', 'dkt', 'akt']
CLASSICAL = ['global_prior', 'skill_prior', 'pfa']
KEYS = ['student_id', 'skill_id', 'event_sequence_index', 'interaction_order']
POOLED = ['auc', 'log_loss', 'brier', 'rmse', 'accuracy']


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def macro(frame, column, group, metric):
    values = [binary_metrics(g.correct.to_numpy(float), g[column].to_numpy(float))[metric] for _, g in frame.groupby(group)]
    return float(np.nanmean(values))


def better(metrics, a, b):
    """a has higher pooled AUC and lower pooled log loss than b."""
    return bool(metrics[a]['auc'] > metrics[b]['auc'] and metrics[a]['log_loss'] < metrics[b]['log_loss'])


runs, splits = [], {}
for split in SPLITS:
    frame = None
    for model, columns in [('classical', ['global_prior', 'skill_prior', 'pfa', 'bkt']), ('dkt', ['dkt']), ('akt', ['akt'])]:
        folder = O / 'splits' / f'{model}_{split}'
        status = read(folder / 'run_status.json') if (folder / 'run_status.json').exists() else dict(model=model, split_seed=split, status='not_run', attempts=[])
        run = dict(model=model, split_seed=split, status=status['status'], attempts=len(status['attempts']), test_evaluations=status.get('test_evaluations', 0))
        if model != 'classical' and status['status'] == 'completed':
            log = read(folder / ('training_log.json' if model == 'dkt' else 'akt_training_log.json'))
            selection = read(folder / ('selection.json' if model == 'dkt' else 'akt_selection.json'))
            run.update(epochs=len(log), selected_epoch=selection['epoch'], validation_log_loss=selection['validation_log_loss'],
                       selected_is_validation_minimum=bool(selection['epoch'] == min(log, key=lambda r: r['validation_log_loss'])['epoch']))
        runs.append(run)
        if status['status'] != 'completed':
            continue
        part = pd.read_csv(folder / f'{model}_test_predictions.csv.gz')
        assert not part.duplicated(KEYS).any()
        if frame is None:
            frame = part
        else:
            merged = frame.merge(part[KEYS + ['correct'] + columns], on=KEYS, how='inner', suffixes=('', '_other'), validate='one_to_one')
            assert len(merged) == len(frame) == len(part) and (merged.correct == merged.correct_other).all()
            frame = merged.drop(columns='correct_other')
    if frame is None:
        continue
    present = [a for a in ARMS if a in frame]
    y = frame.correct.to_numpy(float)
    metrics = {}
    for arm in present:
        metrics[arm] = binary_metrics(y, frame[arm].to_numpy(float))
        metrics[arm]['macro_learner_auc'] = macro(frame, arm, 'student_id', 'auc')
        metrics[arm]['macro_skill_rmse'] = macro(frame, arm, 'skill_id', 'rmse')
    rules = {}
    if all(a in metrics for a in CLASSICAL + ['bkt']):
        rules['bkt_leads_classical'] = all(better(metrics, 'bkt', a) for a in CLASSICAL)
        rules['skill_prior_above_bkt_on_macro_learner_auc'] = bool(metrics['skill_prior']['macro_learner_auc'] > metrics['bkt']['macro_learner_auc'])
        rules['pfa_below_bkt_on_macro_skill_rmse'] = bool(metrics['pfa']['macro_skill_rmse'] < metrics['bkt']['macro_skill_rmse'])
    for deep in ['dkt', 'akt']:
        if deep in metrics and 'bkt' in metrics:
            rules[f'{deep}_above_bkt'] = better(metrics, deep, 'bkt')
            gain_auc = metrics[deep]['auc'] - metrics['bkt']['auc']
            gain_ll = metrics['bkt']['log_loss'] - metrics[deep]['log_loss']
            rules[f'bkt_not_dominated_by_{deep}'] = bool(gain_auc < .01 and abs(gain_ll) < .01)
    if 'dkt' in metrics and 'akt' in metrics:
        rules['akt_above_dkt'] = better(metrics, 'akt', 'dkt')
    splits[str(split)] = dict(test_interactions=int(len(frame)), test_learners=int(frame.student_id.nunique()), test_skills=int(frame.skill_id.nunique()),
                              learners_with_defined_auc=int(sum(g.correct.nunique() == 2 for _, g in frame.groupby('student_id'))), metrics=metrics, rules=rules)

summary = {}
for arm in ARMS:
    have = [s['metrics'][arm] for s in splits.values() if arm in s['metrics']]
    if have:
        summary[arm] = {m: dict(mean=float(np.mean([h[m] for h in have])), sd=float(np.std([h[m] for h in have], ddof=1)) if len(have) > 1 else None,
                                min=float(min(h[m] for h in have)), max=float(max(h[m] for h in have)), splits=len(have))
                        for m in POOLED + ['macro_learner_auc', 'macro_skill_rmse']}
names = sorted({r for s in splits.values() for r in s['rules']})
counts = {r: dict(true=sum(bool(s['rules'].get(r)) for s in splits.values()), evaluated=sum(r in s['rules'] for s in splits.values())) for r in names}
required = dict(bkt_leads_classical=5, dkt_above_bkt=5, akt_above_bkt=5, akt_above_dkt=4)
stable = {r: bool(r in counts and counts[r]['evaluated'] == 5 and counts[r]['true'] >= need) for r, need in required.items()}

frozen_classical = pd.read_csv(R / 'final_research/rq1/final_run/model_metrics.csv')
frozen_classical = frozen_classical[frozen_classical.scope == 'overall_interaction'].set_index('model')
frozen_deep = read(O.parent / 'revision_dkt_2026_11_16/RESULTS_GPU_2.json')['models']
frozen = {arm: {m: float(frozen_classical.loc[name, m]) for m in POOLED}
          for arm, name in [('global_prior', 'global_prior'), ('skill_prior', 'skill_prior'), ('pfa', 'pfa_probability'), ('bkt', 'bkt_probability')]}
frozen.update({arm: {m: frozen_deep[arm.upper()]['overall_interaction'][m] for m in POOLED} for arm in ['dkt', 'akt']})

prereg = O / 'PREREG_SPLITS.md'
result = dict(protocol='PREREG_SPLITS.md', prereg_sha256=hashlib.sha256(prereg.read_bytes()).hexdigest(), post_hoc=True, significance_test=False,
              budget=read(O / 'budget_splits.json'), training_seed=20260818, split_seeds=SPLITS, runs=runs, splits=splits, summary_over_new_splits=summary,
              rule_counts=counts, required_counts=required, split_stable=stable, frozen_split_20260818=frozen)
(O / 'RESULTS_SPLITS.json').write_text(json.dumps(result, indent=2, allow_nan=False), encoding='utf-8')
for split, s in splits.items():
    print(split, s['test_interactions'], {a: (round(m['auc'], 6), round(m['log_loss'], 6)) for a, m in s['metrics'].items()})
print(json.dumps(counts))
print(json.dumps(stable))
