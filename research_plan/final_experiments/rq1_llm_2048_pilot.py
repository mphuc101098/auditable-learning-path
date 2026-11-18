"""Step 12L-W: one clean validation pilot, sole decoding change 512 -> 2048."""
import argparse
import copy
import json
import time
from pathlib import Path
from research_plan.final_experiments import rq1_llm_37_pilot as previous

core=previous.core
old=previous.old
parent=previous.parent
MODEL=previous.MODEL
OUTPUT=Path('final_research/rq1_llm_baseline/pilot_validation_2048')
REQUEST=Path('artifacts/local')
FREEZE_JSON='DIRECT_LLM_2048_TECHNICAL_FREEZE.json'
TECHNICAL=old.TECHNICAL
EXHAUSTED='OUTPUT_EXHAUSTED_NO_TEXT'
INVALID='SUCCESS_SCHEMA_INVALID'
VALID='VALID_PROBABILITY'
STOP_CATEGORIES=(*TECHNICAL,EXHAUSTED)
CATEGORIES=(*STOP_CATEGORIES,INVALID,VALID)


def configuration(root):
    config,key,base=previous.configuration(root)
    config['max_output_tokens']=2048
    return config,key,base


def classify(result):
    result=copy.deepcopy(result)
    raw=result.get('raw_response') or {}
    status=result.get('http_status') or 0
    if result.get('technical_detail'):
        result.update(category='PROVIDER_TRANSPORT_ERROR',probability=None)
        return result
    parsed=old.classify(raw,status)
    if not raw:
        parsed['category']=old.technical_category(result.get('sdk_error') or '',status) or 'PROVIDER_TRANSPORT_ERROR'
    result.update(parsed)
    if status<200 or status>=300 or raw.get('error') or parsed['category'] in ('CREDENTIAL_ERROR','MODEL_UNAVAILABLE','RATE_LIMIT_ERROR'):
        return result
    text=parsed.get('text','')
    if old.technical_category(text,status):
        return result
    if parsed.get('model_version')!=MODEL or parsed.get('finish_reason') in ('SAFETY','RECITATION','BLOCKLIST','PROHIBITED_CONTENT'):
        result.update(category='PROVIDER_TRANSPORT_ERROR',probability=None)
        return result
    try:
        probability=core.parse_probability(text)
    except core.PilotError:
        category=EXHAUSTED if parsed.get('finish_reason')=='MAX_TOKENS' else INVALID if text.strip() else 'PROVIDER_TRANSPORT_ERROR'
        result.update(category=category,probability=None)
    else:
        result.update(category=VALID,probability=probability)
    return result


def verify(root,directory):
    previous.verify(root,root/previous.OUTPUT)
    old.verify(root,directory)
    protocol=core.read_json(directory/FREEZE_JSON)
    core.validate_protocol(protocol)
    prior=core.read_json(root/previous.OUTPUT/'DIRECT_LLM_TECHNICAL_REVISION_FREEZE.json')
    expected=copy.deepcopy(prior['config']); expected['max_output_tokens']=2048
    if protocol['config']!=expected:
        raise core.PilotError('UNAUTHORIZED_CONFIG_CHANGE')
    for key in ('system_prompt','user_prompt_template','repair_instruction','output_schema','history_serialization','history_selection','timeout_seconds'):
        if protocol[key]!=prior[key]:
            raise core.PilotError('UNAUTHORIZED_TASK_CHANGE')


