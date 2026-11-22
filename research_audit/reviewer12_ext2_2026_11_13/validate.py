"""Preproduction tests, exact archived replay and timed new-seed smoke."""
import itertools,json,time,unittest
from pathlib import Path
import numpy as np
from research_audit.reviewer12_ext2_2026_11_13 import runner as x
from research_audit.reviewer12_ext2_2026_11_13.producer import *
from simulation_v2.contracts import LatentState,LearnerParameters
from simulation_v2.transition import transition,TransitionConfig
class Tests(unittest.TestCase):
    def test_grid(self):
        self.assertEqual(len(x.factorial()),16); self.assertEqual(len(x.factorial(True)),8)
        self.assertEqual(len(x.design()),182); self.assertEqual(len(x.design(True)),102); self.assertEqual(len(x.design(True,True)),92)
        self.assertEqual(len({z['id'] for z in x.design()}),182)
        for p in x.factorial(True): self.assertEqual(np.prod([-1 if v==lo else 1 for v,lo in zip((p.h,p.eta,p.discrimination,p.noise_sd),(.05,.04,.7,.005))]),1)
    def test_gamma(self):
        graph=EnvironmentGraph(frozenset(('a','b')) ,frozenset((('a','b'),)))
        s=LatentState({'a':.4,'b':.3}); p=LearnerParameters({'a':1.,'b':1.},1.)
        for gamma in (.25,.5,1.,1.5,2.5):
            c=Cell('t','B_WEAK','EXACT',5); cfg=gamma_config(Profile('t',gamma=gamma),c)
            out=transition(s,'b',graph,p,'B_WEAK',{'b':0.},cfg)
            self.assertEqual(out.values['b'],.3+.09*.4**gamma*(1-.3))
        for fam,gamma in [('B_WEAK',.25),('B_STRONG',2.5)]:
            self.assertEqual(transition(s,'b',graph,p,fam,{'b':.001},gamma_config(Profile('t',gamma=gamma),Cell('t',fam,'EXACT',5))),transition(s,'b',graph,p,fam,{'b':.001},TransitionConfig()))
    def test_joint_bootstrap(self):
        plan=x.bootstrap_plan(11); v=np.arange(320,dtype=float).reshape(4,20,4)
        for mode in ('EXACT','PARTIAL_HIGH9'):
            d=x.resample(v,mode,plan)
            for i in range(11):
                manual=v.reshape(4,80)[:,plan[0][i]].mean(axis=-1) if mode=='EXACT' else np.stack([v[:,g,rr].mean(axis=1) for g,rr in zip(plan[1][i],plan[2][i])]).mean(axis=0)
                np.testing.assert_array_equal(d[i],manual)

def replay():
    x.runtime_checks(); x.source_checks(); assert x.verify_frozen_snapshot()==39
    dec=x.load_decision_graph(x.GRAPH_FILE,x.GRAPH_SHA); env=EnvironmentGraph(dec.nodes,dec.edges)
    base=Path('artifacts/SimulationV2/runs/2834b46361280021aa9aaa9d9827c752367b3d60cf4111b00b5d67c08eb3737e/research-study')
    oldbase=Path('artifacts/SimulationV2/reviewer12-factorial/1b34b605b1499c970a415cc29e595380d2586b79d5f4294d96aaf723680b061c')
    results=[]
    for cellid,gamma in [('V2-003',.25),('V2-015',2.5),('V2-003',None)]:
        c=next(c for c in x.templates() if c.source_id==cellid); seed=20261014 if gamma else 20261114
        diffs=[]; n=0; missing=0; archives=[]; t0=time.perf_counter()
        for g,r in itertools.product(range(1,21),range(1,5)):
            path=base/'chunks'/f'{cellid}--g{g:02}--r{r:02}.json' if gamma else oldbase/'chunks'/f'PDS-RB-CENTER-{cellid}--g{g:02}--r{r:02}.json'
            wrapper=json.loads(path.read_bytes()); old=wrapper['payload']
            assert wrapper['payload_sha256']==__import__('hashlib').sha256(x.canonical_bytes(old)).hexdigest()
            archives.append(x.sha(path))
            produced=produce_checkpoint(Profile('REPLAY',gamma=gamma),c,g,r,dec,env,Streams(seed))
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
    t0=time.perf_counter(); smoke=produce_checkpoint(Profile('SMOKE',gamma=.5),c,1,1,dec,e,Streams(x.SEED),learners=2); elapsed=time.perf_counter()-t0
    x.save(x.ROOT/'SMOKE_OUTPUT.json',smoke)
    # Conservative 25% overhead, 20 learners/checkpoint, 80 checkpoints/cell.
    seconds_cell=elapsed/2*20*80*1.25
    full=seconds_cell*182; half=seconds_cell*102; reduced=seconds_cell*92
    # Old evidence gives ~94 minutes for 90 four-policy cells, ~1.04 min/cell;
    # conservative seven-policy scaling 1.75 and 25% overhead supplies a second floor.
    historical_seconds_cell=94*60/90*7/4*1.25
    seconds_cell=max(seconds_cell,historical_seconds_cell)
    estimates=[seconds_cell*n for n in (182,102,92)]
    chosen=next((i for i,s in enumerate(estimates) if s<=4*3600),None)
    x.save(x.ROOT/'VALIDATION.json',dict(replays=results,smoke_seconds=elapsed,smoke_learners=2,seconds_per_cell=seconds_cell,estimated_seconds=estimates,chosen_reduction=chosen,free_bytes={d:__import__('shutil').disk_usage(d+':/').free for d in ('C','D')}))
    print(json.dumps(dict(smoke_seconds=elapsed,estimated_hours=[s/3600 for s in estimates],chosen=chosen)),flush=True)
if __name__=='__main__':
    suite=unittest.defaultTestLoader.loadTestsFromTestCase(Tests); result=unittest.TextTestRunner(verbosity=2).run(suite)
    if not result.wasSuccessful(): raise SystemExit(1)
    replay()
