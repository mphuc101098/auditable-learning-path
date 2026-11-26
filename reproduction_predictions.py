"""Private reconstruction adapters; never exports ASSISTments rows."""
import ast, hashlib, json
from pathlib import Path
import numpy as np
import pandas as pd

def functions(path,names,ns):
    tree=ast.parse(path.read_text(encoding='utf-8-sig'))
    exec(compile(ast.Module(body=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in names],type_ignores=[]),str(path),'exec'),ns)
    return ns

def joined(m,entry):
    path=m.ROOT/'public_predictions'/entry['file']
    assert m.sha(path)==entry['output_sha256'], 'Published probability file hash mismatch: '+entry['file']
    prob=pd.read_csv(path,float_precision="round_trip")
    assert prob.row.tolist()==list(range(len(prob))), 'Noncanonical row order: '+entry['file']
    dataset=m.ROOT/'research_plan/assistments/derived/candidate_kt_dataset.csv'
    assert m.sha(dataset)=='0f5314ef183a7fe480f9d6f577c6a1261c48f7215827ba6388b2b0fcdb944502', 'Derived dataset hash mismatch'
    data=pd.read_csv(dataset)
    if 'local_learner_id' in entry['key_columns_for_fingerprint']:
        from research_plan.final_experiments import rq1_llm_balanced_subset as b
        from research_plan.final_experiments import rq1_llm_heldout_balanced as h
        test=data[data.learner_split.eq('test')]
        subset=b.balanced_round_robin(b.audit_eligibility(test))
        subset=subset.rename(columns={'student_id':'local_learner_id','skill_id':'target_skill_id','event_sequence_index':'target_event_sequence'})
        # The frozen case builder is reused with its regenerated structural subset.
        with m.patched(h,verify_subset=lambda root:subset):
            cases=pd.DataFrame(h.build_cases(m.ROOT))
        keys=cases
        actual=test.set_index(['student_id','interaction_order']).correct
        keys['actual']=[actual.loc[(r.local_learner_id,r.canonical_target_index)] for r in keys.itertuples()]
    else:
        if 'revision_splits' in entry['file']:
            seed=entry['file'].split('/splits/')[1].split('/')[0].rsplit('_',1)[1]
            ns=functions(m.ROOT/m.SPLIT/'make_splits.py',{'assign'},{'np':np,'frame':data})
            regenerated=ns['assign'](int(seed))
            assignment=m.read(m.ROOT/m.SPLIT/'split_assignments.json')[seed]
            assert regenerated==assignment['learner_ids'], 'Regenerated learner split differs'
            ids=regenerated['test']
            data=data[data.student_id.isin(ids)]
        else:
            data=data[data.learner_split.eq('test')]
        # Extract only the repository's load function: importing run_dkt trains a model.
        source=ast.parse((m.ROOT/m.DEEP/'run_dkt.py').read_text(encoding='utf-8-sig'))
        load=next(n for n in source.body if isinstance(n,ast.FunctionDef) and n.name=='load')
        text=ast.unparse(load)
        if 'revision_splits' in entry['file']:
            text=text.replace('c.learner_split == split', 'c.student_id.map(ASSIGN) == split')
            text=text.replace('assert (len(f), f.student_id.nunique()) == expected[split]', 'assert f.student_id.nunique() == expected[split][1]')
            text=text.replace("manifest = json.loads((R / 'final_research/rq1/split_manifest.json').read_text())", 'manifest = SPLITMAN')
        ns=dict(pd=pd,json=json,DATA=dataset,R=m.ROOT,sha=m.sha,SPLITMAN=assignment if 'revision_splits' in entry['file'] else None,ASSIGN={u:k for k,v in regenerated.items() for u in v} if 'revision_splits' in entry['file'] else None)
        exec(compile(text,'<repository test loader, original split adapter>','exec'),ns)
        keys=ns['load']('test')
        keys['actual']=keys.correct
    cols=entry['key_columns_for_fingerprint']
    digest=hashlib.sha256('\n'.join(','.join(str(v) for v in row) for row in keys[cols].itertuples(index=False,name=None)).encode()).hexdigest()
    assert digest==entry['key_sha256'], 'Key fingerprint mismatch: '+entry['file']+' regenerated='+digest+' expected='+entry['key_sha256']
    assert len(keys)==len(prob)==entry['rows']
    result=prob.drop(columns='row').copy()
    for col in cols+['correct','actual','history_length']:
        if col in keys: result[col]=keys[col].to_numpy()
    target=m.OUT/'joined'/entry['source'];target.parent.mkdir(parents=True,exist_ok=True)
    result.to_csv(target,index=False)
    return result

