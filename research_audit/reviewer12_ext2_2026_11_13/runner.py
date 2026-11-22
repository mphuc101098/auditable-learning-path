"""Prospective Extension 2 schedule, write-once archive, automatic descriptive analysis."""
from __future__ import annotations
import csv, hashlib, itertools, json, math, os, shutil, sys, time, traceback
from pathlib import Path
import numpy as np
from research_audit.reviewer12_ext2_2026_11_13.producer import Profile, Cell, produce_checkpoint, POLICIES
from simulation_v2.rng import Streams, canonical_bytes
from simulation_v2.graph import load_decision_graph, EnvironmentGraph, transform
from simulation_v2.gate_p_preflight import GRAPH_FILE, GRAPH_SHA, source_checks, runtime_checks
from simulation_v2.experiment import verify_frozen_snapshot
ROOT=Path(__file__).resolve().parent
PROJECT=ROOT.parents[1]
BASE=Path('artifacts/SimulationV2/reviewer12-ext2')
MANIFEST=PROJECT/'research_audit/phase_02_frozen/EXPERIMENT_MANIFEST.json'
SEED=20261116
BOOT_SEED=20261117
CONTRASTS=(('P','G-M'),('P','B3'),('B3','B1'),('G-M','B1'))

def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def save(p,obj):
    p=Path(p); p.parent.mkdir(parents=True,exist_ok=True)
    raw=canonical_bytes(obj)
    if p.exists():
        if p.read_bytes()!=raw: raise ValueError(f'write-once mismatch: {p}')
        return
    tmp=p.with_suffix(p.suffix+'.pending')
    with tmp.open('xb') as f: f.write(raw); f.flush(); os.fsync(f.fileno())
    os.rename(tmp,p)
def templates():
    return tuple(Cell(x['cellId'],x['environment'],x['graphMode'],x['budget']) for x in json.loads(MANIFEST.read_bytes())['cells'] if x['focused'])
def factorial(half=False):
    result=[]
    for i,(h,e,d,s) in enumerate(itertools.product((.05,.40),(.04,.16),(.7,1.8),(.005,.02)),1):
        signs=[-1 if v==lo else 1 for v,lo in zip((h,e,d,s),(.05,.04,.7,.005))]
        if not half or math.prod(signs)==1: result.append(Profile(f'H{i:02}',e,d,s,h))
    return tuple(result)
def design(half=False,drop_partial=False):
    result=[]
    for b in (5,10): result.append(dict(id=f'A-ANCHOR-b{b}',part='A',profile=Profile('A0',gamma=0),cell=Cell(f'A0-b{b}','A0','NONE',b)))
    for gamma,mode,b in itertools.product((.25,.5,1.,1.5,2.5),('EXACT',) if drop_partial else ('EXACT','PARTIAL_HIGH9'),(5,10)):
        result.append(dict(id=f'A-g{gamma}-{mode}-b{b}',part='A',profile=Profile(f'G{gamma}',gamma=gamma),cell=Cell(f'B-{mode}-b{b}','B_WEAK',mode,b)))
    for p,c in itertools.product(factorial(half),templates()): result.append(dict(id=f'B-{p.profile_id}-{c.source_id}',part='B',profile=p,cell=c))
    return result

def environment(c,g,decision,streams):
    if c.graph_mode=='NONE': return None,None
    if c.graph_mode=='EXACT': return EnvironmentGraph(decision.nodes,decision.edges),None
    env,rec=transform(decision,c.graph_mode,g,streams)
    from dataclasses import asdict
    return env,asdict(rec)
def freeze_verify():
    freeze=json.loads((ROOT/'SOURCE_FREEZE.json').read_bytes())
    for p,digest in freeze['files'].items():
        if sha(Path(p))!=digest: raise ValueError(f'frozen source differs: {p}')
    if verify_frozen_snapshot()!=39 or sha(GRAPH_FILE)!=GRAPH_SHA: raise ValueError('frozen original differs')
    source_checks(); runtime_checks()
    return freeze

