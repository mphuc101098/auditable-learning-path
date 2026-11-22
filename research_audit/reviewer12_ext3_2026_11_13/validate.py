"""Preproduction tests, exact archived replay and timed new-seed smoke."""
import itertools,json,time,unittest
from pathlib import Path
import numpy as np
from research_audit.reviewer12_ext3_2026_11_13 import runner as x
from research_audit.reviewer12_ext3_2026_11_13.producer import *
from simulation_v2.contracts import LatentState,LearnerParameters
from simulation_v2.transition import transition,TransitionConfig
from .privileged import oracle_path,expected_step
from unittest.mock import patch
class Tests(unittest.TestCase):
    def test_baseline_only(self):
        import inspect
        self.assertEqual(tuple(inspect.signature(oracle_path).parameters),('baseline','graph','parameters','family','config','budget','width'))
        state=LatentState({'a':.2,'b':.4,'c':.6}); params=LearnerParameters(dict.fromkeys(state.values,1.),1.)
        with patch('simulation_v2.transition.event_disturbances',side_effect=AssertionError('future noise access')), patch('simulation_v2.learner.draw_observations',side_effect=AssertionError('response access')):
            oracle_path(state,None,params,'A0',TransitionConfig(),2)
    def test_greedy_and_exhaustive(self):
        state=LatentState({'a':.2,'b':.4,'c':.3}); params=LearnerParameters({'a':1.,'b':.8,'c':1.2},1.)
        graph=EnvironmentGraph(frozenset(state.values),frozenset((('a','b'),('b','c'))))
        for fam in ('A0','B_WEAK','B_STRONG','C_TRANSFER'):
            env=None if fam=='A0' else graph; cfg=TransitionConfig(); current=state; path=[]
            score=lambda s:sum(s.values[c]-state.values[c] for c in sorted(state.values))/3
            for depth in range(3):
                c=min((c for c in sorted(state.values) if c not in path),key=lambda c:(-score(expected_step(current,c,env,params,fam,cfg)),c))
                path.append(c); current=expected_step(current,c,env,params,fam,cfg)
            self.assertEqual(tuple(path),oracle_path(state,env,params,fam,cfg,3,1).concepts)
            candidates=[]
            for seq in itertools.permutations(sorted(state.values)):
                current=state
                for c in seq: current=expected_step(current,c,env,params,fam,cfg)
                candidates.append((-score(current),seq))
            self.assertEqual(min(candidates)[1],oracle_path(state,env,params,fam,cfg,3,16).concepts)
    def test_grid_bootstrap(self):
        self.assertEqual(len(x.design()),38); self.assertEqual(len(x.design(True)),10)
        plan=x.bootstrap_plan(11); v=np.arange(800,dtype=float).reshape(10,20,4)
        for mode in ('EXACT','PARTIAL_HIGH9','PARTIAL_LOW9'):
            d=x.resample(v,mode,plan)
            for i in range(11):
                manual=v.reshape(10,80)[:,plan[0][i]].mean(axis=-1) if mode=='EXACT' else np.stack([v[:,g,rr].mean(axis=1) for g,rr in zip(plan[1][i],plan[2][i])]).mean(axis=0)
                np.testing.assert_array_equal(d[i],manual)

def replay():
    x.runtime_checks(); x.source_checks(); assert x.verify_frozen_snapshot()==39
    dec=x.load_decision_graph(x.GRAPH_FILE,x.GRAPH_SHA); env=EnvironmentGraph(dec.nodes,dec.edges)
    base=Path('artifacts/SimulationV2/runs/2834b46361280021aa9aaa9d9827c752367b3d60cf4111b00b5d67c08eb3737e/research-study')
    oldbase=Path('artifacts/SimulationV2/reviewer12-factorial/1b34b605b1499c970a415cc29e595380d2586b79d5f4294d96aaf723680b061c')
    results=[]
    for cellid,gamma in [('V2-003',.25),('V2-015',2.5)]:
        c=next(c for c in x.templates() if c.source_id==cellid); seed=20261014 if gamma else 20261114
        diffs=[]; n=0; missing=0; archives=[]; t0=time.perf_counter()
        for g,r in itertools.product(range(1,21),range(1,5)):
            path=base/'chunks'/f'{cellid}--g{g:02}--r{r:02}.json' if gamma else oldbase/'chunks'/f'PDS-RB-CENTER-{cellid}--g{g:02}--r{r:02}.json'
            wrapper=json.loads(path.read_bytes()); old=wrapper['payload']
            assert wrapper['payload_sha256']==__import__('hashlib').sha256(x.canonical_bytes(old)).hexdigest()
            archives.append(x.sha(path))
            produced=produce_checkpoint(Profile('REPLAY',gamma=gamma),c,g,r,dec,env,Streams(seed),privileged=False)
            if gamma: expected={(z['learner_id'],z['policy']):z['primary'] for z in old['rows']}
            else: expected={(t['learner_id'],pol):q['record']['primary'] for t in old['traces'] for pol,q in t['policies'].items()}
            for t in produced['traces']:
                for pol,z in t['policies'].items():
                    if (t['learner_id'],pol) not in expected: continue
                    a=z['record']['primary']; b=expected[t['learner_id'],pol]; n+=1
                    if a is None or b is None: assert a is b; missing+=1
                    else: diffs.append(abs(a-b))
        maxdiff=max(diffs,default=0); assert maxdiff<=1e-12
        results.append(dict(cell=cellid,gamma=gamma,seed=seed,checkpoints=80,comparisons=n,paired_missing=missing,max_abs_difference=maxdiff,exact_equal=all(z==0 for z in diffs),elapsed_seconds=time.perf_counter()-t0,archive_hashes=archives))
        print(json.dumps({k:v for k,v in results[-1].items() if k!='archive_hashes'}),flush=True)
    c=next(c for c in x.templates() if c.source_id=='V2-016'); e,_=x.environment(c,1,dec,Streams(x.SEED))
    t0=time.perf_counter(); smoke=produce_checkpoint(Profile('SMOKE'),c,1,1,dec,e,Streams(x.SEED),learners=2); elapsed=time.perf_counter()-t0
    x.save(x.ROOT/'SMOKE_OUTPUT.json',smoke)
    seconds_cell=elapsed/2*20*80*1.25
    estimates=[seconds_cell*n for n in (38,10)]
    reduced=estimates[0]>3*3600
    x.save(x.ROOT/'VALIDATION.json',dict(replays=results,smoke_seconds=elapsed,smoke_learners=2,smoke_cell=c.source_id,seconds_per_cell=seconds_cell,estimated_seconds=estimates,reduced=reduced,free_bytes={d:__import__('shutil').disk_usage(d+':/').free for d in ('C','D')}))
    print(json.dumps(dict(smoke_seconds=elapsed,estimated_hours=[s/3600 for s in estimates],reduced=reduced)),flush=True)
if __name__=='__main__':
    suite=unittest.defaultTestLoader.loadTestsFromTestCase(Tests); result=unittest.TextTestRunner(verbosity=2).run(suite)
    if not result.wasSuccessful(): raise SystemExit(1)
    replay()
