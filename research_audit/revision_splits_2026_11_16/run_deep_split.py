"""Train DKT or AKT on one learner split with the seed-check runner, unchanged except for the split.

The runner source of the seed-stability check is loaded and only the lines that
bind it to the frozen split, its output folder and its budget file are replaced.
Model, optimiser, batch size, stopping rule, device and event handling are those
of the runner. The training seed is fixed at 20260818 (the first registered seed).
Usage: run_deep_split.py <dkt|akt> <split_seed>
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUNNERS = HERE.parent / 'revision_dkt_2026_11_16'
MODEL, SPLIT = sys.argv[1], int(sys.argv[2])

BIND = ("BASE=R/'research_audit/revision_splits_2026_11_16';"
        "SPLITMAN=json.loads((BASE/'split_assignments.json').read_text())[str(SPLIT)];"
        "ASSIGN={int(u):k for k,v in SPLITMAN['learner_ids'].items() for u in v};")
DONE = ("dict(status='completed',test_evaluations=1,seed=SEED)",
        "dict(status='completed',test_evaluations=1,seed=SEED,split_seed=SPLIT)")
REPLACEMENTS = {
    'dkt': [
        ('SEED=int(sys.argv[1]); BASE=O; O=BASE/"seeds"/f"dkt_{SEED}"',
         'SEED=20260818; SPLIT=int(sys.argv[1]); ' + BIND + ' O=BASE/"splits"/f"dkt_{SPLIT}"'),
        ('(BASE/"gpu_budget_seeds.json")', '(BASE/"budget_splits.json")'),
        ('a=c[c.learner_split==split]', 'a=c[c.student_id.map(ASSIGN)==split]'),
        ('assert (len(f),f.student_id.nunique())==expected[split]', 'assert f.student_id.nunique()==expected[split][1]'),
        ("manifest=json.loads((R/'final_research/rq1/split_manifest.json').read_text())", 'manifest=SPLITMAN'),
        DONE,
    ],
    'akt': [
        ('SEED=int(sys.argv[1]);START=time.time()', 'SEED=20260818;SPLIT=int(sys.argv[1]);START=time.time()'),
        ("O=BASE/'seeds'/f'akt_{SEED}'", BIND + "O=BASE/'splits'/f'akt_{SPLIT}'"),
        ("(BASE/'gpu_budget_seeds.json')", "(BASE/'budget_splits.json')"),
        ('frames=[c[c.learner_split==split] for c in', 'frames=[c[c.student_id.map(ASSIGN)==split] for c in'),
        ("assert len(f)=={'train':237291,'validation':52789,'test':47921}[split];return f",
         "assert set(f.student_id)==set(SPLITMAN['learner_ids'][split]);return f"),
        DONE,
    ],
}

src = (RUNNERS / f'run_{MODEL}_gpu_seed.py').read_text(encoding='utf-8')
for old, new in REPLACEMENTS[MODEL]:
    assert src.count(old) == 1, old
    src = src.replace(old, new)
out = HERE / 'splits' / f'{MODEL}_{SPLIT}'
out.mkdir(parents=True, exist_ok=True)
effective = out / f'effective_run_{MODEL}.py'
effective.write_text(src, encoding='utf-8')  # kept so the exact code of each run can be audited
sys.argv = [str(effective), str(SPLIT)]
exec(compile(src, str(effective), 'exec'), {'__name__': '__main__', '__file__': str(effective)})
