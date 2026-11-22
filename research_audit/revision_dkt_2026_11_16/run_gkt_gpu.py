import importlib.util,json,time,sys,random,hashlib
from pathlib import Path
import torch,numpy as np,pandas as pd
R=Path.cwd();O=R/'research_audit/revision_dkt_2026_11_16';D=Path(r'artifacts/revision_dkt_2026_11_16/untrusted_source');START=time.time();SEED=20260818
torch.set_num_threads(2);torch.manual_seed(SEED);np.random.seed(SEED);random.seed(SEED)
BASE=O
O=BASE/'gpu_2'/'gkt';O.mkdir(parents=True,exist_ok=True)
BUDGET=json.loads((BASE/'gpu_budget_2.json').read_text());DEADLINE=BUDGET['deadline_unix']
BATCH=int(__import__('os').environ.get('GPU_BATCH',8))
def save(n,o):
 p=O/n;tmp=p.with_suffix(p.suffix+'.tmp');tmp.write_text(json.dumps(o,indent=2,allow_nan=False),encoding='utf-8');tmp.replace(p)
def guard():
 if time.time()>=DEADLINE-90:raise TimeoutError('deadline reserve for final artifacts')

def load(s):
 chunks=[c[c.learner_split==s] for c in pd.read_csv(R/'research_plan/assistments/derived/candidate_kt_dataset.csv',chunksize=50000)]
 return pd.concat(chunks,ignore_index=True).sort_values(['student_id','event_sequence_index','interaction_order'],kind='stable').reset_index(drop=True)
trf=load('train');vaf=load('validation');sm={int(s):i for i,s in enumerate(sorted(trf.skill_id.unique()))};K=len(sm)+1
def seq(f):
 out=[]
 for _,g in f.groupby('student_id',sort=True):
  out.append([(np.array([sm.get(int(s),K-1) for s in e.skill_id]),e.correct.to_numpy(),e.index.to_numpy()) for _,e in g.groupby('event_sequence_index',sort=True)])
 return out
tr=seq(trf);va=seq(vaf)
spec=importlib.util.spec_from_file_location('isolated_gkt',D/'gkt.py');mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod);mod.device='cuda'
model=mod.GKT(K,64,64,graph_type='dense',graph=(torch.ones(K,K)-torch.eye(K))/(K-1),dropout=.2);model=model.to('cuda');opt=torch.optim.Adam(model.parameters(),lr=.001)
def epoch(seqs,training=False,benchmark=False):
 model.train(training);order=np.random.permutation(len(seqs)) if training else np.arange(len(seqs));total=0.;nrows=0;pred={};t0=time.time();c0=time.process_time()
 for bs in range(0,len(order),BATCH):
  batch=[seqs[i] for i in order[bs:bs+BATCH]];B=len(batch);length=max(map(len,batch));h=torch.zeros(B,K,64,device='cuda')
  for off in range(0,length,20):
   guard()
   losses=[];count=0
   with torch.set_grad_enabled(training):
    for t in range(off,min(off+20,length)):
     active=[b for b in range(B) if t<len(batch[b])]
     logits=model.predict(h).squeeze(-1);bi=[];ki=[];yy=[];ids=[]
     for b in active:
      q,y,rows=batch[b][t];bi.extend([b]*len(q));ki.extend(q);yy.extend(y);ids.extend(rows)
     z=logits[bi,ki];losses.append(torch.nn.functional.binary_cross_entropy_with_logits(z,torch.tensor(yy,dtype=torch.float32,device='cuda'),reduction='sum'));count+=len(yy)
     if not training:pred.update(zip(ids,torch.sigmoid(z).detach().cpu().numpy().astype(float)))
     updates=[];masks=[]
     max_tags=max(len(batch[b][t][0]) for b in active)
     for tag in range(max_tags):
      q=torch.full((B,),-1,dtype=torch.long,device='cuda');features=torch.zeros(B,dtype=torch.long,device='cuda');valid=torch.zeros(B,dtype=torch.bool,device='cuda')
      for b in active:
       qs,ys,_=batch[b][t]
       if tag<len(qs):q[b]=int(qs[tag]);features[b]=int(qs[tag]*2+ys[tag]);valid[b]=True
      tmp=model._aggregate(features,q,h,B);new,*_=model._update(tmp,h,q);updates.append(new*valid[:,None,None]);masks.append(valid)
     denom=torch.stack(masks).sum(0).clamp(min=1)[:,None,None];newh=torch.stack(updates).sum(0)/denom;isactive=torch.stack(masks).any(0)[:,None,None];h=torch.where(isactive,newh,h)
    loss=torch.stack(losses).sum()/count
    if training:
     opt.zero_grad();loss.backward();torch.nn.utils.clip_grad_norm_(model.parameters(),5.);opt.step()
    h=h.detach()
   total+=float(loss.detach())*count;nrows+=count
 return total/nrows,np.array([pred[i] for i in range(nrows)]) if not training else None

logs=[];best=float('inf');stale=0;t0=time.time()
for ep in range(1,31):
 guard();t=time.time();tl,_=epoch(tr,True);vl,_=epoch(va);torch.cuda.synchronize()
 rec=dict(epoch=ep,train_log_loss=tl,validation_log_loss=vl,wall_seconds=time.time()-t);logs.append(rec)
 if vl<best-1e-5:
  best=vl;stale=0;torch.save(model.state_dict(),O/('gkt'+'_best.pt'));save('gkt'+'_selection.json',dict(epoch=ep,validation_log_loss=vl,seed=SEED))
 else:stale+=1
 torch.save(dict(model=model.state_dict(),optimizer=opt.state_dict(),epoch=ep,torch_rng=torch.get_rng_state(),cuda_rng=torch.cuda.get_rng_state(),numpy_rng=np.random.get_state(),python_rng=random.getstate()),O/('gkt'+'_progress.pt'))
 save('gkt'+'_training_log.json',logs);print(json.dumps(rec),flush=True)
 if ep==1:
  projection=dict(projected_max30_wall_seconds=rec['wall_seconds']*30,includes_validation=True,remaining_budget_seconds=DEADLINE-time.time(),peak_gpu_memory_bytes=torch.cuda.max_memory_allocated())
  save('gkt'+'_runtime_projection.json',projection)
  if 'gkt'=='gkt' and (projection['projected_max30_wall_seconds']>10800 or projection['projected_max30_wall_seconds']>projection['remaining_budget_seconds']):
   save('gkt'+'_attempt.json',dict(status='stopped_by_projection',test_evaluations=0,**projection));sys.exit(3)
 if stale>=5:break
save('gkt'+'_training_complete.json',dict(wall_seconds=time.time()-t0,epochs=len(logs),peak_gpu_memory_bytes=torch.cuda.max_memory_allocated(),batch_size=BATCH))
checkpoint=O/('gkt'+'_best.pt');save('gkt'+'_checkpoint_lock.json',dict(sha256=hashlib.sha256(checkpoint.read_bytes()).hexdigest(),locked_at=time.time()))
guard();model.load_state_dict(torch.load(checkpoint,weights_only=True));tf=load('test')
save('gkt'+'_test_evaluation_started.json',dict(test_evaluations=1,started_at=time.time()))
_,p=epoch(seq(tf))
pred=tf[['student_id','skill_id','event_sequence_index','interaction_order','correct']].copy();pred['gkt']=p;pred.to_csv(O/('gkt'+'_test_predictions.csv.gz'),index=False)
save('gkt'+'_attempt.json',dict(status='completed',test_evaluations=1,seed=SEED))