def prepare(root,output=None):
    previous.verify(root,root/previous.OUTPUT)
    frame,sample,_=old.load_frozen_inputs(root)
    config,_,_=configuration(root)
    directory=Path(output) if output else root/OUTPUT
    if (directory/'PILOT_BINDINGS.json').exists():
        verify(root,directory)
        return directory
    if directory.exists() and any(directory.iterdir()):
        raise core.PilotError('EXISTING_UNBOUND_2048_DIRECTORY')
    prior_dir=root/previous.OUTPUT
    prior=core.read_json(prior_dir/'DIRECT_LLM_TECHNICAL_REVISION_FREEZE.json')
    state=core.read_json(prior_dir/'PILOT_EXECUTION_MANIFEST.json')
    if state['targets_attempted']!=3 or state['valid_targets']!=2 or state['post_execution_diagnostic']['observed_stop']!=EXHAUSTED:
        raise core.PilotError('PRIOR_PARTIAL_EVIDENCE_CHANGED')
    protocol=copy.deepcopy(prior)
    protocol.pop('protocol_sha256')
    protocol.update(version='rq1-direct-llm-2048-validation-7.0.0',created_at=core.now(),config=config,
        parent_protocol_sha256=prior['protocol_sha256'],
        technical_change={'max_output_tokens':{'from':512,'to':2048}},
        user_authorization='Step 12L-W uploaded human request; clean 100-target validation only',
        request_sha256=core.file_sha(REQUEST),
        prior_validation_exposure='v2=2, v4=2, v5=1, v6=3 calls; no historical outputs enter this pilot metrics',
        error_categories=list(CATEGORIES),output_exhaustion_policy='MAX_TOKENS without usable strict probability: STOP, no schema retry or budget increase',
        invalid_policy='Stop if final schema-invalid targets / completed visible-model targets > 0.10, excluding provider failures and exhaustion',
        thinking_configuration_change=False,clean_rerun=True,prior_outputs_mixed=False,
        scale_projection={'interactions':47921,'purpose':'planning only; no TEST data loading or execution'})
    protocol['protocol_sha256']=core.digest(protocol)
    expected=copy.deepcopy(prior['config']); expected['max_output_tokens']=2048
    if config!=expected:
        raise core.PilotError('ONLY_OUTPUT_BUDGET_CHANGE_ALLOWED')
    allowed=[]
    for row in sample['rows']:
        payload=core.target_payload(frame,row)
        hashes={}
        for retry,label in ((False,'initial'),(True,'repair')):
            old_body=core.make_request_body(prior,payload,retry)
            old_body['generationConfig']['maxOutputTokens']=2048
            body=core.make_request_body(protocol,payload,retry)
            if body!=old_body:
                raise core.PilotError('OUTBOUND_CHANGE_EXCEEDS_OUTPUT_BUDGET')
            hashes[label]=core.digest(body)
        allowed.append(dict(target_interaction_id=row['target_interaction_id'],**hashes))
    directory.mkdir(parents=True,exist_ok=True)
    for name in ('PILOT_SAMPLE_FREEZE.json','PILOT_SAMPLE_FREEZE.csv','MODEL_INPUTS.jsonl'):
        (directory/name).write_bytes((prior_dir/name).read_bytes())
    (directory/'HUMAN_REQUEST.md').write_bytes(REQUEST.read_bytes())
    core.freeze_json(directory/FREEZE_JSON,protocol)
    (directory/'DIRECT_LLM_2048_TECHNICAL_FREEZE.md').write_text(
        '# Step 12L-W Technical Freeze\n\nOnly decoding change: max_output_tokens 512 -> 2048.\nNo thinking configuration change. Validation only; never TEST.\n\n```json\n'+json.dumps(protocol,indent=2)+'\n```\n',encoding='utf-8')
    core.freeze_json(directory/'PRIOR_PARTIAL_RUN_RETIREMENT.json',dict(status='PARTIAL_TECHNICAL_RUN',
        RETIRED_AS_CONFIRMATORY_PILOT=True,REASON=EXHAUSTED,prior_directory=previous.OUTPUT.as_posix(),
        prior_files_sha256=parent.snapshot(prior_dir),prior_valid_probabilities=2,prior_calls=3,
        prior_outputs_used_in_new_metrics=False,record_location='new directory only; previous bytes unchanged'))
    core.freeze_json(directory/'OUTBOUND_REQUEST_ALLOWLIST.json',allowed)
    core.freeze_json(directory/'HUMAN_EXPORT_AUTHORIZATION.json',dict(status='APPROVED',scope='STEP12LW_2048_VALIDATION_ONLY',
        request_sha256=core.file_sha(REQUEST),requested_model=MODEL,provider_hostname=config['provider_hostname'],
        max_targets=100,max_learners=10,max_calls_per_target=2,max_output_tokens=2048,
        full_test_authorized=False,sample_rows_sha256=old.SAMPLE_SHA,
        allowed=['relative order','opaque skill_id','strictly historical binary outcomes','target_skill_id'],
        forbidden=['learner_id','PII','target/future outcomes','question/options/keys','BKT/PFA/prior','Graph','WebDev']))
    (directory/'LLM_HISTORY_LEAKAGE_AUDIT.md').write_text(
        '# Step 12L-W Leakage Audit\n\nPASS_OFFLINE before first call.\n\n'
        'Same 100 targets / 10 validation learners / seed 20260903; no resampling.\n'
        'Frozen validation membership and payload SHA checks passed. No TEST rows loaded for inference.\n'
        'All 200 initial/repair bodies differ from the prior run only in maxOutputTokens=2048.\n'
        'Same strict history-before-target selection; same-event co-tag and future outcomes excluded.\n'
        'Only relative order, opaque skill IDs, strictly historical outcomes and target skill enter payloads.\n'
        'No learner IDs, PII, questions/options/keys, BKT/PFA/prior predictions, Graph or WebDev in requests.\n'
        'Original TEST assets are hashed for preservation, not sent or evaluated.\n'
        'BKT validation probabilities reused from saved frozen inference. Old LLM outputs never imported.\n\n'+parent.FAIRNESS+'\n',encoding='utf-8')
    files=[Path('research_plan/final_experiments')/n for n in ('rq1_llm_2048_pilot.py','rq1_llm_2048_report.py',
        'test_rq1_llm_2048_pilot.py','test_rq1_llm_2048_bridge.mjs','rq1_llm_37_pilot.py','rq1_llm_37_bridge.mjs')]
    history=(*old.HISTORY,old.OUTPUT,previous.previous.OUTPUT,previous.OUTPUT)
    core.freeze_json(directory/'PILOT_BINDINGS.json',dict(created_at=core.now(),files=parent.snapshot(directory),
        implementation_sha256={p.as_posix():core.file_sha(root/p) for p in files},
        historical_files={p.as_posix():parent.snapshot(root/p) for p in history}))
    verify(root,directory)
    return directory


