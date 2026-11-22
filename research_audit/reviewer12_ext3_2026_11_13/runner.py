"""Prospective Extension 2 schedule, write-once archive, automatic descriptive analysis."""
from __future__ import annotations
import csv, hashlib, itertools, json, math, os, shutil, sys, time, traceback
from pathlib import Path
import numpy as np
from research_audit.reviewer12_ext3_2026_11_13.producer import Profile, Cell, produce_checkpoint, POLICIES
from simulation_v2.rng import Streams, canonical_bytes
from simulation_v2.graph import load_decision_graph, EnvironmentGraph, transform
from simulation_v2.gate_p_preflight import GRAPH_FILE, GRAPH_SHA, source_checks, runtime_checks
from simulation_v2.experiment import verify_frozen_snapshot
ROOT=Path(__file__).resolve().parent
PROJECT=ROOT.parents[1]
BASE=Path('artifacts/SimulationV2/reviewer12-ext3')
MANIFEST=PROJECT/'research_audit/phase_02_frozen/EXPERIMENT_MANIFEST.json'
SEED=20261118
BOOT_SEED=20261119
CONTRASTS=tuple(('ORACLE-PLAN',b) for b in ('G-M','P','B3','B1','RANDOM','GM-TRUE'))+(('GM-TRUE','G-M'),('ORACLE-GREEDY','ORACLE-PLAN'),('G-M','RANDOM'))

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
    return tuple(Cell(z['cellId'],z['environment'],z['graphMode'],z['budget']) for z in json.loads(MANIFEST.read_bytes())['cells'] if z['focused'])
def design(reduced=False):
    cells=[z for z in json.loads(MANIFEST.read_bytes())['cells'] if z['focused'] if reduced] if reduced else [z for z in json.loads(MANIFEST.read_bytes())['cells'] if z['block']=='core']
    return [dict(id=z['cellId'],profile=Profile('REFERENCE'),cell=Cell(z['cellId'],z['environment'],z['graphMode'],z['budget'])) for z in cells]
def mismatch(mode): return mode not in ('NONE','EXACT')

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
    if not mismatch(mode): return v.reshape(v.shape[0],80)[:,e].mean(axis=-1).T
    selected=np.take(v,g,axis=1)
    return np.take_along_axis(selected,r[None,:,:,:],axis=-1).mean(axis=(-1,-2)).T

def analyze(run,items,markers):
    from .analysis import analyze as analysis
    analysis(run,items,markers)

def run():
    freeze_verify(); conf=json.loads((ROOT/'DESIGN.json').read_bytes()); items=design(conf['reduced'])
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
                        data['experiment']='reviewer12-ext3'; data['graph_transform']=rec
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
