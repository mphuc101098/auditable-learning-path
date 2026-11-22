import os,time,json,hashlib,sys,random
from pathlib import Path
import numpy as np,pandas as pd,torch
from torch import nn
from sklearn.metrics import roc_auc_score
R=Path.cwd(); O=R/'research_audit/revision_dkt_2026_11_16'; SEED=20260818
START=time.time(); torch.set_num_threads(2); torch.manual_seed(SEED); np.random.seed(SEED); random.seed(SEED)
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

t0=time.time()
tl,_=epoch(tr,True);vl,p=epoch(va)
torch.cuda.synchronize()
ref=json.loads((O/'training_log.json').read_text())[0]
tolerance=1e-5
result=dict(protocol='one full epoch; original seed, model, batching, dropout, optimizer; train/validation only',torch_version=torch.__version__,tolerance_absolute=tolerance,train_log_loss=tl,validation_log_loss=vl,reference_epoch1=ref,train_absolute_difference=abs(tl-ref['train_log_loss']),validation_absolute_difference=abs(vl-ref['validation_log_loss']),wall_seconds=time.time()-t0,peak_allocated_bytes=torch.cuda.max_memory_allocated(),test_evaluations=0)
result['status']='PASS' if max(result['train_absolute_difference'],result['validation_absolute_difference'])<=tolerance else 'FAIL'
save('dkt_gpu_parity.json',result)
torch.save(model.state_dict(),O/'dkt_gpu_parity_epoch1.pt')
print(json.dumps(result),flush=True)
