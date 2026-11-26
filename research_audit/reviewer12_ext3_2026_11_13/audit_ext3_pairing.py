"""Read-only audit of the privileged-reference run: action counts, shared disturbances, and gap with equal action counts.

Reads the archived checkpoints; writes one JSON summary to the scratchpad. Nothing in the archive is modified.
"""
import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

B = Path(__file__).resolve().parents[2] / 'reproduction_all/14+15+S4/raw/cells'
OUT = Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).with_name('AUDIT_EXT3_PAIRING_REGENERATED.json')

tot = defaultdict(float)
per_cell = {}
files = sorted(p for p in B.glob('*/g??-r??.json'))
assert files, 'no checkpoints'
for f in files:
    d = json.loads(f.read_text(encoding='utf-8'))
    cell = d['cell_id']
    c = per_cell.setdefault(cell, dict(env=d['environment'], mode=d['graph_mode'], budget=d['budget'],
                                       diff_all=[], diff_equal=[], diff_more=[]))
    for t in d['traces']:
        pol = t['policies']
        rec = {k: v['record'] for k, v in pol.items()}
        if rec['G-M']['primary'] is None:
            tot['missing'] += 1
            continue
        a_or, a_gm, a_gt = (rec[k]['actual_actions'] for k in ('ORACLE-PLAN', 'G-M', 'GM-TRUE'))
        tot['learners'] += 1
        tot['oracle_more'] += a_or > a_gm
        tot['oracle_fewer'] += a_or < a_gm
        tot['gmtrue_more'] += a_gt > a_gm
        tot['gmtrue_fewer'] += a_gt < a_gm
        tot['extra'] += a_or - a_gm
        o_act, g_act = pol['ORACLE-PLAN']['actions'], pol['G-M']['actions']
        steps = min(len(o_act), len(g_act))
        tot['steps_compared'] += steps
        same = [i for i in range(steps) if o_act[i] == g_act[i]]
        tot['steps_same'] += len(same)
        for i in same:  # identical event key must give the identical draw
            assert pol['ORACLE-PLAN']['steps'][i]['disturbance'] == pol['G-M']['steps'][i]['disturbance']
        tot['oracle_actions'] += len(o_act)
        tot['oracle_nonweak'] += sum(1 for x in o_act if t['baseline'][x] >= .5)
        diff = rec['ORACLE-PLAN']['primary'] - rec['G-M']['primary']
        c['diff_all'].append(diff)
        (c['diff_equal'] if a_or == a_gm else c['diff_more']).append(diff)
summary = {}
for cell, c in per_cell.items():
    summary[cell] = dict(env=c['env'], mode=c['mode'], budget=c['budget'], n=len(c['diff_all']), n_equal=len(c['diff_equal']),
                         mean_all=float(np.mean(c['diff_all'])),
                         mean_equal=float(np.mean(c['diff_equal'])) if c['diff_equal'] else None,
                         mean_more=float(np.mean(c['diff_more'])) if c['diff_more'] else None)
OUT.write_text(json.dumps(dict(files=len(files), totals=dict(tot), cells=summary), indent=1), encoding='utf-8')
n = tot['learners']
print('files', len(files), 'learners', int(n), 'missing', int(tot['missing']))
print('ORACLE-PLAN more actions than G-M %.4f, fewer %.4f, mean extra %.3f' % (tot['oracle_more'] / n, tot['oracle_fewer'] / n, tot['extra'] / n))
print('GM-TRUE more actions than G-M %.4f, fewer %.4f' % (tot['gmtrue_more'] / n, tot['gmtrue_fewer'] / n))
print('steps where ORACLE-PLAN and G-M study the same concept at the same step (shared draw): %.4f' % (tot['steps_same'] / tot['steps_compared']))
print('ORACLE-PLAN actions on concepts truly not weak at baseline: %.4f' % (tot['oracle_nonweak'] / tot['oracle_actions']))
v = list(summary.values())
eq = [x for x in v if x['mean_equal'] is not None]
print('cells', len(v), '| share of learners with equal action counts min/median/max',
      round(min(x['n_equal'] / x['n'] for x in v), 4), round(float(np.median([x['n_equal'] / x['n'] for x in v])), 4), round(max(x['n_equal'] / x['n'] for x in v), 4))
print('ORACLE-PLAN minus G-M among equal-action learners: positive in', sum(x['mean_equal'] > 0 for x in eq), 'of', len(eq),
      'cells; range %.6f to %.6f' % (min(x['mean_equal'] for x in eq), max(x['mean_equal'] for x in eq)))
print('ratio equal-action mean / all-learner mean min/median/max',
      round(min(x['mean_equal'] / x['mean_all'] for x in eq), 3), round(float(np.median([x['mean_equal'] / x['mean_all'] for x in eq])), 3), round(max(x['mean_equal'] / x['mean_all'] for x in eq), 3))
