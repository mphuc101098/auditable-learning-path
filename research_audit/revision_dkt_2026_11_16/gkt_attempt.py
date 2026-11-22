import importlib.util,json,hashlib,time,ast
from pathlib import Path
import torch,numpy as np,pandas as pd
R=Path.cwd();O=R/'research_audit/revision_dkt_2026_11_16';D=Path(r'artifacts/revision_dkt_2026_11_16/untrusted_source')
torch.set_num_threads(2);torch.manual_seed(20260818);start=time.time();cpu=time.process_time();provenance={}
for name in ['akt','gkt']:
 p=D/(name+'.py');src=p.read_text(encoding='utf-8');tree=ast.parse(src)
 assert not any(isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id in {'open','eval','exec','compile','__import__'} for n in ast.walk(tree))
 provenance[name]=dict(path=str(p),sha256=hashlib.sha256(p.read_bytes()).hexdigest(),url='https://github.com/pykt-team/pykt-toolkit/blob/main/pykt/models/'+name+'.py',imports=[ast.unparse(n) for n in tree.body if isinstance(n,(ast.Import,ast.ImportFrom))])
(O/'source_provenance.json').write_text(json.dumps(provenance,indent=2),encoding='utf-8')
spec=importlib.util.spec_from_file_location('isolated_gkt',D/'gkt.py');mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod);mod.device='cpu'
f=pd.read_csv(R/'research_plan/assistments/derived/candidate_kt_dataset.csv');f=f[f.learner_split=='train'];skills=sorted(f.skill_id.unique());sm={s:i for i,s in enumerate(skills)};K=len(sm)+1
q=np.zeros((8,20),dtype=np.int64);y=np.zeros_like(q)
for b,(_,g) in enumerate(list(f.groupby('student_id',sort=True))[:8]):
 g=g.head(20);q[b,:len(g)]=[sm[s] for s in g.skill_id];y[b,:len(g)]=g.correct
model=mod.GKT(K,64,64,graph_type='dense',graph=(torch.ones(K,K)-torch.eye(K))/(K-1),dropout=.2)
try:
 pred=model(torch.tensor(q),torch.tensor(y));loss=torch.nn.functional.binary_cross_entropy(pred,torch.tensor(y[:,1:],dtype=torch.float32));loss.backward()
 outcome=dict(status='train_smoke_backward_passed',loss=float(loss.detach()),shape=list(pred.shape),reason='Native output omits first response and sequentially exposes co-tags; no valid all-row test adapter yet')
except Exception as e:
 outcome=dict(status='not_run_full_training',reason='Unmodified pyKT GKT train-only forward/backward smoke failed; native API also omits cold starts and is not event-synchronous',error_type=type(e).__name__,error=str(e))
outcome.update(cpu_seconds=time.process_time()-cpu,wall_seconds=time.time()-start,seed=20260818,test_evaluations=0,full_training=False)
(O/'gkt_attempt.json').write_text(json.dumps(outcome,indent=2),encoding='utf-8');print(json.dumps(outcome))
