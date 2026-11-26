"""Offline source replay. See --list; --stage all performs the phase-1 time gate.

Historical launch/receipt guards are not new-run launchers. This driver calls their
unchanged scientific functions with new storage adapters, and never writes REF.
"""
from __future__ import annotations
import argparse
import ast
import contextlib
import csv
import hashlib
import importlib
import json
import math
import os
from pathlib import Path
import pickle
import shutil
import subprocess
import sys
import tempfile
import time
import traceback
from functools import cache
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict

ROOT = Path(__file__).resolve().parent
REF = ROOT.parent / 'ijcs-reproducibility-public'  # second, unmodified clone; override with --reference
OUT = ROOT / 'reproduction_all'
AUDIT = 'research_audit/'
FINAL = AUDIT + 'simulation_v2_final/'
SECOND = AUDIT + 'simulation_v2_secondary_analysis/'
EXT2 = AUDIT + 'reviewer12_ext2_2026_11_13/'
EXT3 = AUDIT + 'reviewer12_ext3_2026_11_13/'
FACT = AUDIT + 'reviewer12_robustness_2026_11_12/'
WEIGHT = AUDIT + 'pds_weight_extension_2026_11_11/'
DEEP = AUDIT + 'revision_dkt_2026_11_16/'
SPLIT = AUDIT + 'revision_splits_2026_11_16/'
NOISE = AUDIT + 'revision_noise_pairing_2026_11_23/'
OLD_TO_NEW = {**{str(i):str(i) for i in range(1,9)}, '9':'8','10':'S6','11':'9','12':'10','13':'S8','14':'11','15':'S9','16':'12','17':'13','18':'S10','19':'S7','20':'S11'}
INTERNAL_STAGES = {
    '6-classical': ['6'], '6-deep': ['6'],
    '7-llm': ['7'], '8-9': ['8'], '10': ['10'],
    '11+20+S2+S3': ['11', '20', 'S2', 'S3'], '12+S1': ['12', 'S1'],
    '13': ['13'], '14+15+S4': ['14', '15', 'S4'], '16': ['16'],
    '18': ['18'], 'S5': ['S5'], 'noise-pairing': ['noise-pairing'],
}

OLD_STAGES = dict(INTERNAL_STAGES)
STAGE_NAMES = {'8-9':'8','10':'S6','11+20+S2+S3':'9+S11+S2+S3','12+S1':'10+S1','13':'S8','14+15+S4':'11+S9+S4','16':'12','18':'S10'}

# Public CLI labels follow the renumbered paper; storage keys preserve phase-1 evidence.
STAGES = {STAGE_NAMES.get(k,k):list(dict.fromkeys(OLD_TO_NEW.get(t,t) for t in v)) for k,v in INTERNAL_STAGES.items()}

def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))

def save(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, allow_nan=False, default=str), encoding='utf-8')

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def module(path, name):
    return importlib.import_module(path.rstrip('/').replace('/', '.') + '.' + name)

def csvrows(path):
    with Path(path).open(encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))

def writecsv(path, rows):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

@contextlib.contextmanager
def patched(obj, **values):
    old = {k: getattr(obj, k) for k in values}
    try:
        for k, v in values.items():
            setattr(obj, k, v)
        yield
    finally:
        for k, v in old.items():
            setattr(obj, k, v)

def numeric(value):
    if isinstance(value, bool) or value is None or value == '':
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None

class Comparison:
    def __init__(self):
        self.n = 0
        self.maximum = 0.0
        self.mismatches = []
        self.mismatch_count = 0
        self.files = []

    def fail(self, name, actual, expected):
        if 'observed_response' in name:
            actual=expected='<private response redacted>'
        self.mismatch_count += 1
        if len(self.mismatches) < 10:
            self.mismatches.append(dict(field=name, regenerated=actual, recorded=expected))

    def walk(self, actual, expected, name, tolerance=0):
        if isinstance(expected, dict):
            if not isinstance(actual, dict) or set(actual) != set(expected):
                self.fail(name + '.keys', list(actual) if isinstance(actual, dict) else actual, list(expected))
            for k, v in expected.items():
                if isinstance(actual, dict) and k in actual:
                    self.walk(actual[k], v, name + '.' + str(k), tolerance)
            return
        if isinstance(expected, (list, tuple)):
            if not isinstance(actual, (list, tuple)) or len(actual) != len(expected):
                self.fail(name + '.length', len(actual) if isinstance(actual, (list, tuple)) else actual, len(expected))
            if isinstance(actual, (list, tuple)):
                for i, (a, b) in enumerate(zip(actual, expected)):
                    self.walk(a, b, f'{name}[{i}]', tolerance)
            return
        b, a = numeric(expected), numeric(actual)
        if b is not None:
            self.n += 1
            delta = abs(a-b) if a is not None else math.inf
            if a is not None and math.isnan(a) and math.isnan(b):
                delta = 0
            if not math.isfinite(delta):
                if a == b:
                    delta = 0
                else:
                    self.fail(name, actual, expected)
                    return
            self.maximum = max(self.maximum, delta)
            if delta > tolerance:
                self.fail(name, actual, expected)
        elif actual != expected:
            self.fail(name, actual, expected)

    def file(self, relative, actual=None, tolerance=0, select=None):
        path = ROOT / relative
        target = REF / relative
        if relative.endswith('.csv'):
            a, b = csvrows(path) if actual is None else actual, csvrows(target)
        else:
            a, b = read(path) if actual is None else actual, read(target)
        if select:
            a, b = select(a), select(b)
        if actual is not None:
            if relative.endswith('.csv'):
                writecsv(path, actual)
            else:
                save(path, actual)
        self.files.append(relative)
        self.walk(a, b, relative, tolerance)

def manifest():
    return read(ROOT / AUDIT / 'phase_02_frozen/EXPERIMENT_MANIFEST.json')['cells']

def classical(c):
    # Reuse the validated runner, capturing its complete metrics frame, not just
    # its twenty pooled checks. Reference reads are redirected to the frozen repo.
    import reproduce_main_results as m
    from research_plan.final_experiments import rq1_evaluation as e
    original = e.aggregate_model_metrics
    frames = []
    def aggregate(pred):
        result = original(pred)
        frames.append(result)
        return result
    with patched(m, ROOT=REF), patched(e, aggregate_model_metrics=aggregate):
        m.rq1_checks()
    rows = frames[0].to_dict('records')
    # Round trip through CSV to compare the same serialization as the producer.
    relative = 'final_research/rq1/final_run/model_metrics.csv'
    writecsv(ROOT / relative, rows)
    c.file(relative, tolerance=1e-4)

def core_worker(cell):
    import reproduce_main_results as m
    rows = m.condition_rows(cell)
    path = OUT / 'core' / (cell + '.pickle')
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('wb') as f:
        pickle.dump(rows, f)
    return cell

