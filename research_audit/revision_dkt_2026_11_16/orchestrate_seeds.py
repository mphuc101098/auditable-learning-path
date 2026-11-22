import subprocess,sys,time,json,os
from pathlib import Path
O=Path(__file__).resolve().parent
end=json.loads((O/'gpu_budget_seeds.json').read_text())['deadline_unix']
runs=[]
for model in ['dkt','akt']:
 for seed in range(20260819,20260824):
  out=O/'seeds'/f'{model}_{seed}';out.mkdir(parents=True,exist_ok=True)
  rec=dict(model=model,seed=seed,status='not_run_deadline',test_evaluations=0,attempts=[])
  for attempt in range(2):
   if time.time()>=end:break
   if attempt:
    archive=out/'technical_failure_attempt_1';archive.mkdir()
    for f in list(out.iterdir()):
     if f.is_file():f.rename(archive/f.name)
   with (out/f'console_attempt_{attempt+1}.log').open('x',encoding='utf-8') as log:
    p=subprocess.Popen([sys.executable,'-B',str(O/f'run_{model}_gpu_seed.py'),str(seed)],stdout=log,stderr=subprocess.STDOUT,env={**os.environ,'PYTHONDONTWRITEBYTECODE':'1'})
    rec['pid']=p.pid
    try:code=p.wait(timeout=max(.01,end-time.time()))
    except subprocess.TimeoutExpired:p.kill();p.wait();code=None
   evaluated=(out/f'{model}_test_evaluation_started.json').exists()
   complete=(out/f'{model}_attempt.json').exists() and code==0
   rec['test_evaluations']=int(evaluated)
   rec['attempts'].append(dict(attempt=attempt+1,exit_code=code,test_evaluations=int(evaluated)))
   rec['status']='completed' if complete else ('unfinished_deadline' if code is None or time.time()>=end else 'technical_failure')
   if complete or evaluated or rec['status']=='unfinished_deadline':break
  (out/'run_status.json').write_text(json.dumps(rec,indent=2),encoding='utf-8')
  runs.append(rec)
  print(json.dumps(rec),flush=True)
(O/'seeds'/'orchestration_complete.json').write_text(json.dumps(runs,indent=2),encoding='utf-8')