def run(m,stage,c):
    entries=m.read(m.ROOT/'public_predictions/MANIFEST.json')['files']
    prefix={'6-deep':m.DEEP,'S5':m.SPLIT,'7-llm':'final_research/rq1_llm_baseline/','16':''}[stage]
    chosen=[e for e in entries if e['file'].startswith(prefix)]
    if stage=='16':
        chosen=[e for e in entries if e['file'].startswith('final_research/rq1/') or 'rq1_llm_baseline' in e['file']]
    for e in chosen: joined(m,e)
    evidence=dict(fingerprints_verified=[e['file'] for e in chosen],tolerance=1e-9)
    if stage=='6-deep':
        status,detail=m.legacy_saved_metrics(stage,c)
        from research_plan.final_experiments.rq1_methods import binary_metrics
        base=pd.read_csv(m.OUT/'joined'/m.DEEP/'test_predictions.csv.gz')
        ns=functions(m.ROOT/m.DEEP/'finalize_gpu_2.py',{'m','scopes'},{'np':np,'roc_auc_score':__import__('sklearn.metrics',fromlist=['roc_auc_score']).roc_auc_score})
        c.walk(ns['scopes'](base,'bkt'),m.read(m.REF/m.DEEP/'RESULTS.json')['models']['BKT'],'BKT published probability metrics',1e-9)
        old=m.read(m.REF/m.DEEP/'RESULTS_SEEDS.json')
        for r in old['runs']:
            if 'metrics' in r:
                e=next(e for e in chosen if '/seeds/'+r['model']+'_'+str(r['seed'])+'/' in e['file'])
                f=pd.read_csv(m.OUT/'joined'/e['source'])
                from research_plan.final_experiments.rq1_methods import binary_metrics
                c.walk(binary_metrics(f.correct.to_numpy(),f[r['model']].to_numpy()),r['metrics'],e['file'],1e-9)
        # Reuse original seed summary and contrast code with regenerated run metrics.
        runs=[]
        for r in old['runs']:
            r=dict(r)
            if 'metrics' in r:
                path=m.OUT/'joined'/m.DEEP/'seeds'/f"{r['model']}_{r['seed']}"/(r['model']+'_test_predictions.csv.gz')
                f=pd.read_csv(path);r['metrics']=binary_metrics(f.correct.to_numpy(),f[r['model']].to_numpy())
            runs.append(r)
        bkt=binary_metrics(base.correct.to_numpy(),base.bkt.to_numpy())
        src=(m.ROOT/m.DEEP/'finalize_seeds.py').read_text(encoding='utf-8-sig')
        src=src[src.index('summary={}'):src.index("old=read(O/'RESULTS_GPU_2.json')")]
        ns=dict(np=np,runs=runs,bkt=bkt,metrics=['auc','log_loss','brier','rmse','accuracy']);exec(compile(src,'<original seed aggregation>','exec'),ns)
        for actual,key in [('summary','summary'),('diffs','differences'),('rules','descriptive_rules')]:c.walk(ns[actual],old[key],key,1e-9)
        c.walk(bkt,old['bkt'],'seed reference BKT',1e-9)
        return status,{**evidence,**detail}
    if stage=='S5':
        # Execute original final assembly with private output/storage bindings only.
        dest=m.OUT/'joined'/m.SPLIT
        for path in list((m.ROOT/m.SPLIT).rglob('*.json')) + [m.ROOT/m.SPLIT/'PREREG_SPLITS.md']:
            rel=path.relative_to(m.ROOT/m.SPLIT)
            if str(rel).startswith('reproduction'): continue
            target=dest/rel;target.parent.mkdir(parents=True,exist_ok=True)
            if not target.exists(): target.write_bytes(path.read_bytes())
        src=(m.ROOT/m.SPLIT/'finalize_splits.py').read_text()
        src=src.replace('R = Path(__file__).resolve().parents[2]', 'R = Path('+repr(str(m.ROOT))+')').replace('O = Path(__file__).resolve().parent','O = Path('+repr(str(dest))+')')
        src=src.replace("pd.read_csv(folder / f'{model}_test_predictions.csv.gz')","pd.read_csv(folder / f'{model}_test_predictions.csv.gz', float_precision='round_trip')")
        src=src.replace("O.parent / 'revision_dkt_2026_11_16/RESULTS_GPU_2.json'", "R / 'research_audit/revision_dkt_2026_11_16/RESULTS_GPU_2.json'")
        a=src.index("        status = read(folder / 'run_status.json')")
        b=src.index('        run = dict(',a)
        src=src[:a]+"        status = dict(status='completed', attempts=[], test_evaluations=0) # storage adapter: panel availability, not a training claim\n"+src[b:]
        a=src.index("        if model != 'classical' and status['status'] == 'completed':")
        b=src.index('        runs.append(run)',a);src=src[:a]+src[b:]
        exec(compile(src,'<original split assembly, private paths>','exec'),{'__file__':str(m.ROOT/m.SPLIT/'finalize_splits.py')})
        fields=['splits','summary_over_new_splits','rule_counts','required_counts','split_stable']
        actual=m.read(dest/'RESULTS_SPLITS.json');expected=m.read(m.REF/m.SPLIT/'RESULTS_SPLITS.json')
        c.walk({k:actual[k] for k in fields},{k:expected[k] for k in fields},'RESULTS_SPLITS scientific metrics',1e-9)
        evidence['compared_fields']=fields
        evidence['excluded_metadata']='Training runtime/status/selection are historical; not retrained. Frozen-split reference metrics are compared in stage 6.'
        return None,evidence
    if stage=='7-llm':
        from research_plan.final_experiments import rq1_llm_heldout_balanced as h
        for provider,prefix in [('claude','BKT_CLAUDE'),('gemini','BKT_GEMINI')]:
            e=next(e for e in chosen if provider in e['file']);f=pd.read_csv(m.OUT/'joined'/e['source'])
            f=f[f.category.eq('VALID_PROBABILITY')].rename(columns={'local_learner_id':'student_id','frozen_bkt_probability':'bkt_probability','probability_correct':'llm_probability'})
            folder='final_research/rq1_llm_baseline/heldout_balanced_5000/'
            name=m.csvrows(m.REF/folder/(prefix+'_PAIRED_RESULTS.csv'))[0]['model']
            metrics,boots=h.paired_analysis(f,model_name=name,replicates=1000,seed=20260818,adjust_holm=provider=='claude')
            for table,suffix in [(metrics,'PAIRED_RESULTS'),(boots,'BOOTSTRAP_RESULTS')]:
                out=m.OUT/'7-llm'/(prefix+'_'+suffix+'.csv');out.parent.mkdir(parents=True,exist_ok=True);table.to_csv(out,index=False)
                c.walk(m.csvrows(out),m.csvrows(m.REF/folder/out.name),out.name,1e-9)
        rec=next((e for e in chosen if e['source'].endswith('GEMINI_EVENTUAL_AVAILABLE_PREDICTIONS_FINAL.csv')),None)
        if rec is None:
            return 'INCOMPLETE',{**evidence,'missing_probability_export':'final_research/rq1_llm_baseline/gemini_transport_recovery/GEMINI_EVENTUAL_AVAILABLE_PREDICTIONS_FINAL.csv','reason':'No recovery probability export in MANIFEST.'}
        # Final Gemini row of Table 7: original panel keys joined with the eventual (recovered) probabilities,
        # assembled as in legacy_saved_metrics and the original recovery analysis.
        gp=pd.read_csv(m.OUT/'joined'/next(e for e in chosen if 'gemini-3.7-flash_predictions' in e['file'])['source'])
        ep=pd.read_csv(m.OUT/'joined'/rec['source'])
        f=gp.drop(columns='probability_correct').merge(ep[['case_id','probability']].rename(columns={'probability':'probability_correct'}),
                                                     on='case_id',validate='one_to_one').dropna(subset=['probability_correct'])
        f=f.rename(columns={'local_learner_id':'student_id','frozen_bkt_probability':'bkt_probability','probability_correct':'llm_probability'})
        # The public repository records the recovery result only in the paper-ready Table 7 source.
        table_rel='final_research/rq1_llm_baseline/paper_ready_step12n/RQ1_LLM_FINAL_PREDICTIVE_TABLE.csv'
        recorded={r['metric']:r for r in m.csvrows(m.REF/table_rel) if r['analysis_status']=='SUPPLEMENTARY_POST_HOC_RECOVERY'}
        metrics,boots=h.paired_analysis(f,model_name='gemini-3.7-flash',replicates=1000,seed=20260818,adjust_holm=False)
        for table,suffix in [(metrics,'PAIRED_RESULTS_FINAL'),(boots,'BOOTSTRAP_RESULTS_FINAL')]:
            table.to_csv(m.OUT/'7-llm'/('BKT_GEMINI_RECOVERY_'+suffix+'.csv'),index=False)
        got={}
        for r in metrics.to_dict('records'):
            got.setdefault(r['metric'],{}).update(paired_n=r['paired_n'],paired_learners=r['paired_learners'],bkt=r['bkt'],llm=r['llm'])
        for r in boots.to_dict('records'):
            got[r['metric']].update(ci_low=r['ci_low'],ci_high=r['ci_high'],raw_p_source=r['raw_p'])
        want={k:{f:float(recorded[k][f]) for f in got[k]} for k in got}
        c.walk({k:{f:float(v) for f,v in d.items()} for k,d in got.items()},want,table_rel+' [recovery rows]',1e-9)
        return None,{**evidence,'recovery_rows':int(len(f))}
    raw=m.OUT/'14+15+S4/raw'
    if not (raw/'RUN_COMPLETE.json').exists():
        return 'NOT_RUN_DEPENDENCY',{**evidence,'dependency':'11+S9+S4 full regenerated checkpoints required before table 12'}
    p=m.module('outputs/ijcs_reviewer12_r3_2026_11_13','pass12_cases')
    # Relocate every source path; ignore only historical byte receipts and path strings.
    with m.patched(p,ARCHIVE=raw,PRED=m.OUT/'joined/final_research/rq1/final_run/test_predictions.csv.gz',R=m.OUT/'joined'):
        # R is used for LLM panel paths only; graph/data retain their explicit bindings.
        value=p.extract()
    def scientific(v):
        if isinstance(v,dict):return {k:scientific(x) for k,x in v.items() if k not in ('source','history_source','graph_source','candidate_archives','prediction_panel_sources')}
        if isinstance(v,list):return [scientific(x) for x in v]
        return v
    m.save(m.OUT/'16/PASS12_CASES.json',value)
    evidence['case_comparison']='Every scientific field and tie rule; exact simulation values, probability cells at 1e-9. Historical source paths and SHA receipts excluded because regenerated bytes and locations differ.'
    expected=m.read(m.REF/'outputs/ijcs_reviewer12_r3_2026_11_13/PASS12_CASES.json')
    def separate(v,path='',probabilities=None):
        if isinstance(v,dict):
            result={}
            for key,item in v.items():
                if key=='predicted_probability':probabilities[path+'.'+key]=item
                else:result[key]=separate(item,path+'.'+key,probabilities)
            return result
        if isinstance(v,list):return [separate(item,path+f'[{i}]',probabilities) for i,item in enumerate(v)]
        return v
    ap={};bp={}
    actual_cells=separate(scientific(value),probabilities=ap)
    expected_cells=separate(scientific(expected),probabilities=bp)
    c.walk(actual_cells,expected_cells,'learner-case scientific cells')
    c.walk(ap,bp,'learner-case probability cells',1e-9)
    return None,evidence