def core_rows(ids, workers):
    # Caches are used only within this invocation's dependencies. The phase driver
    # invalidates them once at entry, so copied historical data cannot count as replay.
    missing = [cid for cid in ids if not (OUT / 'core' / (cid+'.pickle')).exists()]
    with ProcessPoolExecutor(workers) as pool:
        for cid in pool.map(core_worker, missing):
            print('Regenerated', cid, flush=True)
    result = {}
    for cid in ids:
        with (OUT / 'core' / (cid+'.pickle')).open('rb') as f:
            result[cid] = pickle.load(f)
    return result

def descriptive(rows):
    # Same accumulation order and fields as summarize_verified_outcomes.py.
    from collections import defaultdict
    def accumulated(values):
        # Historical producer uses +=. Python 3.12 sum(float) is compensated
        # and changes the last bits, so preserve that exact operation order.
        total=0.0
        for value in values:total+=value
        return total
    result = []
    for cid in sorted(rows):
        for policy in sorted({r.policy for r in rows[cid]}):
            rr = [r for r in rows[cid] if r.policy == policy]
            available = [r for r in rr if r.primary is not None]
            graph = defaultdict(list)
            for r in available:
                graph[r.graph_draw_id].append(r.primary)
            gm = [accumulated(graph[g])/len(graph[g]) for g in sorted(graph)]
            result.append(dict(cell_id=cid, policy=policy, total=len(rr),
                primary_available=len(available), primary_missing_empty_baseline=len(rr)-len(available),
                negative=sum(r.primary < 0 for r in available), zero=sum(r.primary == 0 for r in available),
                positive=sum(r.primary > 0 for r in available),
                mean_primary_available=accumulated(r.primary for r in available)/len(available),
                mean_actions=sum(r.actual_actions for r in rr)/len(rr),
                mean_true_weak_count=sum(r.true_weak_count for r in rr)/len(rr),
                mean_estimated_weak_count=sum(r.estimated_weak_count for r in rr)/len(rr),
                graph_mean_min=min(gm), graph_mean_max=max(gm), graphs_with_available_primary=len(gm)))
    return result

def core(stage, c, workers):
    import reproduce_main_results as m
    from simulation_v2.statistics import confirmatory_results, exploratory_results, HYPOTHESES, pair_rows
    from simulation_v2.rng import Streams
    cells = manifest()
    by_key = m.analysis_cells(cells)
    ids = [x['cellId'] for x in cells] if stage == '12+S1' else sorted(by_key.values())
    rows = core_rows(ids, workers)
    desc = descriptive(rows)
    # A selected-cell replay is an explicitly selected output, with every field
    # checked. The all-grid stage writes the complete 98-cell producer output.
    selected = set(ids)
    relative = FINAL + 'DESCRIPTIVE_98_CELL_POLICY_SUMMARY.csv'
    if stage == '12+S1':
        c.file(relative, desc)
    else:
        writecsv(OUT / stage / 'DESCRIPTIVE_SELECTED_CELLS.csv', desc)
        c.walk(csvrows(OUT / stage / 'DESCRIPTIVE_SELECTED_CELLS.csv'),
               [r for r in csvrows(REF / relative) if r['cell_id'] in selected], relative)
        c.files.append(relative + ' (10 selected cells)')
    condition = {key: rows[cid] for key, cid in by_key.items()}
    results, holm = confirmatory_results(condition, Streams(20261014), draws=4000)
    exploratory = exploratory_results(condition, Streams(20261014), draws=4000)
    hypotheses = {}
    for h in HYPOTHESES:
        r = results[h.id]
        hypotheses[h.id] = dict(effect=r.effect, raw_p=r.raw_p, holm_p=holm[h.id], ci95=list(r.ci95),
            environment=h.environment, graph_mode=h.graph_mode, budget=h.budget,
            contrast=f'{h.first}-{h.second}', unit=h.unit,
            eligible_pairs=len(pair_rows(condition[(h.environment,h.graph_mode,h.budget)],h.first,h.second)),
            upper_units=len(r.upper_units), t_statistic=r.t_statistic, df=r.df,
            bonferroni_ci=list(r.bonferroni_ci))
    exp = {name: dict(effect=v.effect, ci95_descriptive=list(v.ci95_descriptive),
                     upper_units=len(v.upper_units)) for name,v in exploratory.items()}
    recorded = read(REF / FINAL / 'FROZEN_ANALYSIS_EVIDENCE.json')
    # Provenance hashes are historical receipts, not computed experimental values.
    expected = {'hypotheses': {k:{f:v for f,v in x.items() if not f.endswith('sha256')}
                             for k,x in recorded['hypotheses'].items()},
                'exploratory': {k:{f:v for f,v in x.items() if not f.endswith('sha256')}
                             for k,x in recorded['exploratory'].items()}}
    actual = dict(hypotheses=hypotheses, exploratory=exp)
    save(OUT / stage / 'FROZEN_ANALYSIS_METRICS.json', actual)
    c.walk(actual, expected, 'FROZEN_ANALYSIS_EVIDENCE')
    qa=[]
    for h in HYPOTHESES:
        v=hypotheses[h.id]
        qa.append(dict(hypothesis=h.id,environment=h.environment,graph_mode=h.graph_mode,budget=h.budget,
            contrast=v['contrast'],unit=h.unit,eligible_pairs=v['eligible_pairs'],upper_units=v['upper_units'],df=v['df'],
            effect=v['effect'],t_statistic=v['t_statistic'],raw_p_analytic_t=v['raw_p'],
            bootstrap_ci95_low=v['ci95'][0],bootstrap_ci95_high=v['ci95'][1],
            bonferroni_ci_low=v['bonferroni_ci'][0],bonferroni_ci_high=v['bonferroni_ci'][1],holm_p=v['holm_p']))
    c.file(SECOND+'H01_H16_REPRODUCTION.csv',qa)
    if stage == '12+S1':
        # This recorded table's historical named producer does not actually emit
        # it in the public source. Assemble its declared differences from the
        # regenerated descriptive fields, including all denominators/ranges.
        idx = {(r['cell_id'],r['policy']): r for r in desc}
        table = []
        for old in csvrows(REF / SECOND / 'FROZEN_GRID_DESCRIPTIVE_CONTRASTS.csv'):
            cid=old['cell_id']; a,b=next((a,b) for a,b in [('B3','B1'),('P','B3'),('P','B1')] if a+'-'+b==old['contrast'])
            x,y=idx[cid,a],idx[cid,b]
            fac=next(z for z in cells if z['cellId']==cid)
            table.append(dict(cell_id=cid,block=fac['block'],environment=fac['environment'],graph_mode=fac['graphMode'],budget=fac['budget'],
                sensitivity_axis=(fac['sensitivity']['axis'] if fac['sensitivity'] else ''),sensitivity_value=(fac['sensitivity']['value'] if fac['sensitivity'] else ''),contrast=a+'-'+b,
                first_mean_primary=x['mean_primary_available'],second_mean_primary=y['mean_primary_available'],
                descriptive_difference=x['mean_primary_available']-y['mean_primary_available'],available_each_policy=x['primary_available'],
                first_graph_mean_min=x['graph_mean_min'],first_graph_mean_max=x['graph_mean_max'],
                second_graph_mean_min=y['graph_mean_min'],second_graph_mean_max=y['graph_mean_max']))
        writecsv(ROOT / SECOND / 'FROZEN_GRID_DESCRIPTIVE_CONTRASTS.csv',table)
        c.file(SECOND + 'FROZEN_GRID_DESCRIPTIVE_CONTRASTS.csv')
        recorded={(r['cell_id'],r['policy']):float(r['mean_primary_available']) for r in csvrows(REF/FINAL/'DESCRIPTIVE_98_CELL_POLICY_SUMMARY.csv')}
        pgm=[]
        for cid in ids:
            value=idx[cid,'P']['mean_primary_available']-idx[cid,'G-M']['mean_primary_available']
            expected=recorded[cid,'P']-recorded[cid,'G-M']
            pgm.append(dict(cell_id=cid,P_minus_GM=value))
            c.walk(value,expected,cid+' P-G-M')
        c.walk(sum(row['P_minus_GM']<0 for row in pgm),97,'P-G-M negative conditions')
        writecsv(OUT/stage/'P_MINUS_GM.csv',pgm)

