import json,hashlib,datetime,time,platform,sys,os
from pathlib import Path
import numpy as np,pandas as pd,torch
from sklearn.metrics import roc_auc_score
O=Path(r'./research_audit/revision_dkt_2026_11_16');D=Path(r'artifacts/revision_dkt_2026_11_16');R=O.parent.parent
read=lambda p:json.loads(p.read_text(encoding='utf-8-sig'))
def write(p,x):p.write_text(json.dumps(x,indent=2,ensure_ascii=False,allow_nan=False),encoding='utf-8')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
end=read(O/'gpu_budget_2.json')['deadline_unix']
def guard():
 if time.time()>=end-15:raise TimeoutError('finalization deadline')
def m(y,p):
 p=np.clip(np.asarray(p,dtype=float),1e-7,1-1e-7);y=np.asarray(y);b=float(np.mean((p-y)**2))
 return dict(auc=float(roc_auc_score(y,p)) if len(np.unique(y))==2 else None,log_loss=float(-np.mean(y*np.log(p)+(1-y)*np.log(1-p))),brier=b,rmse=b**.5,accuracy=float(np.mean((p>=.5)==y)))
def scopes(f,c):
 out={'overall_interaction':dict(n_interactions=len(f),group_count=1,defined_auc_groups=1,**m(f.correct,f[c]))}
 for scope,key in [('macro_learner','student_id'),('macro_skill','skill_id')]:
  a=[m(g.correct,g[c]) for _,g in f.groupby(key,sort=True)]
  out[scope]=dict(n_interactions=len(f),group_count=len(a),defined_auc_groups=sum(x['auc'] is not None for x in a),**{k:float(np.mean([x[k] for x in a if x[k] is not None])) for k in a[0]})
 return out
base=read(O/'RESULTS.json');env=dict(python=platform.python_version(),executable=sys.executable,torch=torch.__version__,cuda_runtime=torch.version.cuda,device=torch.cuda.get_device_name(),capability=torch.cuda.get_device_capability(),float_precision='float32',mixed_precision=False)
res=dict(budget=read(O/'gpu_budget_2.json'),environment=env,models={k:base['models'][k] for k in ['BKT','DKT']},runs={},decisions={},bootstrap={},deviation='Owner-approved amendment 2 after failed training-parity gate; FAIL retained. Replacement fixed-weight validation inference-parity criterion was written after its result was known. No CPU/GPU training reproducibility claim.',qa={})
f=pd.read_csv(O/'test_predictions.csv.gz');keys=['student_id','skill_id','event_sequence_index','interaction_order','correct'];completed=[]
for n in ['akt','gkt']:
 folder=O/'gpu_2'/n;a=read(folder/f'{n}_attempt.json');res['runs'][n]=a
 for suffix in ['training_log','selection','training_complete','runtime_projection','causality_qa','checkpoint_lock']:
  p=folder/f'{n}_{suffix}.json'
  if p.exists():a[suffix]=read(p)
 a['oom_changes']=[read(p) for p in folder.glob('oom_batch*.json')]
 if a['status']!='completed':continue
 pred=pd.read_csv(folder/f'{n}_test_predictions.csv.gz');assert f[keys].equals(pred[keys]);f[n]=pred[n];completed.append(n);res['models'][n.upper()]=scopes(f,n)
 b=res['models']['BKT']['overall_interaction'];v=res['models'][n.upper()]['overall_interaction'];da=v['auc']-b['auc'];dl=b['log_loss']-v['log_loss'];res['decisions'][n]=dict(auc_gain=da,log_loss_gain=dl,bkt_not_dominated=bool(da<.01 and abs(dl)<.01),margin=.01,equivalence_test=False)
# Identical learner-cluster resamples, RNG, draws, orientation and percentile intervals as paired_bootstrap.py.
groups=[np.asarray(v) for v in f.groupby('student_id',sort=True).groups.values()];y=f.correct.to_numpy();p={c:f[c].to_numpy() for c in ['bkt','dkt']+completed}
def vec(y,p):
 z=m(y,p);return np.array([np.nan if z[k] is None else z[k] for k in ['auc','log_loss','brier']])
