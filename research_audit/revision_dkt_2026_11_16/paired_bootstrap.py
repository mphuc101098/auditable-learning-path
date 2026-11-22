import json,time
from pathlib import Path
import numpy as np,pandas as pd
from sklearn.metrics import roc_auc_score
O=Path(r'./research_audit/revision_dkt_2026_11_16');f=pd.read_csv(O/'test_predictions.csv.gz');rng=np.random.default_rng(20260818)
groups=[np.asarray(v) for v in f.groupby('student_id',sort=True).groups.values()];y=f.correct.to_numpy(); cols=[c for c in ['dkt','akt','gkt'] if c in f]
def m(y,p):
 p=np.clip(p,1e-7,1-1e-7)
 return np.array([roc_auc_score(y,p) if len(np.unique(y))==2 else np.nan,-np.mean(y*np.log(p)+(1-y)*np.log(1-p)),np.mean((p-y)**2)])
p={c:f[c].to_numpy() for c in ['bkt']+cols}; orient=np.array([1,-1,-1]);obs={c:(m(y,p[c])-m(y,p['bkt']))*orient for c in cols};s={c:[] for c in cols};start=time.time()
for r in range(1000):
 idx=np.concatenate([groups[i] for i in rng.integers(len(groups),size=len(groups))]);b=m(y[idx],p['bkt'][idx])
 for c in cols:s[c].append((m(y[idx],p[c][idx])-b)*orient)
 if (r+1)%100==0:print(r+1,flush=True)
res={}
for c in cols:
 a=np.array(s[c]);ld=np.array([(m(y[idx],p[c][idx])-m(y[idx],p['bkt'][idx]))*orient for idx in groups]);res[c]={}
 for k,name in enumerate(['auc','log_loss','brier']):
  q=np.nanquantile(a[:,k],[.025,.975]);v=ld[:,k];v=v[np.isfinite(v)];sd=np.std(v,ddof=1)
  res[c][name]=dict(pooled_signed_gain=float(obs[c][k]),ci_low=float(q[0]),ci_high=float(q[1]),paired_learner_mean_gain=float(np.mean(v)),standardized_paired_learner_gain=float(np.mean(v)/sd) if sd>0 else None,defined_learners=len(v))
(O/'paired_learner_bootstrap.json').write_text(json.dumps(dict(seed=20260818,replicates=1000,unit='learner',interval='percentile_95',equivalence_test=False,models=res,wall_seconds=time.time()-start),indent=2),encoding='utf-8')