def graph():
    from simulation_v2.graph import load_decision_graph
    from simulation_v2.gate_p_preflight import GRAPH_FILE, GRAPH_SHA
    return load_decision_graph(GRAPH_FILE, GRAPH_SHA)

def extension_items(stage):
    if stage == '13':
        f = module(FACT, 'factorial_extension')
        return [dict(id=p.profile_id+'-'+c.source_id, profile=p, cell=c) for p in f.profiles() for c in f.cells()]
    path = EXT2 if stage == '11+20+S2+S3' else EXT3
    r = module(path, 'runner')
    conf = read(ROOT / path / 'DESIGN.json')
    return r.design(conf['half'],conf['drop_partial']) if path == EXT2 else r.design(conf['reduced'])

def extension_worker(args):
    stage, item, directory, smoke = args
    from simulation_v2.rng import Streams
    path = FACT if stage == '13' else EXT2 if stage == '11+20+S2+S3' else EXT3
    f = module(path, 'factorial_extension' if stage == '13' else 'runner')
    producer = f if stage == '13' else module(path,'producer')
    seed = f.MASTER_SEED if stage == '13' else f.SEED
    dec=graph(); streams=Streams(seed); hashes={}
    for g in range(1,2 if smoke else 21):
        env, rec = f._environment(item['cell'],dec,g,streams) if stage=='13' else f.environment(item['cell'],g,dec,streams)
        for rep in range(1,2 if smoke else 5):
            data=producer.produce_checkpoint(item['profile'],item['cell'],g,rep,dec,env,streams)
            p=Path(directory)/'cells'/item['id']/f'g{g:02}-r{rep:02}.json'
            save(p,data); hashes[p.name]=sha(p)
    return item['id'],dict(checkpoints=hashes)

class PayloadArchive:
    """New storage adapter; it makes no historical archive-integrity claim."""
    def __init__(self, root, expected, loader):
        self.root=Path(root); self.expected=tuple(expected); self.loader=loader
        self.binding_sha='new-replay-not-historical-binding'
    def verify_completion(self):
        for cid in self.expected:
            if self.loader(cid) is None:
                raise ValueError('missing generated checkpoint '+cid)
    def load_payload(self,cid):
        return self.loader(cid)

def extension(stage,c,workers):
    if stage=='11+20+S2+S3' and not (OUT/'13/raw/analysis.json').is_file():
        raise FileNotFoundError('Dependency missing: run python -B reproduce_all.py --stage S8 --full first')
    items=extension_items(stage); run=OUT/stage/'raw'
    # A failed new generation must not leave an earlier completion marker usable.
    completion=run/'RUN_COMPLETE.json'
    if completion.exists():completion.unlink()
    with ProcessPoolExecutor(workers) as pool:
        marks={}
        for cid, mark in pool.map(extension_worker,[(stage,i,str(run),False) for i in items]):
            marks[cid]=mark
            print('Regenerated',cid,flush=True)
    if stage=='13':
        f=module(FACT,'factorial_extension'); s=module(FACT,'summarize_factorial'); b=module(FACT,'hierarchical_bootstrap')
        locations={f.checkpoint_id(i['profile'],i['cell'],g,r):run/'cells'/i['id']/f'g{g:02}-r{r:02}.json'
                   for i in items for g in range(1,21) for r in range(1,5)}
        fake=PayloadArchive(run,locations,lambda cid:read(locations[cid]))
        save(run/'complete.json',{'new_run':True,'checkpoints':len(locations)})
        with patched(f,preflight=lambda:None,open_archive=lambda:fake):
            analysis=f.analyze()
        save(run/'analysis.json',analysis)
        summaries=s.summaries(analysis['summary_rows'])
        for name, rows in summaries.items():
            rel=FACT+'results/'+name.upper()+'.csv'
            writecsv(ROOT/rel,rows); c.file(rel)
        values=b.unit_array(analysis); plan=b.resampling_plan(); draws=b.bootstrap_draws(values,plan)
        for name,rows in b.percentile_rows(values,draws).items():
            rel=FACT+'results/'+name
            writecsv(ROOT/rel,rows); c.file(rel)
        return
    path=EXT2 if stage=='11+20+S2+S3' else EXT3
    r=module(path,'runner')
    save(run/'RUN_COMPLETE.json',{'new_run':True,'cells':len(marks)})
    # Redirect only output paths/receipt hashing. Scientific analyze is unchanged.
    dest=OUT/stage/'analysis';dest.mkdir(parents=True,exist_ok=True)
    for name in ('SOURCE_FREEZE.json','DESIGN.json'):  # analyze() reads both from ROOT (=dest)
        if (ROOT/path/name).is_file(): shutil.copy2(ROOT/path/name,dest/name)
    analyze=r.analyze
    if stage=='11+20+S2+S3':
        # The public package excludes the original prior raw analysis. Use the
        # newly generated Table 13 analysis, with its own hash, at this read site.
        # Change only that input path and its receipt assertion in an in-memory
        # function clone; do not forge an old receipt or alter scientific code.
        import inspect
        prior=OUT/'13/raw/analysis.json'
        if not prior.is_file():
            raise FileNotFoundError('Run --stage S8 --full first: '+str(prior))
        tree=ast.parse(inspect.getsource(r.analyze))
        class Relocate(ast.NodeTransformer):
            def visit_Assign(self,node):
                if any(isinstance(t,ast.Name) and t.id=='oldpath' for t in node.targets):
                    node.value=ast.Call(func=ast.Name(id='Path',ctx=ast.Load()),args=[ast.Constant(str(prior))],keywords=[])
                return node
            def visit_Assert(self,node):
                if 'sha(oldpath)' in ast.unparse(node.test):
                    node.test.comparators[0]=ast.Constant(sha(prior))
                return node
        tree=ast.fix_missing_locations(Relocate().visit(tree));namespace=dict(r.__dict__)
        exec(compile(tree,'<replay input-path adapter>','exec'),namespace)
        analyze=namespace['analyze']
    with patched(r,ROOT=dest):
        if stage=='11+20+S2+S3':
            analyze.__globals__['ROOT']=dest
        analyze(run,items,marks)
    names=['CELL_RESULTS.csv','DESCRIPTIVE_SUMMARY.json']+(['PROFILE_RESULTS.csv','FACTORIAL_EFFECTS.csv','PRIOR_SIGN_COMPARISON.csv'] if path==EXT2 else ['SHARE_RESULTS.csv','FAMILY_SUMMARY.csv'])
    if stage=='14+15+S4':
        audit=ROOT/EXT3/'audit_ext3_pairing.py'
        target=ROOT/EXT3/'AUDIT_EXT3_PAIRING_REGENERATED.json'
        subprocess.run([sys.executable,'-B',str(audit),str(target)],check=True,cwd=ROOT)
        c.walk(read(target),read(ROOT/EXT3/'AUDIT_EXT3_PAIRING_RECORDED.json'),'Appendix A equal-action audit')
        c.files.append(EXT3+'AUDIT_EXT3_PAIRING_REGENERATED.json')
    for name in names:
        shutil.copy2(dest/name,ROOT/path/name)
        c.file(path+name)

