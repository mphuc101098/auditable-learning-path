import subprocess,json,time,datetime,os,hashlib,traceback,sys
from pathlib import Path
O=Path(r'./research_audit/revision_dkt_2026_11_16');PY=sys.executable
end=json.loads((O/'gpu_budget_2.json').read_text())['deadline_unix']
def save(p,x):p.write_text(json.dumps(x,indent=2),encoding='utf-8')
for name in ['akt','gkt']:
 batch=16 if name=='akt' else 8
 folder=O/'gpu_2'/name;folder.mkdir(parents=True,exist_ok=True)
 while True:
  if time.time()>=end-120:
   save(folder/f'{name}_attempt.json',dict(status='stopped_by_deadline',test_evaluations=0));break
  env=os.environ.copy();env['GPU_BATCH']=str(batch);env['PYTHONDONTWRITEBYTECODE']='1'
  with (folder/f'console_batch{batch}.log').open('w') as log:
   p=subprocess.Popen([PY,'-B',str(O/f'run_{name}_gpu.py')],stdout=log,stderr=subprocess.STDOUT,env=env)
   save(folder/'process.json',dict(pid=p.pid,batch=batch,start=time.time()))
   try:p.wait(timeout=max(1,end-time.time()-100))
   except subprocess.TimeoutExpired:p.kill();p.wait()
  txt=(folder/f'console_batch{batch}.log').read_text()
  if p.returncode==0 or (folder/f'{name}_attempt.json').exists():break
  if ('CUDA out of memory' in txt or 'torch.OutOfMemoryError' in txt) and batch>1 and not (folder/f'{name}_test_evaluation_started.json').exists():
   save(folder/f'oom_batch{batch}.json',dict(reason='demonstrated GPU out of memory',old_batch=batch,new_batch=batch//2,at=time.time()));batch//=2;continue
  status='stopped_by_deadline' if 'TimeoutError' in txt or time.time()>=end-110 else 'failed'
  save(folder/f'{name}_attempt.json',dict(status=status,test_evaluations=int((folder/f'{name}_test_evaluation_started.json').exists()),reason=txt[-3000:]));break
print('TRAINING_JOBS_EXITED',flush=True)