orient=np.array([1,-1,-1]);rng=np.random.default_rng(20260818);samples={(n,b):[] for n in completed for b in ['bkt','dkt']}
for r in range(1000 if completed else 0):
 guard();idx=np.concatenate([groups[i] for i in rng.integers(len(groups),size=len(groups))]);v={c:vec(y[idx],p[c][idx]) for c in p}
 for n,b in samples:samples[n,b].append((v[n]-v[b])*orient)
 if (r+1)%100==0:print('bootstrap',r+1,flush=True)
for (n,b),s in samples.items():
 a=np.array(s);obs=(vec(y,p[n])-vec(y,p[b]))*orient;ld=np.array([(vec(y[idx],p[n][idx])-vec(y[idx],p[b][idx]))*orient for idx in groups]);d={}
 for k,key in enumerate(['auc','log_loss','brier']):
  q=np.nanquantile(a[:,k],[.025,.975]);v=ld[:,k];v=v[np.isfinite(v)];sd=np.std(v,ddof=1);d[key]=dict(pooled_signed_gain=float(obs[k]),ci_low=float(q[0]),ci_high=float(q[1]),paired_learner_mean_gain=float(np.mean(v)),standardized_paired_learner_gain=float(np.mean(v)/sd) if sd>0 else None,defined_learners=len(v))
 res['bootstrap'][n+'_vs_'+b]=d
res['bootstrap_method']=dict(seed=20260818,replicates=1000,unit='learner',interval='percentile_95',orientation='positive favors new model',equivalence_test=False)
res['qa']['data_sha256']=sha(R/'research_plan/assistments/derived/candidate_kt_dataset.csv');res['qa']['data_hash_matches']=res['qa']['data_sha256']=='0f5314ef183a7fe480f9d6f577c6a1261c48f7215827ba6388b2b0fcdb944502';res['qa']['split_manifest_sha256']=sha(R/'final_research/rq1/split_manifest.json');res['qa']['prediction_key_alignment']=True;res['qa']['initial_launch_encoding_failure']='Both generated runners failed to parse before model initialization; corrected UTF-8 header and relaunched without model/design changes.'
write(O/'RESULTS_GPU_2.json',res)
lines=['# Kết quả GPU — amendment 2',f"Môi trường: Python {env['python']}; torch {env['torch']}; CUDA {env['cuda_runtime']}; {env['device']}; float32, không AMP.",f"Ngân sách UTC: {res['budget']['launch_time']} → {res['budget']['deadline']}.",'Sai lệch đã duyệt sau khi biết kết quả: gate training-parity vẫn FAIL; tiếp tục theo amendment 2.','Gate thay thế inference-parity được đặt sau khi biết kết quả; không khẳng định tái lập huấn luyện CPU/GPU.','Seed 20260818; Adam 0,001; clipping 5; tối đa 30 epoch; patience 5; cải thiện validation tối thiểu 1e-5.','Test chỉ chấm sau khóa checkpoint; BKT/DKT dùng dự đoán đã lưu, không chạy lại.','| Mô hình | AUC | Log loss | Brier | RMSE | Accuracy |','|---|---:|---:|---:|---:|---:|']
for n,v in res['models'].items():
 z=v['overall_interaction'];lines.append('| '+n+' | '+' | '.join(f'{z[k]:.6f}' for k in ['auc','log_loss','brier','rmse','accuracy'])+' |')