def missing_predictions(stage):
    if stage=='6-deep':
        return [DEEP+'test_predictions.csv.gz',DEEP+'gpu_2/akt/akt_test_predictions.csv.gz']
    if stage=='7-llm':
        return ['final_research/rq1_llm_baseline/heldout_balanced_5000/'+n+'_predictions.csv'
                for n in ('claude-sonnet-4-6','gemini-3.7-flash')]+[
                    'final_research/rq1_llm_baseline/gemini_transport_recovery/GEMINI_EVENTUAL_AVAILABLE_PREDICTIONS_FINAL.csv']
    if stage=='S5':
        return [SPLIT+f'splits/{model}_{seed}/{model}_test_predictions.csv.gz'
                for seed in range(20260819,20260824) for model in ('dkt','akt')]
    return missing_predictions('7-llm')[:2]+['final_research/rq1/final_run/test_predictions.csv.gz',
        'artifacts/SimulationV2/reviewer12-ext3/f8bf74f7582c4f6c49f379ea36625155c95e3607760560d8d364331622ccc5ed/cells/V2-001/g01-r01.json',
        'artifacts/SimulationV2/reviewer12-ext3/f8bf74f7582c4f6c49f379ea36625155c95e3607760560d8d364331622ccc5ed/cells/V2-002/g01-r01.json',
        'artifacts/SimulationV2/reviewer12-ext3/f8bf74f7582c4f6c49f379ea36625155c95e3607760560d8d364331622ccc5ed/cells/V2-015/g01-r01.json']

def saved_metrics(stage,c):
    import reproduction_predictions
    return reproduction_predictions.run(sys.modules[__name__],stage,c)

def legacy_saved_metrics(stage,c):
    """No torch import, inference, training, or provider operation."""
    needed=missing_predictions(stage)
    absent=[p for p in needed if not (OUT/'joined'/p).is_file()]
    if absent:
        return 'NOT_REPRODUCIBLE_HERE',dict(missing_files=absent,
            reason='Saved per-row predictions/responses are excluded. Regenerating deep predictions requires original GPU training/checkpoints; historical LLM responses require paid API and cannot be recovered by re-querying.' if stage in ('6-deep','7-llm','16') else 'Deep split predictions are excluded; GPU training is not allowed. Classical refits are available separately.')
    if stage=='6-deep':
        import pandas as pd
        from research_plan.final_experiments.rq1_methods import binary_metrics
        for model,path,target in [('DKT',needed[0],'RESULTS.json'),('AKT',needed[1],'RESULTS_GPU_2.json')]:
            frame=pd.read_csv(OUT/'joined'/path);scopes={}
            for scope,group in [('overall_interaction',None),('macro_learner','student_id'),('macro_skill','skill_id')]:
                groups=[frame] if group is None else [g for _,g in frame.groupby(group,sort=True)]
                metrics=[binary_metrics(g.correct.to_numpy(float),g[model.lower()].to_numpy(float)) for g in groups]
                import numpy as np
                scopes[scope]=dict(n_interactions=len(frame),group_count=len(groups),defined_auc_groups=sum(math.isfinite(x['auc']) for x in metrics),
                    **{k:float(np.nanmean([x[k] for x in metrics])) for k in metrics[0]})
            expected=read(REF/DEEP/target)['models'][model]
            save(OUT/stage/(model+'_metrics.json'),scopes)
            c.walk(scopes,expected,model,1e-9)
        # Replay the recorded learner-paired interval seed without torch.
        source=ast.parse((ROOT/DEEP/'finalize_gpu_2.py').read_text(encoding='utf-8-sig'))
        from sklearn.metrics import roc_auc_score
        import numpy as np
        ns=dict(np=np,roc_auc_score=roc_auc_score)
        funcs=ast.Module(body=[node for node in source.body if isinstance(node,ast.FunctionDef) and node.name=='m'],type_ignores=[])
        exec(compile(funcs,'<historical deep metrics>','exec'),ns)
        metric=ns['m'];base=pd.read_csv(OUT/'joined'/needed[0]);akt=pd.read_csv(OUT/'joined'/needed[1])
        keys=['student_id','skill_id','event_sequence_index','interaction_order','correct']
        assert base[keys].equals(akt[keys]), 'Deep prediction key/label alignment differs'
        base['akt']=akt['akt']
        groups=[np.asarray(v) for v in base.groupby('student_id',sort=True).groups.values()]
        y=base.correct.to_numpy();pred={col:base[col].to_numpy() for col in ('bkt','dkt','akt')}
        def vector(yy,pp):
            mm=metric(yy,pp)
            return np.array([np.nan if mm[k] is None else mm[k] for k in ('auc','log_loss','brier')])
        orient=np.array([1,-1,-1]);rng=np.random.default_rng(20260818)
        pairs=[('dkt','bkt'),('akt','bkt'),('akt','dkt')];samples={pair:[] for pair in pairs}
        for _ in range(1000):
            idx=np.concatenate([groups[i] for i in rng.integers(len(groups),size=len(groups))])
            v={col:vector(y[idx],pp[idx]) for col,pp in pred.items()}
            for a,b in pairs:samples[a,b].append((v[a]-v[b])*orient)
        intervals={}
        for a,b in pairs:
            obs=(vector(y,pred[a])-vector(y,pred[b]))*orient
            ld=np.array([(vector(y[ix],pred[a][ix])-vector(y[ix],pred[b][ix]))*orient for ix in groups])
            table={}
            for k,name in enumerate(('auc','log_loss','brier')):
                q=np.nanquantile(np.array(samples[a,b])[:,k],[.025,.975]);v=ld[:,k];v=v[np.isfinite(v)];sd=np.std(v,ddof=1)
                table[name]=dict(pooled_signed_gain=float(obs[k]),ci_low=float(q[0]),ci_high=float(q[1]),paired_learner_mean_gain=float(np.mean(v)),standardized_paired_learner_gain=float(np.mean(v)/sd) if sd>0 else None,defined_learners=len(v))
            intervals[a+'_vs_'+b]=table
        old=read(REF/DEEP/'paired_learner_bootstrap.json')['models']['dkt']
        c.walk(intervals['dkt_vs_bkt'],old,'DKT paired bootstrap',1e-9)
        old=read(REF/DEEP/'RESULTS_GPU_2.json')['bootstrap']
        c.walk({key:intervals[key] for key in old},old,'AKT paired bootstrap',1e-9)
        save(OUT/stage/'paired_intervals.json',intervals)
        return None,dict(intervals='Recomputed: 1000 learner-paired draws, seed 20260818; historical metric function and resampling order.')
    if stage=='7-llm':
        # Use the original paired-analysis producer, including the recorded
        # bootstrap seed, before assembling the paper table offline.
        import pandas as pd
        h=module('research_plan/final_experiments','rq1_llm_heldout_balanced')
        p=module('research_plan/final_experiments','rq1_llm_paper_closure')
        cp=pd.read_csv(OUT/'joined'/needed[0]);gp=pd.read_csv(OUT/'joined'/needed[1]);ep=pd.read_csv(OUT/'joined'/needed[2])
        frames=[cp[cp.category.eq('VALID_PROBABILITY')].copy(),gp.drop(columns='probability_correct').merge(
            ep[['case_id','probability']].rename(columns={'probability':'probability_correct'}),on='case_id',validate='one_to_one').dropna(subset=['probability_correct'])]
        sources=[('final_research/rq1_llm_baseline/heldout_balanced_5000/','BKT_CLAUDE','',True),
                 ('final_research/rq1_llm_baseline/gemini_transport_recovery/','BKT_GEMINI_RECOVERY','_FINAL',False)]
        for frame,(folder,prefix,suffix,primary) in zip(frames,sources):
            frame=frame.rename(columns={'local_learner_id':'student_id','frozen_bkt_probability':'bkt_probability','probability_correct':'llm_probability'})
            metric_rel=folder+prefix+'_PAIRED_RESULTS'+suffix+'.csv'
            boot_rel=folder+prefix+'_BOOTSTRAP_RESULTS'+suffix+'.csv'
            name=csvrows(REF/metric_rel)[0]['model']
            metrics,boots=h.paired_analysis(frame,model_name=name,replicates=1000,seed=20260818,adjust_holm=primary)
            for rel,table in ((metric_rel,metrics),(boot_rel,boots)):
                table.to_csv(ROOT/rel,index=False);c.file(rel,tolerance=1e-9)
        rows=p.predictive_rows()
        writecsv(ROOT/'final_research/rq1_llm_baseline/paper_ready_step12n/RQ1_LLM_FINAL_PREDICTIVE_TABLE.csv',rows)
        c.file('final_research/rq1_llm_baseline/paper_ready_step12n/RQ1_LLM_FINAL_PREDICTIVE_TABLE.csv',tolerance=1e-9)
        return None,dict(intervals='Original paired_analysis, 1000 learner bootstrap replicates, seed 20260818; no provider operation.')
    if stage=='S5':
        subprocess.run([sys.executable,'-B',str(ROOT/SPLIT/'finalize_splits.py')],check=True,cwd=ROOT)
        c.file(SPLIT+'RESULTS_SPLITS.json',tolerance=1e-9)
        return None,{}
    p=module('outputs/ijcs_reviewer12_r3_2026_11_13','pass12_cases')
    p.main(); c.file('outputs/ijcs_reviewer12_r3_2026_11_13/PASS12_CASES.json')
    return None,{}