def run_pilot(directory,frame,sample,protocol,membership,call):
    core.validate_protocol(protocol)
    parent.assert_validation_only(frame,sample,membership)
    if not sample:
        raise core.PilotError('EMPTY_PILOT_REJECTED')
    payloads=[core.target_payload(frame,row) for row in sample]
    state=dict(status='RUNNING',reason=None,started_at=core.now(),first_call_at=None,finished_at=None,
        total_targets=len(sample),targets_attempted=0,total_api_calls=0,completed_model_targets=0,
        visible_model_responses=0,schema_invalid_outputs=0,schema_retries=0,final_schema_invalid_targets=0,
        valid_targets=0,error_counts={c:0 for c in STOP_CATEGORIES},rows=[],usage=[],pending_call=None,
        preflight_status='NOT_RUN',sample_rows_sha256=core.digest(sample),protocol_sha256=protocol['protocol_sha256'],
        full_test_exposure=dict(learners=0,interactions=0),full_test_authorized=False,prior_512_outputs_mixed=False)
    marker=directory/'PILOT_EXECUTION_MANIFEST.json'
    core.freeze_json(marker,state)
    for index,(selected,payload) in enumerate(zip(sample,payloads)):
        row=dict(selected,llm_probability=None,category=None,schema_retry_count=0)
        state['targets_attempted']+=1
        for retry in range(2):
            body=core.make_request_body(protocol,payload,bool(retry))
            stamp=core.now()
            record=dict(call_id=f'2048-validation-{index+1:03d}-{retry}',sample_index=index,
                started_at=stamp,request_sha256=core.digest(body),schema_retry=bool(retry))
            state['first_call_at']=state['first_call_at'] or stamp
            state['total_api_calls']+=1
            state['schema_retries']+=int(bool(retry))
            row['schema_retry_count']=retry
            state['pending_call']=record
            core.write_json(marker,state)
            core.append_jsonl(directory/'CALL_ATTEMPTS.jsonl',record)
            start=time.perf_counter()
            try:
                result=call(body)
            except Exception:
                result=dict(category='PROVIDER_TRANSPORT_ERROR',text='',probability=None,outcome_uncertain=True,
                    technical_detail='UNEXPECTED_CALL_FAILURE',latency_ms=round((time.perf_counter()-start)*1000,3),network_requests=None)
            category=result.get('category')
            if category not in CATEGORIES:
                raise core.PilotError('UNCLASSIFIED_RESPONSE_STOP')
            core.append_jsonl(directory/'direct_llm_validation_raw_outputs.jsonl',dict(**record,received_at=core.now(),response=result))
            usage={k:result.get(k) for k in ('input_tokens','output_tokens','thought_tokens','total_tokens','latency_ms','finish_reason','model_version','network_requests')}
            usage.update(call_id=record['call_id'],sample_index=index,category=category,schema_retry=bool(retry))
            state['usage'].append(usage)
            state['pending_call']=record if result.get('outcome_uncertain') else None
            row['category']=category
            if category in STOP_CATEGORIES:
                state['error_counts'][category]+=1
                state.update(status='PARTIAL' if state['completed_model_targets'] else 'BLOCKED',reason=category)
                break
            state['visible_model_responses']+=1
            if category==VALID:
                row['llm_probability']=core.parse_probability(result['text'])
                break
            state['schema_invalid_outputs']+=1
        state['rows'].append(row)
        if row['category'] not in STOP_CATEGORIES:
            state['completed_model_targets']+=1
            state['valid_targets']+=int(row['llm_probability'] is not None)
            state['final_schema_invalid_targets']+=int(row['llm_probability'] is None)
            if state['final_schema_invalid_targets']/state['completed_model_targets']>.10:
                state.update(status='PARTIAL',reason='FINAL_SCHEMA_INVALID_RATE_EXCEEDS_10_PERCENT')
        if index==0:
            state['preflight_status']='PASS' if row['llm_probability'] is not None else 'FAILED'
        core.write_json(marker,state)
        print(f"validation 2048 target {index+1}/{len(sample)}; category={row['category']}; calls={state['total_api_calls']}",flush=True)
        if state['reason']:
            break
    else:
        state['status']='PASS'
    state['finished_at']=core.now()
    core.write_json(marker,state)
    return state


