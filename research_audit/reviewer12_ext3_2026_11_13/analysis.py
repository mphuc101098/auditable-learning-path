"""Prespecified joint paired descriptive summaries, shares and exceedances."""
import itertools,json,math
import numpy as np
from . import runner as x
from .producer import POLICIES,FROZEN_POLICIES

def analyze(run,items,markers):
    plan=x.bootstrap_plan(); np.savez_compressed(run/'bootstrap_plan.npz',e80=plan[0],graph=plan[1],nested=plan[2],seed=x.BOOT_SEED)
    rows=[]; shares=[]; exceed=[]; points=[]; draws=[]; counts=[]
    pairs=x.CONTRASTS; names=list(POLICIES); pi={n:i for i,n in enumerate(names)}
    def interval(a): return tuple(float(v) for v in np.percentile(a,[2.5,97.5]))
    for item in items:
        c=item['cell']; cid=item['id']; v=np.empty((len(names),20,4)); total=np.zeros(len(names)); n=0; ex={pol:0 for pol in FROZEN_POLICIES}
        for g,r in itertools.product(range(1,21),range(1,5)):
            path=run/'cells'/cid/f'g{g:02}-r{r:02}.json'
            assert x.sha(path)==markers[cid]['checkpoints'][path.name]
            data=json.loads(path.read_bytes()); values=[]
            assert len(data['traces'])==20
            for t in data['traces']:
                rec=t['policies']; vals=[rec[k]['record']['primary'] for k in names]
                if any(z is None for z in vals):
                    assert all(z is None for z in vals); continue
                assert all(math.isfinite(z) for z in vals)
                values.append(vals)
                for pol in ex: ex[pol]+=int(vals[pi[pol]]>vals[pi['ORACLE-PLAN']])
            assert values
            ar=np.array(values); v[:,g-1,r-1]=ar.mean(axis=0); total+=ar.sum(axis=0); n+=len(values)
        point=v.mean(axis=(1,2)); d=x.resample(v,c.graph_mode,plan)
        points.append(point); draws.append(d); counts.append(n)
        common=dict(cell=cid,environment=c.environment,graph_mode=c.graph_mode,budget=c.budget,available=n,missing=1600-n,hierarchy='G20' if x.mismatch(c.graph_mode) else 'E80')
        for a,b in pairs:
            k,j=pi[a],pi[b]; lo,hi=interval(d[:,k]-d[:,j])
            rows.append(dict(**common,contrast=a+' minus '+b,learner_weighted_mean=float((total[k]-total[j])/n),equal_upper_unit_mean=float(point[k]-point[j]),ci95_low=lo,ci95_high=hi))
        # Cell means here are learner-weighted; bootstrap repeats the frozen upper-unit procedure.
        denom=(total[pi['ORACLE-PLAN']]-total[pi['RANDOM']])/n
        dd=d[:,pi['ORACLE-PLAN']]-d[:,pi['RANDOM']]; dl,dh=interval(dd)
        for pol in ('G-M','P','B3','B1'):
            ok=dl>0
            rat=(d[:,pi[pol]]-d[:,pi['RANDOM']])/dd if ok else None
            lo,hi=interval(rat) if ok else (None,None)
            shares.append(dict(**common,policy=pol,status='estimable' if ok else 'not estimable',share=float((total[pi[pol]]-total[pi['RANDOM']])/n/denom) if ok else None,ci95_low=lo,ci95_high=hi,denominator=denom,denominator_ci95_low=dl,denominator_ci95_high=dh))
        exceed.append(dict(cell=cid,available=n,missing=1600-n,policies={pol:dict(learners_exceeding=ex[pol],cell_mean_exceeds=bool(total[pi[pol]]>total[pi['ORACLE-PLAN']])) for pol in ex}))
    points=np.array(points); draws=np.array(draws).transpose(1,0,2)
    np.savez_compressed(run/'bootstrap_draws.npz',policy_draws=draws,policy_means=points)
    family=[]
    for grouping,attr in (('environment_family','environment'),('graph_treatment','graph_mode')):
        for value in sorted({getattr(i['cell'],attr) for i in items}):
            idx=[j for j,i in enumerate(items) if getattr(i['cell'],attr)==value]
            pp=points[idx].mean(axis=0); dd=draws[:,idx,:].mean(axis=1)
            for a,b in pairs:
                lo,hi=interval(dd[:,pi[a]]-dd[:,pi[b]])
                family.append(dict(grouping=grouping,group=value,cells=len(idx),available=sum(counts[j] for j in idx),metric=a+' minus '+b,mean=float(pp[pi[a]]-pp[pi[b]]),ci95_low=lo,ci95_high=hi,status='descriptive'))
            den=dd[:,pi['ORACLE-PLAN']]-dd[:,pi['RANDOM']]; ok=interval(den)[0]>0
            for pol in ('G-M','P','B3','B1'):
                lo,hi=interval((dd[:,pi[pol]]-dd[:,pi['RANDOM']])/den) if ok else (None,None)
                family.append(dict(grouping=grouping,group=value,cells=len(idx),available=sum(counts[j] for j in idx),metric=pol+' attained share',mean=float((pp[pi[pol]]-pp[pi['RANDOM']])/(pp[pi['ORACLE-PLAN']]-pp[pi['RANDOM']])) if ok else None,ci95_low=lo,ci95_high=hi,status='estimable' if ok else 'not estimable'))
    x.csvwrite(x.ROOT/'CELL_RESULTS.csv',rows); x.csvwrite(x.ROOT/'SHARE_RESULTS.csv',shares); x.csvwrite(x.ROOT/'FAMILY_SUMMARY.csv',family)
    x.save(x.ROOT/'DESCRIPTIVE_SUMMARY.json',dict(status='descriptive exploratory conditional on simulator; unadjusted intervals; no hypothesis tests',oracle='privileged beam reference, not a proven upper bound',decomposition='GM-TRUE minus G-M: associated with estimate and graph error under same rule; ORACLE-PLAN minus GM-TRUE: associated with ordering rule; these are not causal components. Oracle also has access to learner parameters and unrestricted concept eligibility, so the second contrast does not isolate ordering alone.',pooled='equal-cell means across available selected cells; reduced design has no transfer cells',exceedances=exceed))
    paths=[x.ROOT/n for n in ('CELL_RESULTS.csv','SHARE_RESULTS.csv','FAMILY_SUMMARY.csv','DESCRIPTIVE_SUMMARY.json')]+[run/'bootstrap_plan.npz',run/'bootstrap_draws.npz']
    x.save(run/'ANALYSIS_COMPLETE.json',dict(source_freeze_sha256=x.sha(x.ROOT/'SOURCE_FREEZE.json'),run_complete_sha256=x.sha(run/'RUN_COMPLETE.json'),artifacts={str(p):x.sha(p) for p in paths}))
