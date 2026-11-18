"""Run the six arms split by split: classical arms, then DKT, then AKT.

A run that already completed is skipped. A run whose test evaluation started but
did not complete is never rerun. A run that failed before its test evaluation is
archived and stops the orchestrator, so the cause can be recorded before a relaunch.
"""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

O = Path(__file__).resolve().parent
END = json.loads((O / 'budget_splits.json').read_text())['deadline_unix']
SPLITS = [20260819, 20260820, 20260821, 20260822, 20260823]
STEPS = [('classical', ['run_classical_split.py']), ('dkt', ['run_deep_split.py', 'dkt']), ('akt', ['run_deep_split.py', 'akt'])]


def main():
    for split in SPLITS:
        for model, command in STEPS:
            out = O / 'splits' / f'{model}_{split}'
            out.mkdir(parents=True, exist_ok=True)
            status_path = out / 'run_status.json'
            record = json.loads(status_path.read_text()) if status_path.exists() else dict(model=model, split_seed=split, attempts=[])
            if (out / f'{model}_attempt.json').exists():
                continue
            if (out / f'{model}_test_evaluation_started.json').exists():
                record['status'] = 'failed_after_test_evaluation_started_not_rerun'
                status_path.write_text(json.dumps(record, indent=2), encoding='utf-8')
                continue
            if time.time() >= END:
                record['status'] = 'not_run_deadline'
                status_path.write_text(json.dumps(record, indent=2), encoding='utf-8')
                continue
            number = len(record['attempts']) + 1
            if number > 1:  # keep the failed attempt's files apart from the rerun
                archive = out / f'technical_failure_attempt_{number - 1}'
                archive.mkdir()
                for path in list(out.iterdir()):
                    if path.is_file() and path.name != 'run_status.json':
                        path.rename(archive / path.name)
            with (out / f'console_attempt_{number}.log').open('x', encoding='utf-8') as log:
                process = subprocess.Popen(
                    [sys.executable, '-B', str(O / command[0]), *command[1:], str(split)],
                    stdout=log, stderr=subprocess.STDOUT, env={**os.environ, 'PYTHONDONTWRITEBYTECODE': '1'})
                try:
                    code = process.wait(timeout=max(.01, END - time.time()))
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()
                    code = None
            evaluated = (out / f'{model}_test_evaluation_started.json').exists()
            complete = (out / f'{model}_attempt.json').exists() and code == 0
            record['attempts'].append(dict(attempt=number, exit_code=code, test_evaluations=int(evaluated), finished_at=time.time()))
            record['test_evaluations'] = int(evaluated)
            record['status'] = 'completed' if complete else 'unfinished_deadline' if code is None else 'technical_failure'
            status_path.write_text(json.dumps(record, indent=2), encoding='utf-8')
            print(json.dumps(record), flush=True)
            if record['status'] == 'technical_failure':
                return 1
    (O / 'splits' / 'orchestration_complete.json').write_text(json.dumps(dict(finished_at=time.time())), encoding='utf-8')
    return 0


if __name__ == '__main__':
    sys.exit(main())