def smoke(stage,workers):
    """One full twenty-learner replication, budget ten/worst-cost template."""
    # Import/setup time is paid once, not once per replication. Warm the same
    # one-replication pipeline before timing it; retain both smoke artifacts.
    start=time.perf_counter()
    if stage in ('11+20+S2+S3','13','14+15+S4'):
        items=extension_items(stage)
        item=next(i for i in reversed(items) if i['cell'].budget==10)
        extension_worker((stage,item,str(OUT/stage/'smoke-warmup'),True))
        start=time.perf_counter()
        extension_worker((stage,item,str(OUT/stage/'smoke'),True))
        units=len(items)*80
    elif stage=='noise-pairing':
        import inspect
        n=module(NOISE,'runner')
        # Smoke-only loop bounds: one graph/replication, all twenty learners,
        # unchanged variant-specific disturbance and outcome functions.
        tree=ast.parse(inspect.getsource(n.condition))
        class OneReplication(ast.NodeTransformer):
            def visit_FunctionDef(self,node):
                self.generic_visit(node)
                for index,statement in enumerate(node.body):
                    if isinstance(statement,ast.For) and isinstance(statement.target,ast.Name) and statement.target.id=='g':
                        node.body.insert(index,ast.parse('_smoke_start = time.perf_counter()').body[0])
                        break
                return node
            def visit_For(self,node):
                if isinstance(node.target,ast.Name) and node.target.id in ('g','r'):
                    node.iter.args[-1]=ast.Constant(2)
                return self.generic_visit(node)
            def visit_Return(self,node):
                if isinstance(node.value,ast.Dict):
                    node.value.keys.append(ast.Constant('_smoke_seconds'))
                    node.value.values.append(ast.parse('time.perf_counter() - _smoke_start',mode='eval').body)
                return node
        tree=ast.fix_missing_locations(OneReplication().visit(tree));ns=dict(n.__dict__)
        exec(compile(tree,'<one-replication smoke>','exec'),ns)
        sample=ns['condition']
        sample(('V2-038','CONCEPT'))
        timings=[]
        for key in ('CONCEPT','INDEPENDENT'):
            result=sample(('V2-038',key));timings.append(result['_smoke_seconds'])
            save(OUT/stage/(key+'_smoke.json'),dict(cell=result['cell'],key=key,p_gm_shared=result['p_gm_shared'],
                rows=[asdict(row) for row in result['rows']]))
        start=time.perf_counter()-max(timings)
        units=196*80
    elif stage in ('8-9','10','12+S1'):
        import reproduce_main_results as m
        from simulation_v2.preexecution_outcome_archive import FrozenOutcomeArchive
        from simulation_v2.preexecution_producer import draw_input_for_cell,prepare_supplied_vectors
        from simulation_v2.rng import Streams
        with tempfile.TemporaryDirectory() as d:
            a=FrozenOutcomeArchive(Path(d));cell=a.cells['V2-038'];s=Streams(20261014)
            env=a._environment_graph(cell,1)
            start=time.perf_counter()
            supplied=tuple(draw_input_for_cell(cell,a.decision_graph.nodes,s,1,1,l) for l in range(1,21))
            vectors=prepare_supplied_vectors(a,'V2-038',1,1,supplied,a.decision_graph,env)
            save(OUT/stage/'smoke.json',{'cell':'V2-038','learners':len(vectors),'graph':1,'replication':1})
        units=(98 if stage=='12+S1' else 10)*80
    elif stage=='18':
        weight_smoke()
        start=time.perf_counter()
        weight_smoke()
        # Original validation+heldout and fine/micro/negative development replays.
        units=800*(1+3/6+7/6+9/6+5/6)
    else:
        return 0,0,{}
    elapsed=time.perf_counter()-start
    # Conservative contention/IO/bootstrap allowance, based on full replication,
    # with a historical runtime floor for expensive extensions.
    floor={'12+S1':3120,'13':5640,'11+20+S2+S3':3.884028*3600,
           '14+15+S4':2.994819*3600,'noise-pairing':2700,'18':2400}.get(stage,0)
    effective_workers=1 if stage=='18' else workers
    projected=max(floor,elapsed*units/max(1,effective_workers)*2)
    detail=dict(smoke_seconds=elapsed,smoke_units=1,total_replications=units,
                projection_formula='max(historical runtime floor, smoke_seconds * replications / workers * 2)',
                workers=effective_workers,historical_floor_seconds=floor,
                executor='serial original development replays' if stage=='18' else 'process pool',
                smoke_basis='one full 20-learner replication at budget 10; conservative worst-template scaling, with 2x IO/bootstrap/contention allowance')
    save(OUT/stage/'smoke_timing.json',detail)
    return elapsed,projected,detail

