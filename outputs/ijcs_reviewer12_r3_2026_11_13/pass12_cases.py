"""Read-only deterministic case extraction. No simulator, fitted model or API is invoked."""
from pathlib import Path
import csv, gzip, hashlib, json, sys

O = Path(__file__).resolve().parent
R = O.parents[1]
ARCHIVE = Path('artifacts/SimulationV2/reviewer12-ext3/f8bf74f7582c4f6c49f379ea36625155c95e3607760560d8d364331622ccc5ed')
GRAPH = R/'final_research/rq2/adjudicated/knowledge_graph_adjudicated.json'
PRED = R/'final_research/rq1/final_run/test_predictions.csv.gz'
DATA = R/'research_plan/assistments/derived/candidate_kt_dataset.csv'

def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def source(p): return {'file': str(p), 'sha256': sha(p)}
def outcome(t, p): return t['policies'][p]['record']['primary']
def difference(t, a, b): return outcome(t,a)-outcome(t,b)
def weak(t): return {c for c,v in t['baseline'].items() if v < .5}
def delta(t): return len(weak(t)^set(t['estimated_weak']))

def extract():
    graph=json.loads(GRAPH.read_bytes())
    edges=[(e['from'],e['to']) for e in graph['edges'] if e['relation']=='prerequisite' and e['hard_constraint']]
    parents={c:sorted(a for a,b in edges if b==c) for c in {x for e in edges for x in e}}
    inputs=[]; pools={}
    for cell in ['V2-001','V2-002','V2-015']:
        pool=[]
        for p in sorted((ARCHIVE/'cells'/cell).glob('g??-r??.json')):
            x=json.loads(p.read_bytes()); inputs.append(source(p))
            assert x['master_seed']==20261118 and x['cell_id']==cell
            assert x['graph_mode']==('NONE' if cell!='V2-015' else 'EXACT')
            for t in x['traces']:
                assert len(weak(t))==t['policies']['G-M']['record']['true_weak_count']
                # All candidates are visited in the exact stipulated tie order.
                pool.append((x['graph_draw_id'],x['replication_id'],t['learner_id'],p,x,t))
        pools[cell]=sorted(pool,key=lambda z:z[:3])
        assert len(pool)==1600
    rules=[
        ('S-a','V2-015','maximum G-M minus B1',lambda t:-difference(t,'G-M','B1')),
        ('S-b','V2-001','minimum G-M minus B1',lambda t:difference(t,'G-M','B1')),
        ('S-c','V2-015','minimum P minus G-M',lambda t:difference(t,'P','G-M')),
        ('S-d','V2-015','maximum P minus G-M',lambda t:-difference(t,'P','G-M')),
        ('S-e','V2-002','maximum GM-TRUE minus G-M',lambda t:-difference(t,'GM-TRUE','G-M')),
        ('S-f','V2-002','exact weak-set match, maximum truly weak count; else minimum symmetric difference',lambda t:(delta(t),-len(weak(t)) if delta(t)==0 else 0)),
    ]
    cases=[]
    for name,cell,rule,key in rules:
        eligible=[z for z in pools[cell] if outcome(z[-1],'G-M') is not None]
        g,r,l,p,x,t=min(eligible,key=lambda z:key(z[-1]))
        policy_names=['B1','G-M'] if name in ('S-a','S-b') else ['G-M','P'] if name in ('S-c','S-d') else ['G-M','GM-TRUE']
        v={'prefixes':{n:t['policies'][n]['actions'][:5] for n in policy_names},'outcomes':{n:outcome(t,n) for n in policy_names}}
        tw=weak(t)
        for n in policy_names:
            pol=t['policies'][n]
            assert abs(sum(pol['final_state'][c]-t['baseline'][c] for c in tw)/len(tw)-outcome(t,n))<1e-12
        v.update(true_weak_labels=sorted(tw),true_weak_count=len(tw),estimated_weak_count=len(t['estimated_weak']),studied_truly_weak={n:[c for c in t['policies'][n]['actions'] if c in tw] for n in policy_names})
        if name in ('S-a','S-d'):
            target='C17' if name=='S-a' else 'C01'
            focused={}
            for n in policy_names:
                pol=t['policies'][n]; pre=t['baseline']
                for i,st in enumerate(pol['steps'],1):
                    if st['studied']==target:
                        ps=parents.get(target,[]) if x['environment']!='A0' else []
                        gain=x['profile']['eta']*t['parameters']['concept_learnability'][target]*t['parameters']['learner_rate']*(sum(pre[a] for a in ps)/len(ps) if ps else 1)**2.5*(1-pre[target])
                        assert abs(st['state'][target]-pre[target]-gain-st['disturbance'][target])<1e-12
                        focused[n]={'step_1_based':i,'true_pre_action':pre[target],'environment_parents_true_pre_action':{a:pre[a] for a in ps},'disturbance':st['disturbance'][target],'deterministic_gain':gain,'final_minus_baseline':{c:pol['final_state'][c]-t['baseline'][c] for c in (['C17','C01'] if name=='S-a' else ['C01'])}}
                    elif name=='S-d':
                        assert st['state']['C01']==pre['C01'],'another action affects C01'
                    pre=st['state']
            v['focused_concept']=target; v['focused_trace']=focused
            if name=='S-d':
                assert not parents.get('C01',[])
                v['deterministic_gain_identical']=focused['G-M']['deterministic_gain']==focused['P']['deterministic_gain']
                assert v['deterministic_gain_identical']
        if name in ('S-a','S-c','S-d'):
            details={}
            for n in policy_names:
                pre=t['baseline']; ds=[]
                for step in t['policies'][n]['steps']:
                    c=step['studied']; ps=parents.get(c,[])
                    ds.append({'concept':c,'estimated_deficit':1-t['mastery'][c], 'parents_true_pre_action':{a:pre[a] for a in ps}})
                    pre=step['state']
                details[n]=ds
            v['action_details']=details
            if name=='S-a':
                # Mean of direct-parent mastery per non-root action, then mean over actions.
                v['mean_parent_readiness']={n:sum(sum(d['parents_true_pre_action'].values())/len(d['parents_true_pre_action']) for d in ds if d['parents_true_pre_action'])/sum(bool(d['parents_true_pre_action']) for d in ds) for n,ds in details.items()}
            else:
                gm=set(t['policies']['G-M']['actions'])
                v['only_P_studied']=[d for d in details['P'] if d['concept'] not in gm]
        if name=='S-b':
            gm=set(t['policies']['G-M']['actions'])
            v['B1_studied_GM_postponed']={c:1-t['mastery'][c] for c in t['policies']['B1']['actions'] if c not in gm}
        if name in ('S-e','S-f'):
            tw=weak(t); ew=set(t['estimated_weak'])
            v.update(truly_weak=len(tw),missed=len(tw-ew),GM_studied_not_truly_weak=len(set(t['policies']['G-M']['actions'])-tw),symmetric_difference=len(tw^ew),GM_TRUE_minus_GM=difference(t,'GM-TRUE','G-M'))
        cases.append({'case':name,'rule':rule,'cell':cell,'learner_key':{'graph':g,'replication':r,'learner_index':l},'source':source(p),'environment':x['environment'],'budget':x['budget'],'values':v})
    # Prediction keys are joined to the frozen derived data; no identifiers are printed.
    with gzip.open(PRED,'rt',encoding='utf-8') as f: pred=list(csv.DictReader(f))
    with DATA.open(encoding='utf-8-sig',newline='') as f: data={(z['student_id'],z['skill_id'],z['interaction_order']):z for z in csv.DictReader(f) if z['learner_split']=='test'}
    assert len(pred)==47921
    panel_files=[R/'final_research/rq1_llm_baseline/heldout_balanced_5000'/f'{n}_predictions.csv' for n in ('claude-sonnet-4-6','gemini-3.7-flash')]
    for label,response in [('P-a','1'),('P-b','0')]:
        eligible=[z for z in pred if z['actual']==response and int(data[z['student_id'],z['skill_id'],z['interaction_order']]['prior_opportunities'])>=5]
        # Stable secondary order for the previously unspecified prediction ties.
        eligible.sort(key=lambda z:(int(z['student_id']),int(z['skill_id']),int(z['interaction_order'])))
        z=max(eligible,key=lambda z:float(z['bkt_probability'])); key=(z['student_id'],z['skill_id'],z['interaction_order']); d=data[key]
        v={'learner_alias':'held-out learner '+('A' if label=='P-a' else 'B'),'skill_label':d['skill_name'],'earlier_attempts':int(d['prior_opportunities']),'earlier_correct':int(d['prior_successes']),'predicted_probability':float(z['bkt_probability']),'observed_response':int(z['actual'])}
        # Keep only one-way hashed key in the audit too; original key is used solely in memory.
        case={'case':label,'rule':'highest BKT probability among '+('correct' if response=='1' else 'incorrect')+' held-out responses with at least five earlier learner-skill attempts; ties numeric learner, skill, interaction order','cell':'RQ1 held-out test','learner_key_sha256':hashlib.sha256('|'.join(key).encode()).hexdigest(),'source':source(PRED),'history_source':source(DATA),'values':v}
        if label=='P-b':
            paired=[]
            for pp in panel_files:
                with pp.open(encoding='utf-8-sig',newline='') as f:
                    for row in csv.DictReader(f):
                        if (row.get('local_learner_id'),row.get('target_skill_id'),row.get('canonical_target_index'))==key:
                            assert int(row['actual'])==v['observed_response']
                            assert abs(float(row['frozen_bkt_probability'])-v['predicted_probability'])<1e-12
                            paired.append({'source':source(pp),'model':pp.stem.removesuffix('_predictions'),'predicted_probability':float(row['probability_correct'])})
            case['paired_language_model_rows']=paired
        cases.append(case)
    return {'schema':'pass12-read-only-cases-v1','seeds':[20261118,20261119],'tie_rule':'lowest graph, replication, learner index','parent_readiness_definition':'mean of direct-parent pre-action mastery within each studied non-root concept, then mean across such concepts; steps store POST-action state, so pre-action is baseline or preceding step state','true_weak_definition':'baseline true mastery < 0.5; mastery field is fixed BKT estimate','graph_source':source(GRAPH),'candidate_archives':inputs,'prediction_panel_sources':[source(p) for p in panel_files],'cases':cases}

def main():
    result=extract(); path=O/'PASS12_CASES.json'
    if '--verify' in sys.argv:
        assert json.loads(path.read_text(encoding='utf-8'))==result,'case extraction differs'
        print('pass12_cases.py PASS: six simulation cases and two predictive cases recomputed from read-only archives.')
    else:
        path.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
        print('Saved PASS12_CASES.json; no learner identifiers printed.')
if __name__=='__main__': main()
