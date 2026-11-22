import os,time,json,hashlib,sys,random
from pathlib import Path
import numpy as np,pandas as pd,torch
from torch import nn
from sklearn.metrics import roc_auc_score
R=Path.cwd(); O=R/'research_audit/revision_dkt_2026_11_16'; SEED=int(sys.argv[1]); BASE=O; O=BASE/"seeds"/f"dkt_{SEED}"; O.mkdir(parents=True,exist_ok=True); DEADLINE=json.loads((BASE/"gpu_budget_seeds.json").read_text())["deadline_unix"]
START=time.time(); torch.set_num_threads(2); torch.manual_seed(SEED); torch.cuda.manual_seed_all(SEED); np.random.seed(SEED); random.seed(SEED)
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def save(name,obj): (O/name).write_text(json.dumps(obj,indent=2,ensure_ascii=False,allow_nan=False),encoding='utf-8')
def metric(y,p):
 p=np.clip(np.asarray(p,dtype=float),1e-7,1-1e-7); y=np.asarray(y,dtype=float); b=float(np.mean((p-y)**2))
 return dict(auc=float(roc_auc_score(y,p)) if len(np.unique(y))==2 else None,log_loss=float(-np.mean(y*np.log(p)+(1-y)*np.log(1-p))),brier=b,rmse=b**.5,accuracy=float(np.mean((p>=.5)==y)))
def scopes(f,p):
 out={'overall_interaction':dict(n_interactions=len(f),group_count=1,defined_auc_groups=1,**metric(f.correct,p))}
 for scope,col in [('macro_learner','student_id'),('macro_skill','skill_id')]:
  a=[metric(f.loc[idx,'correct'],p[idx]) for idx in f.groupby(col).groups.values()]
  out[scope]=dict(n_interactions=len(f),group_count=len(a),defined_auc_groups=sum(x['auc'] is not None for x in a),**{k:float(np.mean([x[k] for x in a if x[k] is not None])) for k in a[0]})
 return out
DATA=R/'research_plan/assistments/derived/candidate_kt_dataset.csv'
assert sha(DATA)=='0f5314ef183a7fe480f9d6f577c6a1261c48f7215827ba6388b2b0fcdb944502'
# Read train/validation only into model frames; test data is not constructed until training locks.
def load(split):
 parts=[]
 for c in pd.read_csv(DATA,chunksize=50000):
  a=c[c.learner_split==split]
  if len(a): parts.append(a)
 f=pd.concat(parts,ignore_index=True).sort_values(['student_id','event_sequence_index','interaction_order'],kind='stable').reset_index(drop=True)
 expected={'train':(237291,2914),'validation':(52789,624),'test':(47921,625)}
 assert (len(f),f.student_id.nunique())==expected[split]
 manifest=json.loads((R/'final_research/rq1/split_manifest.json').read_text())
 assert set(f.student_id)==set(manifest['learner_ids'][split])
 return f
train=load('train'); val=load('validation'); skills=sorted(train.skill_id.unique()); sm={int(s):i for i,s in enumerate(skills)}; K=len(sm)+1
# One time step per event, averaged co-tagged interaction inputs. A zero BOS precedes event 1.
def sequences(f):
 seq=[]
 for _,g in f.groupby('student_id',sort=True):
  es=list(g.groupby('event_sequence_index',sort=True)); n=len(es)
  x=np.zeros((n,2*K),np.float32); targets=[]; prev=np.zeros(2*K,np.float32)
  for t,(_,e) in enumerate(es):
   x[t]=prev; prev=np.zeros(2*K,np.float32)
   for row in e.itertuples():
    k=sm.get(int(row.skill_id),K-1); prev[k+int(row.correct)*K]+=1/len(e); targets.append((t,k,int(row.correct),row.Index))
  seq.append((x,targets))
 return seq
tr=sequences(train); va=sequences(val)
class DKT(nn.Module):
 def __init__(self):
  super().__init__(); self.lstm=nn.LSTM(2*K,128,batch_first=True); self.drop=nn.Dropout(.2); self.head=nn.Linear(128,K)
 def forward(self,x,h):
  z,h=self.lstm(x,h); return self.head(self.drop(z)),h
model=DKT().cuda(); opt=torch.optim.Adam(model.parameters(),lr=.001)
def epoch(seq,training=False):
 model.train(training); inds=np.random.permutation(len(seq)) if training else np.arange(len(seq)); probs={}; total=0.; count=0
 for start in range(0,len(inds),32):
  if time.time()>=DEADLINE:raise TimeoutError("seed budget deadline")
  batch=[seq[i] for i in inds[start:start+32]]; length=max(len(a[0]) for a in batch); h=None
  for off in range(0,length,100):
   width=min(100,length-off); x=np.zeros((len(batch),width,2*K),np.float32); bi=[]; ti=[]; ki=[]; yy=[]; rows=[]
   for b,(xx,tar) in enumerate(batch):
    n=max(0,min(width,len(xx)-off))
    if n:x[b,:n]=xx[off:off+n]
    for t,k,y,row in tar:
     if off<=t<off+width:bi.append(b);ti.append(t-off);ki.append(k);yy.append(y);rows.append(row)
   if not yy:continue
   with torch.set_grad_enabled(training):
    z,h=model(torch.from_numpy(x).cuda(),h); logits=z[bi,ti,ki]; y=torch.tensor(yy,dtype=torch.float32,device="cuda"); loss=nn.functional.binary_cross_entropy_with_logits(logits,y)
    if training:
     opt.zero_grad();loss.backward();nn.utils.clip_grad_norm_(model.parameters(),5.);opt.step()
    h=tuple(a.detach() for a in h)
   total+=loss.item()*len(yy);count+=len(yy)
   if not training:probs.update(zip(rows,torch.sigmoid(logits).detach().cpu().numpy().astype(float)))
 return total/count,np.array([probs[i] for i in range(count)]) if not training else None
logs=[]; best=float('inf'); stale=0; cpu0=time.process_time(); wall0=time.time()
for ep in range(1,31):
 t=time.time();c=time.process_time();tl,_=epoch(tr,True);vl,_=epoch(va);rec=dict(epoch=ep,train_log_loss=tl,validation_log_loss=vl,wall_seconds=time.time()-t,cpu_seconds=time.process_time()-c);logs.append(rec);save('training_log.json',logs);print(json.dumps(rec),flush=True)
 if vl<best-1e-5:
  best=vl;stale=0;torch.save(model.state_dict(),O/'dkt_best.pt');save('selection.json',dict(epoch=ep,validation_log_loss=vl,seed=SEED))
 else:stale+=1
 if stale>=5:break
 if time.time()>=DEADLINE:raise TimeoutError("seed budget deadline")
training_cpu=time.process_time()-cpu0;training_wall=time.time()-wall0
save('training_complete.json',dict(cpu_seconds=training_cpu,wall_seconds=training_wall,epochs=len(logs)))
checkpoint=O/'dkt_best.pt';save('dkt_checkpoint_lock.json',dict(sha256=sha(checkpoint),locked_at=time.time()))
if time.time()>=DEADLINE:raise TimeoutError('seed budget deadline')
model.load_state_dict(torch.load(checkpoint,weights_only=True));test=load('test');te=sequences(test)
save('dkt_test_evaluation_started.json',dict(test_evaluations=1,started_at=time.time()))
_,dp=epoch(te)
pred=test[['student_id','skill_id','event_sequence_index','interaction_order','correct']].copy();pred['dkt']=dp;pred.to_csv(O/'dkt_test_predictions.csv.gz',index=False)
save('dkt_attempt.json',dict(status='completed',test_evaluations=1,seed=SEED))