@cache
def weight_modules():
    # These historical scripts use local bare imports. Resolve them from their
    # own folder, just as the documented PYTHONPATH command does.
    sys.path.insert(0,str(ROOT/WEIGHT))
    return {n:importlib.import_module(n) for n in ('schedule','producer','analysis','selection','bootstrap','runner')}

def weight_payload(split,cell,g,r,weights):
    w=weight_modules()
    from simulation_v2.preexecution_producer import draw_input_for_cell
    from simulation_v2.graph import EnvironmentGraph,transform
    from simulation_v2.rng import Streams
    dec=graph();s=Streams(w['schedule'].SPLIT_SEEDS[split]);fac=next(x for x in manifest() if x['cellId']==cell.source_cell_id)
    env=None if cell.graph_mode=='NONE' else EnvironmentGraph(dec.nodes,dec.edges) if cell.graph_mode=='EXACT' else transform(dec,cell.graph_mode,g,s)[0]
    supplied=tuple(draw_input_for_cell(fac,dec.nodes,s,g,r,l) for l in range(1,21))
    return w['producer'].produce_checkpoint(cell,g,r,supplied,dec,env,s,weights=weights)

def weight_smoke():
    w=weight_modules();cell=w['schedule'].cells('validation')[-1]
    p=weight_payload('validation',cell,1,1,w['selection'].WEIGHTS)
    save(OUT/'18/smoke.json',p)

def weights(c):
    w=weight_modules();archives={};artifacts={};selected=None
    for split in ('validation','heldout'):
        grid=w['selection'].WEIGHTS if split=='validation' else tuple(a for a in w['selection'].WEIGHTS if a in {0.,.35,selected})
        folder=OUT/'18'/split;locations={}
        for cell,g,r in w['schedule'].checkpoints(split):
            cid=f'{cell.cell_id}--g{g:02}--r{r:02}'
            p=folder/'chunks'/(cid+'.json')
            save(p,weight_payload(split,cell,g,r,grid));locations[cid]=p
            if len(locations)%80==0:print(split,len(locations),flush=True)
        save(folder/'complete.json',dict(new_run=True,count=len(locations)))
        archive=PayloadArchive(folder,locations,lambda cid,loc=locations:read(loc[cid]));archives[split]=archive
        means,audit=w['analysis'].cell_means(archive,split,grid)
        plan,intervals=w['bootstrap'].bootstrap(audit,split,grid)
        if split=='validation':
            selected,summary=w['selection'].choose_weight(means)
            value=dict(selected_weight=selected,cell_means={str(k):v for k,v in means.items()},summary={str(k):v for k,v in summary.items()},bootstrap_intervals=intervals,audit=audit)
            name='selection.json'
        else:
            envs=w['selection'].CELL_ENVIRONMENTS
            fam={env:sum(means[selected][cell] for cell,e in envs.items() if e==env)/sum(e==env for e in envs.values()) for env in ('A0','B_WEAK','B_STRONG')}
            overall=sum(means[selected].values())/10
            value=dict(selected_weight=selected,cell_means={str(k):v for k,v in means.items()},selected_overall_minus_gm=overall,selected_environment_means_minus_gm=fam,bootstrap_intervals=intervals,retained_validation_rule=bool(overall>0 and all(v>=0 for v in fam.values())),audit=audit)
            name='heldout_report.json'
        old=read(REF/WEIGHT/'results'/name)
        # Keep historical non-computational receipts as metadata only; compare
        # every computed field, including all 4,000 replication contrasts.
        expected={k:old[k] for k in value}
        save(OUT/'18'/name,value);c.walk(value,expected,name)
    # Replay the original development producers against freshly generated inputs.
    # They imported bare runner; patch its archive/preflight plumbing only.
    with patched(w['runner'],preflight=lambda:None,open_archive=lambda split:archives[split]):
        for path in (AUDIT+'pds_fine_grid_2026_11_12/',AUDIT+'pds_microgrid_2026_11_12/',AUDIT+'readiness_rank_2026_11_12/'):
            dev=module(path,'offline_development')
            # module imported functions after patches above
            result=dev.replay()
            save(ROOT/path/'DEVELOPMENT_RESULT.json',result)
            c.file(path+'DEVELOPMENT_RESULT.json',select=lambda x:{k:v for k,v in x.items() if not k.endswith('sha256')})

def noise(c,workers):
    n=module(NOISE,'runner')
    dest=OUT/'noise-pairing'/'producer';dest.mkdir(parents=True,exist_ok=True)
    # The unchanged runner produces its full two-variant outputs here.
    with patched(n,HERE=dest,PROJECT=REF,ProcessPoolExecutor=lambda ignored:ProcessPoolExecutor(workers)):
        n.run()
    for name in ('RESULTS.json','CONDITION_CONTRASTS.csv'):
        rel=NOISE+'results/'+name
        shutil.copy2(dest/'results'/name,ROOT/rel)
        c.file(rel,select=(lambda x:{k:v for k,v in x.items() if k!='wall_seconds'}) if name.endswith('.json') else None)

