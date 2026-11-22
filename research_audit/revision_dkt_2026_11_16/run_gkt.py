import importlib.util,json,time,sys,random,hashlib
from pathlib import Path
import torch,numpy as np,pandas as pd
R=Path.cwd();O=R/'research_audit/revision_dkt_2026_11_16';D=Path(r'artifacts/revision_dkt_2026_11_16/untrusted_source');START=time.time();SEED=20260818
torch.set_num_threads(2);torch.manual_seed(SEED);np.random.seed(SEED);random.seed(SEED)
def save(n,o):(O/n).write_text(json.dumps(o,indent=2,allow_nan=False),encoding='utf-8')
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
spec=importlib.util.spec_from_file_location('isolated_gkt',D/'gkt.py');mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod);mod.device='cpu'
model=mod.GKT(K,64,64,graph_type='dense',graph=(torch.ones(K,K)-torch.eye(K))/(K-1),dropout=.2);opt=torch.optim.Adam(model.parameters(),lr=.001)
def epoch(seqs,training=False,benchmark=False):
 model.train(training);order=np.random.permutation(len(seqs)) if training else np.arange(len(seqs));total=0.;nrows=0;pred={};t0=time.time();c0=time.process_time()
 for bs in range(0,len(order),8):
  batch=[seqs[i] for i in order[bs:bs+8]];B=len(batch);length=max(map(len,batch));h=torch.zeros(B,K,64)
  for off in range(0,length,20):
   losses=[];count=0
   with torch.set_grad_enabled(training):
    for t in range(off,min(off+20,length)):
     active=[b for b in range(B) if t<len(batch[b])]
     logits=model.predict(h).squeeze(-1);bi=[];ki=[];yy=[];ids=[]
     for b in active:
      q,y,rows=batch[b][t];bi.extend([b]*len(q));ki.extend(q);yy.extend(y);ids.extend(rows)
     z=logits[bi,ki];losses.append(torch.nn.functional.binary_cross_entropy_with_logits(z,torch.tensor(yy,dtype=torch.float32),reduction='sum'));count+=len(yy)
     if not training:pred.update(zip(ids,torch.sigmoid(z).detach().numpy().astype(float)))
     updates=[];masks=[]
     max_tags=max(len(batch[b][t][0]) for b in active)
     for tag in range(max_tags):
      q=torch.full((B,),-1,dtype=torch.long);features=torch.zeros(B,dtype=torch.long);valid=torch.zeros(B,dtype=torch.bool)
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
  if benchmark and bs//8==9:
   elapsed=time.process_time()-c0;projection=dict(cpu_seconds_observed=elapsed,wall_seconds_observed=time.time()-t0,rows_observed=nrows,rows_full_train=len(trf),projected_max30_cpu_seconds=elapsed/nrows*len(trf)*30,includes_validation=False,method='train-only 10 learner batches; target-row throughput extrapolation')
   save('gkt_runtime_projection.json',projection);print(json.dumps(projection),flush=True)
   if projection['projected_max30_cpu_seconds']>10800:
    save('gkt_attempt.json',dict(status='not_run_full_training',reason='CPU projection exceeds 3h even before validation; stopped after train-only benchmark',test_evaluations=0,seed=SEED,**projection));sys.exit(3)
 return total/nrows,np.array([pred[i] for i in range(nrows)]) if not training else None
logs=[];best=float('inf');stale=0;c0=time.process_time();t0=time.time()
for ep in range(1,31):
 t=time.time();c=time.process_time();tl,_=epoch(tr,True,ep==1);vl,_=epoch(va);rec=dict(epoch=ep,train_log_loss=tl,validation_log_loss=vl,cpu_seconds=time.process_time()-c,wall_seconds=time.time()-t);logs.append(rec);save('gkt_training_log.json',logs);print(json.dumps(rec),flush=True)
 if ep==1 and rec['cpu_seconds']*30>10800:
  save('gkt_attempt.json',dict(status='stopped_projection',reason='full first epoch CPU projection exceeds3h',projected_cpu_seconds=rec['cpu_seconds']*30,test_evaluations=0));sys.exit(3)
 if vl<best-1e-5:best=vl;stale=0;torch.save(model.state_dict(),O/'gkt_best.pt');save('gkt_selection.json',dict(epoch=ep,validation_log_loss=vl,seed=SEED))
 else:stale+=1
 if stale>=5:break
 if time.time()-START>18000:raise RuntimeError('wall guard')
save('gkt_training_complete.json',dict(cpu_seconds=time.process_time()-c0,wall_seconds=time.time()-t0,epochs=len(logs)))
model.load_state_dict(torch.load(O/'gkt_best.pt',weights_only=True));tf=load('test');_,p=epoch(seq(tf));pd.DataFrame({'gkt':p}).to_csv(O/'gkt_test_predictions.csv',index=False);save('gkt_attempt.json',dict(status='completed',test_evaluations=1,seed=SEED))
