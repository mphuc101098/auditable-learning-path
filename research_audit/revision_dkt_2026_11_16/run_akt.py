import importlib.util,json,time,sys,random,hashlib
from pathlib import Path
import torch,numpy as np,pandas as pd
R=Path.cwd();O=R/'research_audit/revision_dkt_2026_11_16';D=Path(r'artifacts/revision_dkt_2026_11_16');SEED=20260818;START=time.time()
torch.set_num_threads(2);torch.manual_seed(SEED);np.random.seed(SEED);random.seed(SEED)
def save(n,o):(O/n).write_text(json.dumps(o,indent=2,allow_nan=False),encoding='utf-8')
src=(D/'untrusted_source/akt.py').read_text(encoding='utf-8')
old='src_mask = (torch.from_numpy(nopeek_mask) == 0).to(device)'
new='''src_mask = (torch.from_numpy(nopeek_mask) == 0).to(device)
        events = EVENT_INDEX
        src_mask = ((events[:, None, :] <= events[:, :, None]) if mask == 1 else (events[:, None, :] < events[:, :, None])).unsqueeze(1)'''
assert src.count(old)==1;patched=src.replace(old,new)
old2='scores = F.softmax(scores, dim=-1)';new2='scores = F.softmax(scores, dim=-1) * mask.to(scores.dtype)';assert patched.count(old2)==1;patched=patched.replace(old2,new2)
install=D/'venv/Lib/site-packages/revision_models';install.mkdir(exist_ok=True);p=install/'akt_event.py';p.write_text(patched,encoding='utf-8')
save('akt_adapter_provenance.json',dict(original_sha256=hashlib.sha256(src.encode()).hexdigest(),patched_sha256=hashlib.sha256(p.read_bytes()).hexdigest(),installed_path=str(p),replacements=[dict(old=old,new=new),dict(old=old2,new=new2)]))
spec=importlib.util.spec_from_file_location('isolated_akt_event',p);mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod);mod.device=torch.device('cpu')
def load(split):
 frames=[c[c.learner_split==split] for c in pd.read_csv(R/'research_plan/assistments/derived/candidate_kt_dataset.csv',chunksize=50000)]
 f=pd.concat(frames,ignore_index=True).sort_values(['student_id','event_sequence_index','interaction_order'],kind='stable').reset_index(drop=True)
 assert len(f)=={'train':237291,'validation':52789,'test':47921}[split];return f
trf=load('train');vaf=load('validation');sm={int(s):i for i,s in enumerate(sorted(trf.skill_id.unique()))};K=len(sm)+1
model=mod.AKT(n_question=K,n_pid=0,d_model=128,n_blocks=1,dropout=.2,d_ff=256,final_fc_dim=256,num_attn_heads=8);opt=torch.optim.Adam(model.parameters(),lr=.001)
def chunks(f):
 out=[]
 for _,g in f.groupby('student_id',sort=True):
  q=np.array([sm.get(int(s),K-1) for s in g.skill_id]);y=g.correct.to_numpy();ev=g.event_sequence_index.to_numpy();ids=g.index.to_numpy();bounds=np.r_[0,np.flatnonzero(np.diff(ev))+1,len(g)];e=0
  while e<len(bounds)-1:
   end=e+1
   while end<len(bounds)-1 and bounds[end+1]-bounds[e]<=128:end+=1
   ctx=e
   while ctx>0 and bounds[e]-bounds[ctx-1]<=128:ctx-=1
   a,b,c=bounds[ctx],bounds[e],bounds[end];out.append((q[a:c],y[a:c],ev[a:c],ids[a:c],b-a));e=end
 return out