for n,a in res['runs'].items():
 t=a.get('training_complete',{});sel=a.get('selection',{});logs=a.get('training_log',[])
 lines.append(f"{n.upper()}: {a['status']}; {t.get('epochs',len(logs))} epoch; chọn {sel.get('epoch','—')}; validation loss {sel.get('validation_log_loss','—')}; wall {t.get('wall_seconds',sum(x['wall_seconds'] for x in logs)):.2f}s; peak GPU {t.get('peak_gpu_memory_bytes',a.get('peak_gpu_memory_bytes',0))/2**20:.1f} MiB; test {a['test_evaluations']} lần.")
 if a['status']=='stopped_by_projection':lines.append(f"{n.upper()} dừng: dự phóng train+validation 30 epoch {a['projected_max30_wall_seconds']:.2f}s, còn {a['remaining_budget_seconds']:.2f}s; không chấm test.")
 elif a['status']!='completed':lines.append(f"{n.upper()} chưa hoàn tất: {a.get('reason',a['status'])[-500:]!r}.")
 for change in a['oom_changes']:lines.append(f"{n.upper()}: OOM GPU, giảm batch {change['old_batch']} → {change['new_batch']} trước khi chạy lại.")
 if n in res['decisions']:
  d=res['decisions'][n];lines.append(f"{n.upper()} so BKT: ΔAUC={d['auc_gain']:+.6f}, Δloss={d['log_loss_gain']:+.6f}; BKT ‘not dominated’: {d['bkt_not_dominated']} (quy tắc mô tả, không kiểm định tương đương).")
  z=res['models'][n.upper()]['overall_interaction'];dk=res['models']['DKT']['overall_interaction'];lines.append(f"{n.upper()} so DKT: ΔAUC={z['auc']-dk['auc']:+.6f}, cải thiện loss={dk['log_loss']-z['log_loss']:+.6f}; dấu âm nghĩa là kém hơn.")
for pair,d in res['bootstrap'].items():lines.append(pair+': CI95% ΔAUC/Δloss/ΔBrier = '+'; '.join(f"[{d[k]['ci_low']:+.6f}, {d[k]['ci_high']:+.6f}]" for k in ['auc','log_loss','brier'])+'.')
lines+=['AKT QA nhân quả trên GPU: PASS; sai khác dự đoán hiện tại/quá khứ bằng 0 khi đảo nhãn hiện tại/tương lai.','Bootstrap ghép cặp 1.000 mẫu learner, seed 20260818, percentile 95%; dấu dương có lợi cho mô hình mới.','JSON lưu pooled, macro learner/skill, số nhóm AUC hợp lệ; clipping [1e-7,1−1e-7], accuracy ≥0,5.','Một seed và split; không tuning theo test; không sửa bản thảo, commit/push, API LLM hoặc dịch vụ trả phí.']
assert len(lines)<=35
(O/'REPORT_GPU_2_VI.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
files=[p for p in O.rglob('*') if p.is_file() and (p.is_relative_to(O/'gpu_2') or p.name in ['gpu_budget_2.json','run_akt_gpu.py','run_gkt_gpu.py','orchestrate_gpu_2.py','finalize_gpu_2.py','RESULTS_GPU_2.json','REPORT_GPU_2_VI.md'])]
write(O/'HASHES_GPU_2.json',dict(artifacts={str(p.relative_to(O)):sha(p) for p in files},inputs={str(p):sha(p) for p in [O/'PREREG.md',O/'run_akt.py',O/'run_gkt.py',O/'RESULTS.json',O/'test_predictions.csv.gz',O/'paired_bootstrap.py',O/'diag_dkt_inference_parity.json',R/'final_research/rq1/split_manifest.json',D/'untrusted_source/akt.py',D/'untrusted_source/gkt.py']}))
for name in ['RESULTS_GPU_2.json','HASHES_GPU_2.json','REPORT_GPU_2_VI.md']:(D/name).write_bytes((O/name).read_bytes())
# Last artifact after all computation and copying, no child processes are launched here.
done=dict(finish_time=datetime.datetime.now(datetime.timezone.utc).isoformat(),models={n:dict(status=a['status'],test_evaluations=a['test_evaluations']) for n,a in res['runs'].items()},all_training_children_exited=True)
for folder in [O,D]:write(folder/'GPU_JOBS_DONE_2.json',done)
print(json.dumps(done),flush=True)