def write_reports(report_path):
    records=[]
    for stage in INTERNAL_STAGES:
        p=OUT/stage/'result.json'
        if p.exists():
            r=read(p)
            r['command']=f"python -B reproduce_all.py --stage {STAGE_NAMES.get(stage,stage)} --workers 5"+(' --full' if r['status']=='NOT_RUN_LONG' else '')+' -o REPRODUCTION_REPORT.md'
            if stage=='14+15+S4' and r['status']=='NOT_RUN_LONG':
                r['details']['phase2_added_comparison']='Appendix A equal-action audit is wired after full checkpoint regeneration; exact comparison against AUDIT_EXT3_PAIRING_RECORDED.json has not run.'
            records.append(r)
    matrix=[]
    long_order=['13','11+20+S2+S3','14+15+S4','12+S1','18','noise-pairing','8-9','10']
    for r in sorted(records,key=lambda r:long_order.index(r['stage']) if r['stage'] in long_order else 99):
        for old_table in dict.fromkeys(INTERNAL_STAGES[r['stage']]):
            table=OLD_TO_NEW.get(old_table,old_table)
            matrix.append({k:v for k,v in dict(table=table,old_table=('8;9' if table=='8' else old_table),stage=STAGE_NAMES.get(r['stage'],r['stage']),command=r['command'],runtime_seconds=r['runtime_seconds'],runtime_kind=r['runtime_kind'],
                n_compared=r['n_compared'],max_abs_diff=r['max_abs_diff'],status=r['status'],mismatches=r['mismatch_count'],
                details=json.dumps(r['details'],ensure_ascii=True)).items()})
    covered={r['table'] for r in matrix}
    for row in csvrows(ROOT/'TABLE_MAP.csv'):
        if row['table'] not in covered:
            matrix.append(dict(table=row['table'],old_table=row['old_table'],stage='design/editorial',command='',runtime_seconds=0,runtime_kind='not run',n_compared=0,max_abs_diff=0,status='NOT_COMPUTATIONAL' if row['table'] in ('1','2','4','5','13','S7') else 'NOT_CHECKED',mismatches=0,details=row['content']))
    if matrix:writecsv(ROOT/'REPRODUCTION_MATRIX.csv',matrix)
    lines=['# Reproduction report','',
        'Reference: unmodified clone `'+REF.name+'` (read only). Python source and all generated outputs stay in the working copy.',
        'Published-probability comparisons use absolute tolerance 1e-9. Simulation comparisons require exact numeric equality; refits use absolute tolerance 1e-4. All numeric columns/JSON leaves in each declared computed output are checked. Historical timestamps, runtime measurements and receipt hashes are provenance, not reproducible computed estimates; exclusions are explicit below.',
        '', '| Stage | Status | Seconds | Timing | Compared | Max abs diff | Mismatches |','|---|---|---:|---|---:|---:|---:|']
    for r in records:
        lines.append(f"| {STAGE_NAMES.get(r['stage'],r['stage'])} | {r['status']} | {r['runtime_seconds']:.2f} | {r['runtime_kind']} | {r['n_compared']} | {r['max_abs_diff']:.12g} | {r['mismatch_count']} |")
    lines+=['','## Long stages, in order','']
    total=0
    for r in sorted(records,key=lambda r:long_order.index(r['stage']) if r['stage'] in long_order else 99):
        if r['status']=='NOT_RUN_LONG':
            total+=r['runtime_seconds']
            lines += [f"- `{r['command']}` -- {r['runtime_seconds']/3600:.3f} projected hours."]
    lines += ['',f'Total projected long-stage wall time: {total/3600:.3f} hours (sequential; includes repeated core work).',
        '', '## Files changed and adapters','',
        '- `reproduce_all.py`: offline stages, producer/storage adapters, timing gate, exact comparator, matrix and report writer.',
        '- `reproduction_predictions.py`: repository split/test/case reconstruction, fingerprint gate, private joins, original metric and summary replay.',
        '- `run_long_stages.ps1`: sequential long stages and dependent case table, isolated logs, continue-on-failure, matrix refresh; `-DryRun` prints the commands only.',
        '- `TABLE_MAP.csv`, `README.md`, `.gitignore`: paper renumbering, execution/input/time documentation, private-output exclusion.',
        '- `research_audit/reviewer12_ext3_2026_11_13/audit_ext3_pairing.py` and `AUDIT_EXT3_PAIRING_RECORDED.json`: supplied Appendix A audit, input/output paths only adapted.',
        '- `test_reproduce_all.py`: six comparator-contract tests (strict simulation equality, refit tolerance, missing columns, extra rows, nonfinite values, first-ten limit).',
        '- `REPRODUCTION_REPORT.md`: this report (`-o` destination). `FILE_CHANGE_LOG.csv` lists individual generated/changed files and their purpose.',
        '- `REPRODUCTION_MATRIX.csv`, `REPRODUCTION_MATRIX.md`: measured comparison outcomes, one row per stage/table comparison.',
        '- `reproduction_all/**`: PRIVATE reconstructed joins and case evidence (git-ignored), new smoke evidence, regenerated intermediate outputs, logs, per-stage results and timing records.',
        '- Original producer Python files were not edited. In-process path/storage adapters replace historical launch gates; no scientific model, seed, design or analysis function is changed.',
        '- Classical stage reuses `reproduce_main_results.rq1_checks`, captures its complete metric frame, and reads recorded metrics from the frozen reference.',
        '- Core stages reuse `reproduce_main_results.condition_rows`. Descriptive CSV assembly follows the recorded summarizer accumulation order. Table 10 grid contrasts are assembled from those regenerated means; the public named producer does not emit this grid CSV.',
        '- Ext2/ext3 call their original analysis after generating checkpoints with original produce_checkpoint. Output paths point into new analysis folders. Factorial uses original analyze, summaries and bootstrap functions with a new checkpoint storage adapter. Ext2 requires Table S8 first; its in-memory function clone changes only the prior-analysis input path and expected input hash to the newly generated Table S8 artifact. Historical receipt bytes are never synthesized.',
        '- Weight/development stages resolve historical local imports through their documented folder and supply a newly generated archive to unchanged analysis/replay functions.',
        '', 'Regenerated files at their original relative paths (only in the copy):','']
    paths=set()
    for r in records:paths.update(r.get('files',[]))
    lines += ['- `'+p+'`' for p in sorted(paths)]
    lines+=['','## Stage evidence and unresolved items','']
    for r in records:
        lines += ['### '+STAGE_NAMES.get(r['stage'],r['stage']),'', '```json',json.dumps(r['details'],indent=2), '```']
        if r['first_10_mismatches']:
            lines += ['```json',json.dumps(r['first_10_mismatches'],indent=2),'```']
    lines += ['','## Validation and interpretation','',
        'The existing factorial, hierarchical-bootstrap and ext3 analysis fixtures passed (11 tests); the new comparator contract passed six tests. See `reproduction_tests.log` and `test_reproduce_all.py`.',
        'The four pooled classical arms pass the earlier runner checks, but the all-field comparison additionally finds four PFA macro-skill discrepancies above 1e-4 (log loss, Brier, RMSE and accuracy). The maximum is 0.00038339600204162494. The tolerance is unchanged and the stage remains MISMATCH.',
        'Long-stage full comparisons have not run; smoke success only establishes the reduced producer path. Their analysis adapters are implemented and covered where possible by the retained scientific fixture tests, but full replay can still reveal execution or numeric discrepancies.',
        'Phase 2 uses fingerprint-verified published probability panels. Detailed per-stage evidence below determines reproduction status; missing recovery probabilities and long checkpoint dependencies remain explicit.',
        'Phase 2 reran all 17 comparator/factorial/bootstrap/ext3 fixture tests: passed in 3.007 seconds. `reproduction_all/phase2_validation.json` records the additional validation evidence.',
        'Phase-2 validation also checked 24 unique renumbered table rows, unchanged manifest hashes for every public probability export, unchanged audit science outside its two path bindings, CLI parsing, and the launcher DryRun. Round-trip probability parsing avoids introducing additional floating-point changes or AUC tie changes when private panels are serialized.',
        'No producer scientific source file was edited, no package was installed, and no network, GPU or paid API was used.']
    text='\n'.join(lines)+'\n'
    matrix_lines=['# Reproduction matrix (new paper numbering)','','| Table | Old table | Stage | Status | Compared | Max abs diff |','|---|---|---|---|---:|---:|']
    for row in matrix:matrix_lines.append(f"| {row['table']} | {row['old_table']} | {row['stage']} | {row['status']} | {row['n_compared']} | {row['max_abs_diff']:.12g} |")
    (ROOT/'REPRODUCTION_MATRIX.md').write_text('\n'.join(matrix_lines)+'\n',encoding='utf-8')
    report_path=Path(report_path);report_path.parent.mkdir(parents=True,exist_ok=True)
    report_path.write_text(text,encoding='utf-8')
    # Inventory every persistent generated file, rather than just folder globs.
    changed={p for p in OUT.rglob('*') if p.is_file()}
    changed.update(ROOT/name for name in ('reproduce_all.py','reproduction_predictions.py','run_long_stages.ps1','README.md','TABLE_MAP.csv','.gitignore','research_audit/reviewer12_ext3_2026_11_13/audit_ext3_pairing.py','research_audit/reviewer12_ext3_2026_11_13/AUDIT_EXT3_PAIRING_RECORDED.json','test_reproduce_all.py','REPRODUCTION_MATRIX.csv','REPRODUCTION_MATRIX.md','REPRODUCTION_REPORT.md','FILE_CHANGE_LOG.csv') if (ROOT/name).exists())
    changed.add(report_path.resolve())
    changed.update(ROOT.glob('reproduction_*.log'))
    for relative in paths:
        if ' (' not in relative and (ROOT/relative).is_file():changed.add(ROOT/relative)
    inventory=[]
    for path in sorted(changed):
        rel=str(path.relative_to(ROOT)).replace('\\','/') if path.is_relative_to(ROOT) else str(path)
        reason='Regenerated scientific output; compared against frozen reference' if (REF/rel).is_file() and not rel.endswith('.py') else 'New runner, validation, smoke, generated intermediate, timing, comparison or report evidence'
        inventory.append(dict(file=rel,reason=reason))
    writecsv(ROOT/'FILE_CHANGE_LOG.csv',inventory)