tr=chunks(trf);va=chunks(vaf)
def batch_arrays(batch):
 B=len(batch);L=max(len(s[0]) for s in batch);q=np.zeros((B,L),np.int64);y=np.zeros((B,L),np.int64);ev=np.full((B,L),1000000000,np.int64);mask=np.zeros((B,L),bool);ids=[]
 for i,(qq,yy,ee,idx,start) in enumerate(batch):
  n=len(qq);q[i,:n]=qq;y[i,:n]=yy;ev[i,:n]=ee;mask[i,start:n]=True;ids.extend(idx[start:])
 return torch.tensor(q),torch.tensor(y),torch.tensor(ev),torch.tensor(mask),ids
# Train-only causal checks, including all cold-start co-tags and future-label perturbation.
model.eval();q,y,ev,mask,ids=batch_arrays(tr[:2]);mod.EVENT_INDEX=ev
with torch.no_grad():
 a,_=model(q,y); yy=y.clone();boundary=ev[:,min(2,ev.shape[1]-1)];perturb=ev>=boundary[:,None];yy[perturb]=1-yy[perturb];b,_=model(q,yy);current_or_before=ev<=boundary[:,None];delta=float((a[current_or_before]-b[current_or_before]).abs().max())
 assert delta<1e-7,(delta,'label leakage');assert torch.isfinite(a).all()
save('akt_causality_qa.json',dict(status='PASS',train_only=True,max_current_or_past_prediction_change_after_current_and_future_label_flip=delta))
def epoch(seqs,training=False):
 model.train(training);order=np.random.permutation(len(seqs)) if training else np.arange(len(seqs));total=0.;count=0;pred={}
 for start in range(0,len(order),16):
  q,y,ev,mask,ids=batch_arrays([seqs[i] for i in order[start:start+16]]);mod.EVENT_INDEX=ev
  with torch.set_grad_enabled(training):
   p,reg=model(q,y);v=p[mask];target=y[mask].float();loss=torch.nn.functional.binary_cross_entropy(v,target)
   if training:
    opt.zero_grad();(loss+reg).backward();torch.nn.utils.clip_grad_norm_(model.parameters(),5.);opt.step()
  total+=float(loss.detach())*len(ids);count+=len(ids)
  if not training:pred.update(zip(ids,v.detach().numpy().astype(float)))
 assert count==sum(len(x[0])-x[4] for x in seqs)
 return total/count,np.array([pred[i] for i in range(count)]) if not training else None
logs=[];best=float('inf');stale=0;c0=time.process_time();t0=time.time()
for ep in range(1,31):
 t=time.time();c=time.process_time();tl,_=epoch(tr,True);vl,_=epoch(va);rec=dict(epoch=ep,train_log_loss=tl,validation_log_loss=vl,cpu_seconds=time.process_time()-c,wall_seconds=time.time()-t);logs.append(rec);save('akt_training_log.json',logs);print(json.dumps(rec),flush=True)
 if ep==1:
  projection=dict(projected_max30_cpu_seconds=rec['cpu_seconds']*30,projected_max30_wall_seconds=rec['wall_seconds']*30);save('akt_runtime_projection.json',projection)
  if projection['projected_max30_cpu_seconds']>10800:
   save('akt_attempt.json',dict(status='stopped_projection',reason='CPU projection exceeds3h',test_evaluations=0,**projection));sys.exit(3)
 if vl<best-1e-5:
  best=vl;stale=0;torch.save(model.state_dict(),O/'akt_best.pt');save('akt_selection.json',dict(epoch=ep,validation_log_loss=vl,seed=SEED))
 else:stale+=1
 if stale>=5:break
 if time.time()-START>18000:raise RuntimeError('wall guard')
save('akt_training_complete.json',dict(cpu_seconds=time.process_time()-c0,wall_seconds=time.time()-t0,epochs=len(logs)))
model.load_state_dict(torch.load(O/'akt_best.pt',weights_only=True));tf=load('test');_,p=epoch(chunks(tf));pd.DataFrame({'akt':p}).to_csv(O/'akt_test_predictions.csv',index=False);save('akt_attempt.json',dict(status='completed',test_evaluations=1,seed=SEED))