def execute(root,directory,call=None):
    verify(root,directory)
    frame,sample,membership=old.load_frozen_inputs(root)
    protocol=core.read_json(directory/FREEZE_JSON)
    config,_,base=configuration(root)
    if protocol['config']!=config:
        raise core.PilotError('FROZEN_CONFIG_CHANGED')
    auth=core.read_json(directory/'HUMAN_EXPORT_AUTHORIZATION.json')
    if auth['status']!='APPROVED' or auth['scope']!='STEP12LW_2048_VALIDATION_ONLY' or auth['full_test_authorized']:
        raise core.PilotError('HUMAN_AUTHORIZATION_INVALID')
    allowed=core.read_json(directory/'OUTBOUND_REQUEST_ALLOWLIST.json')
    position=0
    def checked(body):
        nonlocal position
        sha=core.digest(body)
        if position>=len(allowed) or sha not in (allowed[position]['initial'],allowed[position]['repair']):
            raise core.PilotError('OUTBOUND_VALIDATION_HASH_REJECTED')
        result=call(body) if call else classify(previous.provider_call(root,body,config,base))
        if result['category']==VALID or sha==allowed[position]['repair']:
            position+=1
        return result
    return run_pilot(directory,frame,sample['rows'],protocol,membership,checked)


def main():
    from research_plan.final_experiments.rq1_llm_2048_report import write_reports
    parser=argparse.ArgumentParser()
    parser.add_argument('mode',choices=['prepare','execute','report'])
    args=parser.parse_args()
    root=Path(__file__).resolve().parents[2]
    try:
        directory=prepare(root) if args.mode!='report' else root/OUTPUT
        if args.mode=='prepare':
            print(core.canonical(dict(status='PREPARED_NO_CALLS',model=MODEL,max_output_tokens=2048,sample_sha=old.SAMPLE_SHA)))
            return 0
        if args.mode=='execute':
            execute(root,directory)
        write_reports(root,directory)
        state=core.read_json(directory/'PILOT_EXECUTION_MANIFEST.json')
        print(core.canonical({k:state[k] for k in ('status','reason','targets_attempted','valid_targets','total_api_calls','full_test_exposure')}))
        return 0 if state['status']=='PASS' else 2
    except core.PilotError as exc:
        print(core.canonical(dict(status='BLOCKED',reason=str(exc))))
        return 2


if __name__=='__main__':
    raise SystemExit(main())