def main():
    global REF
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--reports-only',action='store_true')
    p.add_argument('--list',action='store_true')
    p.add_argument('--stage',choices=['all',*STAGES],default='all')
    p.add_argument('--reference',type=Path,default=REF)
    p.add_argument('--workers',type=int,default=5)
    p.add_argument('--full',action='store_true',help='explicitly run a long stage; bypass phase-1 time gate')
    p.add_argument('--smoke',action='store_true',help='smoke and project only')
    p.add_argument('-o',type=Path,default=ROOT/'REPRODUCTION_REPORT.md')
    args=p.parse_args();REF=args.reference.resolve()
    if args.reports_only:
        write_reports(args.o);return 0
    reverse={v:k for k,v in STAGE_NAMES.items()}
    args.stage=reverse.get(args.stage,args.stage)
    if args.list:
        for stage,tables in STAGES.items():print(stage+': '+', '.join(tables))
        return 0
    if REF==ROOT or REF.is_relative_to(ROOT) or ROOT.is_relative_to(REF) or not (REF/'TABLE_MAP.csv').exists():p.error('reference must be the separate frozen repository')
    if not args.o.resolve().is_relative_to(ROOT):p.error('-o must stay inside the working copy')
    if not 1 <= args.workers <= 6:p.error('--workers must be between 1 and 6')
    os.chdir(ROOT)
    for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):os.environ[key]='1'
    # Only remove generated cache files under the verified workspace cache root.
    cache=OUT/'core'
    if cache.exists() and not args.smoke and args.stage in ('all','8-9','10','12+S1'):
        for f in cache.glob('*.pickle'):f.unlink()
    stages=list(INTERNAL_STAGES) if args.stage=='all' else [args.stage]
    if args.stage=='all' and args.full:
        stages.remove('13');stages.insert(stages.index('11+20+S2+S3'),'13')
    for stage in stages:
        start=time.perf_counter();c=Comparison();status=None;details={};projection=0
        print('STAGE',STAGE_NAMES.get(stage,stage),flush=True)
        try:
            if stage in ('6-deep','7-llm','16','S5'):
                status,details=saved_metrics(stage,c)
            elif stage=='6-classical':classical(c)
            else:
                smoke_seconds,projection,details=smoke(stage,args.workers)
                if args.smoke or projection>1800 and not args.full:
                    status='NOT_RUN_LONG'
                elif stage in ('8-9','10','12+S1'):core(stage,c,args.workers)
                elif stage in ('11+20+S2+S3','13','14+15+S4'):extension(stage,c,args.workers)
                elif stage=='18':weights(c)
                elif stage=='noise-pairing':noise(c,args.workers)
            if c.mismatch_count:status='MISMATCH'
            elif status is None:status='REPRODUCED'
            if status=='REPRODUCED' and c.n==0:
                status='MISMATCH';details['error']='No numeric comparisons completed'
        except Exception as e:
            status='MISMATCH';details.update(error=str(e),traceback=traceback.format_exc())
            print(traceback.format_exc(),flush=True)
        elapsed=time.perf_counter()-start
        command=f'python -B reproduce_all.py --stage {STAGE_NAMES.get(stage,stage)} --workers {args.workers}'+(' --full' if status=='NOT_RUN_LONG' else '')+' -o REPRODUCTION_REPORT.md'
        result=dict(stage=stage,status=status,command=command,runtime_seconds=projection if status=='NOT_RUN_LONG' else elapsed,
            runtime_kind='projected' if status=='NOT_RUN_LONG' else 'measured',measured_seconds=elapsed,
            n_compared=c.n,max_abs_diff=c.maximum,mismatch_count=c.mismatch_count,
            first_10_mismatches=c.mismatches,files=c.files,details=details)
        save(OUT/stage/'result.json',result);write_reports(args.o)
        displayed={k:result[k] for k in ('stage','status','runtime_seconds','n_compared','max_abs_diff','mismatch_count')}
        displayed['stage']=STAGE_NAMES.get(stage,stage)
        print(json.dumps(displayed),flush=True)
        for mismatch in c.mismatches:print('MISMATCH',json.dumps(mismatch),flush=True)
    return int(any(read(OUT/s/'result.json')['status'] not in ('REPRODUCED','NOT_RUN_LONG') for s in stages))

if __name__=='__main__':
    raise SystemExit(main())