def csvwrite(path,rows):
    import io
    s=io.StringIO(newline=''); w=csv.DictWriter(s,fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    raw=s.getvalue().encode('utf-8'); path=Path(path)
    if path.exists():
        if path.read_bytes()!=raw: raise ValueError('derived CSV differs')
    else:
        with path.open('xb') as f: f.write(raw)

def bootstrap_plan(draws=4000):
    rng=np.random.Generator(np.random.PCG64(BOOT_SEED))
    return (rng.integers(0,80,(draws,80),dtype=np.int16),rng.integers(0,20,(draws,20),dtype=np.int16),rng.integers(0,4,(draws,20,4),dtype=np.int16))
def resample(v,mode,plan):
    e,g,r=plan
    if mode!='PARTIAL_HIGH9': return v.reshape(4,80)[:,e].mean(axis=-1).T
    selected=np.take(v,g,axis=1)
    return np.take_along_axis(selected,r[None,:,:,:],axis=-1).mean(axis=(-1,-2)).T

def analyze(run,items,markers):
    plan=bootstrap_plan(); planpath=run/'bootstrap_plan.npz'
    if not planpath.exists(): np.savez_compressed(planpath,e80=plan[0],graph=plan[1],nested=plan[2],seed=BOOT_SEED)
    else:
        stored=np.load(planpath)
        assert all(np.array_equal(stored[k],v) for k,v in zip(('e80','graph','nested'),plan))
    values=[]; draws=[]; rows=[]; reference_missing=None
    for item in items:
        cid=item['id']; v=np.empty((4,20,4)); weighted=np.zeros(4); count=0
        mark=markers[cid]; cell_missing=[]
        for g,r in itertools.product(range(1,21),range(1,5)):
            p=run/'cells'/cid/f'g{g:02}-r{r:02}.json'
            assert sha(p)==mark['checkpoints'][p.name]
            data=json.loads(p.read_bytes()); paired=[[] for _ in CONTRASTS]
            assert len(data['traces'])==20 and {t['learner_id'] for t in data['traces']}==set(range(1,21))
            for t in data['traces']:
                assert set(t['policies'])==set(POLICIES)
                rec={k:v['record'] for k,v in t['policies'].items()}
                missing={z['primary'] is None for z in rec.values()}; trueweak={z['true_weak_count'] for z in rec.values()}
                assert len(missing)==len(trueweak)==1 and next(iter(missing))==(next(iter(trueweak))==0)
                cell_missing.append(next(iter(missing)))
                if next(iter(missing)):
                    assert {z['primary_reason'] for z in rec.values()}=={'EMPTY_BASELINE_TRUE_WEAK_SET'}
                    continue
                assert all(z['primary_reason'] is None and math.isfinite(z['primary']) and -1<=z['primary']<=1 for z in rec.values())
                count+=1
                for k,(a,b) in enumerate(CONTRASTS): paired[k].append(rec[a]['primary']-rec[b]['primary'])
            assert len(paired[0])>0
            for k,x in enumerate(paired): v[k,g-1,r-1]=math.fsum(x)/len(x); weighted[k]+=math.fsum(x)
        if reference_missing is None: reference_missing=cell_missing
        else: assert cell_missing==reference_missing, 'cross-profile/budget missingness differs'
        d=resample(v,item['cell'].graph_mode,plan); values.append(v); draws.append(d)
        from dataclasses import asdict
        for k,(a,b) in enumerate(CONTRASTS):
            lo,hi=np.percentile(d[:,k],[2.5,97.5])
            rows.append(dict(cell=cid,part=item['part'],**asdict(item['profile']),environment=item['cell'].environment,graph_mode=item['cell'].graph_mode,budget=item['cell'].budget,contrast=f'{a}-{b}',learner_weighted_mean=weighted[k]/count,equal_upper_unit_mean=float(v[k].mean()),available=count,missing=1600-count,hierarchy='G20' if item['cell'].graph_mode=='PARTIAL_HIGH9' else 'E80',ci95_low=float(lo),ci95_high=float(hi)))
    values=np.asarray(values); draws=np.asarray(draws).transpose(1,0,2)
    npz=run/'bootstrap_draws.npz'
    if not npz.exists(): np.savez_compressed(npz,cell_contrasts=draws,upper_units=values)
    csvwrite(ROOT/'CELL_RESULTS.csv',rows)
    bprofiles=factorial(json.loads((ROOT/'DESIGN.json').read_bytes())['half'])
    profrows=[]; effects=[]; points=values.mean(axis=(-1,-2))
    profilepoints=[]; profiledraws=[]
    for p in bprofiles:
        idx=[i for i,x in enumerate(items) if x['part']=='B' and x['profile']==p]; assert len(idx)==10
        pp=points[idx].mean(axis=0); pd=draws[:,idx].mean(axis=1); profilepoints.append(pp); profiledraws.append(pd)
        for k,(a,b) in enumerate(CONTRASTS):
            lo,hi=np.percentile(pd[:,k],[2.5,97.5]); profrows.append(dict(profile=p.profile_id,contrast=f'{a}-{b}',mean=float(pp[k]),ci95_low=float(lo),ci95_high=float(hi)))
    profilepoints=np.asarray(profilepoints); profiledraws=np.asarray(profiledraws).transpose(1,0,2)
    signs={name:np.array([-1 if getattr(p,attr)==lo else 1 for p in bprofiles]) for name,attr,lo in [('h','h',.05),('eta','eta',.04),('D','discrimination',.7),('sigma','noise_sd',.005)]}
    # Effects are difference-of-means for mains; difference-of-differences for interactions.
    for term in [('h',),('eta',),('D',),('sigma',),('h','eta'),('h','D'),('h','sigma')]:
        weights=np.prod([signs[t] for t in term],axis=0)*(2**len(term))/len(bprofiles)
        for k in (0,1):
            sample=profiledraws[:,:,k]@weights; lo,hi=np.percentile(sample,[2.5,97.5])
            effects.append(dict(term='x'.join(term),alias=({'h':'etaxDxsigma','eta':'hxDxsigma','D':'hxetaxsigma','sigma':'hxetaxD','hxeta':'Dxsigma','hxD':'etaxsigma','hxsigma':'etaxD'}['x'.join(term)] if len(bprofiles)==8 else ''),contrast='-'.join(CONTRASTS[k]),point=float(profilepoints[:,k]@weights),ci95_low=float(lo),ci95_high=float(hi)))
    csvwrite(ROOT/'PROFILE_RESULTS.csv',profrows); csvwrite(ROOT/'FACTORIAL_EFFECTS.csv',effects)
    summary={'status':'descriptive exploratory conditional on simulator; unadjusted non-simultaneous percentile intervals', 'B_sign_counts':{},'A_sign_brackets':[],'A_P_minus_GM_negative_every_gamma':{}}
    for k in (0,1):
        idx=[i for i,x in enumerate(items) if x['part']=='B']; a=points[idx,k]
        summary['B_sign_counts']['-'.join(CONTRASTS[k])]={'negative':int((a<0).sum()),'positive':int((a>0).sum()),'zero':int((a==0).sum()),'missing':int(np.isnan(a).sum()),'total':len(idx)}
    for mode,b in itertools.product(('EXACT','PARTIAL_HIGH9'),(5,10)):
        idx=sorted([i for i,x in enumerate(items) if x['part']=='A' and x['cell'].graph_mode==mode and x['cell'].budget==b],key=lambda i:items[i]['profile'].gamma)
        if not idx: continue
        summary['A_P_minus_GM_negative_every_gamma'][f'{mode}-b{b}']=bool((points[idx,0]<0).all())
        for k in (2,3):
            brackets=[]
            for i,j in zip(idx,idx[1:]):
                if np.sign(points[i,k])!=np.sign(points[j,k]): brackets.append([items[i]['profile'].gamma,items[j]['profile'].gamma])
            summary['A_sign_brackets'].append(dict(mode=mode,budget=b,contrast='-'.join(CONTRASTS[k]),brackets=brackets))
    oldpath=Path('artifacts/SimulationV2/reviewer12-factorial/1b34b605b1499c970a415cc29e595380d2586b79d5f4294d96aaf723680b061c/analysis.json')
    assert sha(oldpath)=='762b937e239d9fe6450b9d0879633fb9fbd1d5a840ea0262cad21fd44f445904'
    old=json.loads(oldpath.read_bytes())['summary_rows']
    summary['prior_factorial_sign_counts']={c:{'negative':sum(z['mean']<0 for z in old if z['contrast']==c),'positive':sum(z['mean']>0 for z in old if z['contrast']==c),'total':sum(z['contrast']==c for z in old)} for c in ('P-G-M','P-B3')}
    comparisons=[]
    for i,item in enumerate(items):
        if item['part']!='B': continue
        p=item['profile']; cell=item['cell']
        for k in (0,1):
            c='-'.join(CONTRASTS[k])
            previous=[z for z in old if z['cell']==cell.source_id and z['contrast']==c and z['eta']==p.eta and z['discrimination']==p.discrimination and z['noise_sd']==p.noise_sd]
            assert len(previous)==1
            ov=previous[0]['mean']; nv=float(points[i,k])
            comparisons.append(dict(cell=item['id'],contrast=c,h=p.h,prior_h=.20,prior_profile=previous[0]['profile'],new_mean=nv,prior_mean=ov,new_sign=int(np.sign(nv)),prior_sign=int(np.sign(ov)),same_sign=bool(np.sign(nv)==np.sign(ov))))
    csvwrite(ROOT/'PRIOR_SIGN_COMPARISON.csv',comparisons)
    summary['matched_prior_sign_agreement']={c:dict(same=sum(z['same_sign'] for z in comparisons if z['contrast']==c),total=sum(z['contrast']==c for z in comparisons)) for c in ('P-G-M','P-B3')}
    summary['comparison_limit']='Prior h=.20 run seed 20261114 versus new seed 20261116; separately seeded runs, 90 versus current B cell count, different profile grid; no causal attribution across runs.'
    save(ROOT/'DESCRIPTIVE_SUMMARY.json',summary)
    outputs=[ROOT/x for x in ('CELL_RESULTS.csv','PROFILE_RESULTS.csv','FACTORIAL_EFFECTS.csv','DESCRIPTIVE_SUMMARY.json','PRIOR_SIGN_COMPARISON.csv')]+[planpath,npz]
    save(run/'ANALYSIS_COMPLETE.json',dict(seed=BOOT_SEED,draws=4000,source_freeze_sha256=sha(ROOT/'SOURCE_FREEZE.json'),run_complete_sha256=sha(run/'RUN_COMPLETE.json'),artifacts={str(p):sha(p) for p in outputs}))

def run():
    freeze_verify(); conf=json.loads((ROOT/'DESIGN.json').read_bytes()); items=design(conf['half'],conf['drop_partial'])
    run=BASE/conf['run_id']; run.mkdir(parents=True,exist_ok=True)
    try:
        if (run/'RUN_FAILED.json').exists(): raise RuntimeError('Prior failure marker exists; report without redesign')
        save(run/'binding.json',dict(design=conf,source_freeze_sha256=sha(ROOT/'SOURCE_FREEZE.json')))
        dec=load_decision_graph(GRAPH_FILE,GRAPH_SHA); streams=Streams(SEED); markers={}
        for index,item in enumerate(items,1):
            freeze_verify()
            if shutil.disk_usage('artifacts/local').free<24*1024**3: raise RuntimeError('. less than 24 GiB free')
            cellroot=run/'cells'/item['id']; cellroot.mkdir(parents=True,exist_ok=True); hashes={}
            for g in range(1,21):
                env,rec=environment(item['cell'],g,dec,streams)
                for r in range(1,5):
                    path=cellroot/f'g{g:02}-r{r:02}.json'; receipt=path.with_suffix('.sha256.json')
                    if path.exists():
                        if not receipt.exists() or json.loads(receipt.read_bytes())['sha256']!=sha(path): raise RuntimeError(f'checkpoint receipt mismatch {path}')
                    else:
                        data=produce_checkpoint(item['profile'],item['cell'],g,r,dec,env,streams)
                        data['experiment']='reviewer12-ext2'; data['graph_transform']=rec
                        save(path,data); save(receipt,{'sha256':sha(path)})
                    hashes[path.name]=sha(path)
            marker=dict(cell=item['id'],checkpoints=hashes,source_freeze_sha256=sha(ROOT/'SOURCE_FREEZE.json'))
            save(cellroot/'CELL_COMPLETE.json',marker); markers[item['id']]=marker
            print(json.dumps(dict(completed_cells=index,total_cells=len(items),cell=item['id'],marker_sha256=sha(cellroot/'CELL_COMPLETE.json'),time=time.time())),flush=True)
        save(run/'RUN_COMPLETE.json',dict(cells={k:sha(run/'cells'/k/'CELL_COMPLETE.json') for k in markers},source_freeze_sha256=sha(ROOT/'SOURCE_FREEZE.json'),time=time.time()))
        analyze(run,items,markers)
        print('ANALYSIS_COMPLETE',flush=True)
    except BaseException as exc:
        save(run/'RUN_FAILED.json',dict(reason=str(exc),traceback=traceback.format_exc(),time=time.time())); raise
if __name__=='__main__': run()
