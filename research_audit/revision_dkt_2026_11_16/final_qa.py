# Independent final audit; reads saved predictions, never runs a model or selects a checkpoint.
import json,hashlib,ast
from pathlib import Path
import numpy as np,pandas as pd
R=Path.cwd();O=R/'research_audit/revision_dkt_2026_11_16'
p=pd.read_csv(O/'test_predictions.csv.gz'); frozen=pd.read_csv(R/'final_research/rq1/final_run/test_predictions.csv.gz')
print('frozen columns',list(frozen.columns))
# Frozen metric functions executed from read-only source, with no package import or file writes.
src=ast.parse((R/'research_plan/final_experiments/rq1_methods.py').read_text(encoding='utf-8'))
nodes=[n for n in src.body if isinstance(n,ast.FunctionDef) and n.name in ['auc_score','binary_metrics']]
ns={'np':np};exec(compile(ast.Module(body=nodes,type_ignores=[]),'frozen_metrics','exec'),ns)
res=json.loads((O/'RESULTS.json').read_text(encoding='utf-8')); checks={}
for model,col in [('BKT','bkt'),('DKT','dkt')]:
 m=ns['binary_metrics'](p.correct.to_numpy(),p[col].to_numpy()); reported=res['models'][model]['overall_interaction']
 checks[model]={k:abs(v-reported[k]) for k,v in m.items()};assert max(checks[model].values())<1e-12
key=['student_id','skill_id','interaction_order']; merged=p.merge(frozen,on=key,suffixes=('_new','_frozen'),validate='one_to_one');assert len(merged)==47921
err=float(np.max(np.abs(merged.bkt-merged.bkt_probability)));assert err<1e-12
out=dict(status='PASS',n=47921,pooled_metric_absolute_differences=checks,max_bkt_probability_difference_from_frozen=err,source='rq1_methods.binary_metrics exact source; saved predictions only')
(O/'FINAL_QA.json').write_text(json.dumps(out,indent=2),encoding='utf-8');print(json.dumps(out))
# Check all macro summaries against the exact frozen metric function too.
macro_checks={}
for model,col in [('BKT','bkt'),('DKT','dkt')]:
 macro_checks[model]={}
 for scope,keycol in [('macro_learner','student_id'),('macro_skill','skill_id')]:
  vals=[ns['binary_metrics'](g.correct.to_numpy(),g[col].to_numpy()) for _,g in p.groupby(keycol)]
  expected={k:float(np.nanmean([v[k] for v in vals])) for k in vals[0]}
  diffs={k:abs(v-res['models'][model][scope][k]) for k,v in expected.items()}
  assert max(diffs.values())<1e-12;macro_checks[model][scope]=diffs
out['macro_metric_absolute_differences']=macro_checks
(O/'FINAL_QA.json').write_text(json.dumps(out,indent=2),encoding='utf-8')
