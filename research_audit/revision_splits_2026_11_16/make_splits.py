"""Learner-disjoint split assignments for the split-stability check.

Same procedure as research_plan/assistments/analyze_dataset.py::assign_learner_splits
(sort unique learner IDs, shuffle with numpy default_rng(seed), cut 70/15/15);
only the seed changes. No response outcome is read here.
"""
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

R = Path(__file__).resolve().parents[2]
O = Path(__file__).resolve().parent
DATA = R / 'research_plan/assistments/derived/candidate_kt_dataset.csv'
ORIGINAL = 20260818
NEW = [20260819, 20260820, 20260821, 20260822, 20260823]

assert hashlib.sha256(DATA.read_bytes()).hexdigest() == '0f5314ef183a7fe480f9d6f577c6a1261c48f7215827ba6388b2b0fcdb944502'
frame = pd.read_csv(DATA, usecols=['student_id', 'learner_split'])


def assign(seed):
    users = np.array(sorted(int(v) for v in frame.student_id.unique()))
    np.random.default_rng(seed).shuffle(users)
    a = int(len(users) * 0.70)
    b = a + int(len(users) * 0.15)
    return {'train': sorted(map(int, users[:a])), 'validation': sorted(map(int, users[a:b])), 'test': sorted(map(int, users[b:]))}


def digest(ids):
    return hashlib.sha256(json.dumps(ids).encode()).hexdigest()


# The procedure must reproduce the frozen split exactly before a new split is trusted.
frozen = frame.drop_duplicates('student_id').set_index('student_id').learner_split
original = assign(ORIGINAL)
assert all((frozen.loc[ids] == name).all() for name, ids in original.items()), 'frozen split not reproduced'

out = {}
for seed in [ORIGINAL] + NEW:
    ids = assign(seed)
    lookup = {u: name for name, group in ids.items() for u in group}
    rows = frame.student_id.map(lookup).value_counts()
    assert not set(ids['train']) & set(ids['validation']) and not set(ids['train']) & set(ids['test']) and not set(ids['validation']) & set(ids['test'])
    out[str(seed)] = dict(
        seed=seed,
        learners={name: len(group) for name, group in ids.items()},
        interactions={name: int(rows[name]) for name in ids},
        learner_id_sha256={name: digest(group) for name, group in ids.items()},
        test_learners_shared_with_original_test=len(set(ids['test']) & set(original['test'])),
        learner_ids=ids,
    )
(O / 'split_assignments.json').write_text(json.dumps(out), encoding='utf-8')
for seed, rec in out.items():
    print(seed, rec['learners'], rec['interactions'], 'shared_test', rec['test_learners_shared_with_original_test'])
