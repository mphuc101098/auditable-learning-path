"""Step 12L-V: isolated ENV-bound validation pilot; no fitting or held-out inference."""
from __future__ import annotations

import argparse
import copy
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import pandas as pd

from research_plan.final_experiments import rq1_llm_pilot as core
from research_plan.final_experiments import rq1_llm_validation_pilot as parent

OUTPUT = Path('final_research/rq1_llm_baseline/pilot_validation_v4_existing_env')
REQUEST = Path('artifacts/local')
SAMPLE_SHA = '5332acf96d301587bb424162c8c8f13372b3303d8b12a414ff18c2b3116c048d'
TECHNICAL = ('CREDENTIAL_ERROR','PROVIDER_TRANSPORT_ERROR','MODEL_UNAVAILABLE','RATE_LIMIT_ERROR')
INVALID = 'SUCCESSFUL_MODEL_RESPONSE_BUT_SCHEMA_INVALID'
VALID = 'VALID_MODEL_PROBABILITY'
HISTORY = (parent.OLD, parent.OUTPUT, Path('final_research/rq1_llm_baseline/pilot_validation_v3_official'))


def read_configuration(environment):
    dedicated = any(environment.get(k) for k in ('RQ1_LLM_BASE_URL','RQ1_LLM_API_KEY','RQ1_LLM_MODEL'))
    names = (['RQ1_LLM_BASE_URL','RQ1_LLM_API_KEY','RQ1_LLM_MODEL'] if dedicated else
             ['GEMINI_BASE_URL','GEMINI_API_KEY' if environment.get('GEMINI_API_KEY') else 'GOOGLE_API_KEY','GEMINI_MODEL'])
    # An implicit provider default would violate the ENV-endpoint-only authorization.
    if not environment.get(names[0], '').strip():
        raise core.PilotError('ENV_ENDPOINT_MISSING')
    config,key,base = core.configuration(environment)
    config['configuration_variables'] = names
    return config,key,base


def revise_protocol(previous, config):
    core.validate_protocol(previous)
    protocol = copy.deepcopy(previous)
    protocol.pop('protocol_sha256')
    protocol.update(version='rq1-direct-llm-env-validation-4.0.0',created_at=core.now(),
        config=config,source_split='validation',parent_protocol_sha256=previous['protocol_sha256'],
        sample_rows_sha256=SAMPLE_SHA,
        provider_provenance='Experimental inference endpoint; no unverified hosting/provenance claim',
        provider_error_policy='A/B/C/. stop immediately, no transport or schema retry; no endpoint/model fallback',
        retry_policy='Only successful model output with invalid schema: one frozen schema-only repair maximum',
        invalid_policy='Stop when final schema-invalid targets / completed model-output targets > 0.10',
        preflight_policy='First frozen target is the preflight and counts once in the 100-target total',
        allowed_input_fields=['history{sequence_order,skill_id,outcome}','target_skill_id'],
        test_authorized=False,semantic_prompt_change=False,accuracy_driven_tuning=False)
    protocol['protocol_sha256'] = core.digest(protocol)
    return protocol


def technical_category(message, status):
    text = message.lower()
    if status in (401,403) or re.search(r'api.?key.*(invalid|missing)|invalid.*api.?key|unauth|authentication|invalid credential',text):
        return 'CREDENTIAL_ERROR'
    if status == 429 or re.search(r'rate.?limit|quota exceeded|resource_exhausted',text):
        return 'RATE_LIMIT_ERROR'
    if re.search(r'unknown model|model.?not.?found|(?:model|gemini)[\s\S]{0,180}(?:not found|not available|no longer available|unavailable|not supported|does not exist)',text):
        return 'MODEL_UNAVAILABLE'
    if re.search(r'provider error|upstream error|internal server error|bad gateway|service unavailable',text):
        return 'PROVIDER_TRANSPORT_ERROR'
    if status < 200 or status >= 300:
        return 'PROVIDER_TRANSPORT_ERROR'
    return None


def classify(raw, http_status=200):
    result = {'category':'PROVIDER_TRANSPORT_ERROR','http_status':http_status,'text':'','probability':None}
    error = raw.get('error') if isinstance(raw,dict) else None
    message = json.dumps(error,ensure_ascii=False) if error else ''
    effective_status = error.get('code',http_status) if isinstance(error,dict) else http_status
    if type(effective_status) is not int:
        effective_status = http_status
    category = technical_category(message,effective_status)
    if category or error or not isinstance(raw,dict):
        result['category'] = category or 'PROVIDER_TRANSPORT_ERROR'
        return result
    candidates = raw.get('candidates')
    if not isinstance(candidates,list) or not candidates or not isinstance(candidates[0],dict):
        return result
    candidate = candidates[0]
    content = candidate.get('content') or {}
    parts = content.get('parts',[]) if isinstance(content,dict) else []
    if not isinstance(parts,list):
        return result
    result['text'] = ''.join(p.get('text','') for p in parts
        if isinstance(p,dict) and isinstance(p.get('text'),str) and not p.get('thought'))
    result.update(finish_reason=candidate.get('finishReason'),model_version=raw.get('modelVersion'))
    if not result['text'] or result['finish_reason'] in ('SAFETY','RECITATION','BLOCKLIST','PROHIBITED_CONTENT'):
        return result
    category = technical_category(result['text'],http_status)
    if category:
        result['category'] = category
        return result
    try:
        result['probability'] = core.parse_probability(result['text'])
        result['category'] = VALID
    except core.PilotError:
        result['category'] = INVALID
    return result


def provider_call(body, config, key, base):
    endpoint = base+'/v1beta/models/'+urllib.parse.quote(config['model'],safe='')+':generateContent'
    request = urllib.request.Request(endpoint,data=core.canonical(body).encode(),
        headers={'Content-Type':'application/json','x-goog-api-key':key},method='POST')
    start = time.perf_counter()
    raw,status,transport = {},None,None
    try:
        with urllib.request.build_opener(core.NoRedirect()).open(request,timeout=60) as response:
            status = response.status
            encoded = response.read().decode('utf-8')
            raw = json.loads(encoded.replace(key,'[REDACTED]'))
    except urllib.error.HTTPError as exc:
        status = exc.code
        try:
            raw = json.loads(exc.read().decode('utf-8').replace(key,'[REDACTED]'))
        except (ValueError,TypeError,AttributeError,OSError):
            raw = {}
    except (urllib.error.URLError,TimeoutError,OSError,core.PilotError):
        transport = 'NETWORK_TIMEOUT_OR_REDIRECT_REJECTED'
    except (ValueError,TypeError):
        transport = 'PROVIDER_ENVELOPE_INVALID'
    if transport:
        result = dict(category='PROVIDER_TRANSPORT_ERROR',probability=None,text='',transport_code=transport)
    else:
        result = classify(raw,status if status is not None else 0)
    usage = raw.get('usageMetadata') if isinstance(raw,dict) else None
    usage = usage if isinstance(usage,dict) else {}
    for output,field in [('input_tokens','promptTokenCount'),('output_tokens','candidatesTokenCount'),
                         ('thought_tokens','thoughtsTokenCount'),('total_tokens','totalTokenCount')]:
        value = usage.get(field)
        result[output] = value if type(value) is int and value >= 0 else None
    result.update(raw_response=raw,latency_ms=round((time.perf_counter()-start)*1000,3),
                  http_status=status,outcome_uncertain=transport=='NETWORK_TIMEOUT_OR_REDIRECT_REJECTED')
    return result


def load_frozen_inputs(root):
    directory = root/parent.OUTPUT
    parent.verify_preserved(root,directory)
    sample = core.read_json(directory/'PILOT_SAMPLE_FREEZE.json')
    if sample['source_split']!='validation' or core.digest(sample['rows'])!=SAMPLE_SHA:
        raise core.PilotError('FROZEN_VALIDATION_SAMPLE_SHA_MISMATCH')
    if sample['target_count']!=100 or sample['learner_count']!=10:
        raise core.PilotError('FROZEN_VALIDATION_SAMPLE_COUNTS_MISMATCH')
    registry = core.read_json(root/'final_research/rq1/rq1_experiment_registry.json')
    frame = parent.load_validation_rows(root/registry['freezeBinding']['artifacts']['dataset']['path'])
    saved = pd.read_csv(directory/'validation_bkt_predictions.csv.gz',float_precision='round_trip')
    keys = ['student_id','skill_id','interaction_order','event_sequence_index','correct']
    frame = frame.merge(saved[keys+['bkt_probability']],on=keys,how='outer',validate='one_to_one',indicator=True)
    if not frame['_merge'].eq('both').all():
        raise core.PilotError('SAVED_VALIDATION_BKT_ROWS_MISMATCH')
    membership = core.read_json(root/'final_research/rq1/split_manifest.json')['learner_ids']
    parent.assert_validation_only(frame,sample['rows'],membership)
    for row in sample['rows']:
        matched = frame.loc[(frame.student_id==row['learner_id']) & (frame.interaction_order==row['interaction_order']) &
                            (frame.skill_id==row['target_skill_id'])]
        if len(matched)!=1 or int(matched.iloc[0].correct)!=row['actual_outcome'] or float(matched.iloc[0].bkt_probability)!=row['frozen_bkt_probability']:
            raise core.PilotError('FROZEN_LOCAL_SCORING_ROW_CHANGED')
    return frame,sample,membership


def verify(root,directory):
    parent.verify_preserved(root,root/parent.OUTPUT)
    bindings = core.read_json(directory/'PILOT_BINDINGS.json')
    parent.check_snapshot(root,bindings['implementation_sha256'])
    parent.check_snapshot(directory,bindings['files'])
    for path,hashes in bindings['historical_files'].items():
        parent.check_snapshot(root/path,hashes)


def prepare(root,output=None):
    config,_,_ = read_configuration(os.environ)
    frame,sample,membership = load_frozen_inputs(root)
    directory = Path(output) if output is not None else root/OUTPUT
    if (directory/'PILOT_BINDINGS.json').exists():
        verify(root,directory)
        if core.read_json(directory/'DIRECT_LLM_TECHNICAL_REVISION_FREEZE.json')['config']!=config:
            raise core.PilotError('FROZEN_ENV_CONFIG_CHANGED')
        return directory
    if directory.exists() and any(directory.iterdir()):
        raise core.PilotError('EXISTING_UNBOUND_REVISION_DIRECTORY')
    directory.mkdir(parents=True,exist_ok=True)
    old = core.read_json(root/parent.OUTPUT/'DIRECT_LLM_PROMPT_FREEZE.json')
    protocol = revise_protocol(old,config)
    for name in ('PILOT_SAMPLE_FREEZE.json','PILOT_SAMPLE_FREEZE.csv'):
        (directory/name).write_bytes((root/parent.OUTPUT/name).read_bytes())
    core.freeze_json(directory/'DIRECT_LLM_TECHNICAL_REVISION_FREEZE.json',protocol)
    (directory/'DIRECT_LLM_TECHNICAL_REVISION_FREEZE.md').write_text(
        '# Step 12L-V Technical Freeze\n\nFrozen before first external call. No endpoint/model fallback.\n\n```json\n'+
        json.dumps(protocol,indent=2)+'\n```\n',encoding='utf-8')
    allowed = []
    old_inputs = {r['target_interaction_id']:r['model_input'] for r in
                  (json.loads(line) for line in (root/parent.OUTPUT/'MODEL_INPUTS.jsonl').read_text().splitlines())}
    for row in sample['rows']:
        payload = core.target_payload(frame,row)
        if payload!=old_inputs[row['target_interaction_id']]:
            raise core.PilotError('PARENT_PAYLOAD_BYTES_CHANGED')
        core.append_jsonl(directory/'MODEL_INPUTS.jsonl',dict(target_interaction_id=row['target_interaction_id'],
                          source_split='validation',model_input=payload))
        allowed.append(dict(target_interaction_id=row['target_interaction_id'],
            initial=core.digest(core.make_request_body(protocol,payload)),
            repair=core.digest(core.make_request_body(protocol,payload,True))))
    core.freeze_json(directory/'OUTBOUND_REQUEST_ALLOWLIST.json',allowed)
    core.freeze_json(directory/'HUMAN_EXPORT_AUTHORIZATION.json',dict(status='APPROVED',step='12L-V',
        source_request_sha256=core.file_sha(REQUEST),recorded_at=core.now(),
        provider_hostname=config['provider_hostname'],model=config['model'],source_split='validation',
        sample_rows_sha256=SAMPLE_SHA,max_targets=100,max_learners=10,full_test_authorized=False,
        allowed=['relative order','opaque skill_id','strictly historical binary outcome','target_skill_id'],
        forbidden=['learner_id','PII','target/future outcome','questions/options/keys','BKT/PFA/prior','Graph','WebDev'],
        automatic_provider_or_model_substitution=False))
    (directory/'LLM_HISTORY_LEAKAGE_AUDIT.md').write_text(
        '# Step 12L-V Leakage Audit\n\nStatus: PASS_OFFLINE\n\n'
        'Exact unchanged validation sample (10 learners/100 targets); no resampling.\n'
        'Membership and train/test exclusion checked against the frozen split manifest.\n'
        'All 100 payload hashes reconstructed from strictly pre-target validation events and matched to v2.\n'
        'Only history{sequence_order,skill_id,outcome} and target_skill_id enter the request builder.\n'
        'Same-event/future labels excluded. Full prior history retained, without truncation or tuning.\n'
        'Local row IDs, labels and BKT scores are not sent. No question/graph/WebDev/provider secrets in body.\n'
        'Initial and repair request bodies hash-allowlisted, rechecked before dispatch.\n'
        'Saved frozen-parameter BKT validation predictions reused; no fitting/inference rerun.\n'
        'Original TEST predictions are hashed for preservation only, not loaded.\n\n'+parent.FAIRNESS+
        '\n\nFINAL TEST LLM EXPOSURE: 0 learners / 0 interactions\n',encoding='utf-8')
    code = ['rq1_llm_env_pilot.py','rq1_llm_env_report.py','test_rq1_llm_env_pilot.py']
    core.freeze_json(directory/'PILOT_BINDINGS.json',dict(created_at=core.now(),files=parent.snapshot(directory),
        implementation_sha256={f'research_plan/final_experiments/{name}':core.file_sha(root/f'research_plan/final_experiments/{name}') for name in code},
        historical_files={p.as_posix():parent.snapshot(root/p) for p in HISTORY}))
    verify(root,directory)
    return directory


def run_pilot(directory,frame,sample,protocol,membership,call):
    core.validate_protocol(protocol)
    parent.assert_validation_only(frame,sample,membership)
    if not sample:
        raise core.PilotError('EMPTY_PILOT_REJECTED')
    payloads = [core.target_payload(frame,row) for row in sample]
    state = dict(status='RUNNING',reason=None,started_at=core.now(),first_call_at=None,finished_at=None,
        total_targets=len(sample),targets_attempted=0,total_api_calls=0,completed_model_targets=0,
        successful_model_responses=0,schema_invalid_outputs=0,schema_retries=0,final_schema_invalid_targets=0,
        valid_targets=0,error_counts={k:0 for k in TECHNICAL},rows=[],usage=[],pending_call=None,
        preflight_status='NOT_RUN',sample_rows_sha256=core.digest(sample),protocol_sha256=protocol['protocol_sha256'],
        full_test_exposure={'learners':0,'interactions':0},full_test_authorized=False)
    marker = directory/'PILOT_EXECUTION_MANIFEST.json'
    core.freeze_json(marker,state)
    for index,(selected,payload) in enumerate(zip(sample,payloads)):
        row = dict(selected,llm_probability=None,category=None,schema_retry_count=0)
        state['targets_attempted'] += 1
        for retry in range(2):
            body = core.make_request_body(protocol,payload,bool(retry))
            stamp = core.now()
            state['first_call_at'] = state['first_call_at'] or stamp
            state['total_api_calls'] += 1
            state['schema_retries'] += int(bool(retry))
            row['schema_retry_count'] = retry
            record = dict(call_id=f'validation-{index+1:03d}-{retry}',sample_index=index,
                started_at=stamp,request_sha256=core.digest(body),schema_retry=bool(retry))
            state['pending_call'] = record
            core.write_json(marker,state)
            core.append_jsonl(directory/'CALL_ATTEMPTS.jsonl',record)
            start = time.perf_counter()
            try:
                result = call(body)
            except Exception:
                result = dict(category='PROVIDER_TRANSPORT_ERROR',text='',probability=None,
                    outcome_uncertain=True,transport_code='UNEXPECTED_CALL_FAILURE',
                    latency_ms=round((time.perf_counter()-start)*1000,3))
            category = result.get('category')
            if category not in (*TECHNICAL,INVALID,VALID):
                raise core.PilotError('UNCLASSIFIED_RESPONSE_STOP')
            core.append_jsonl(directory/'direct_llm_validation_raw_outputs.jsonl',
                dict(**record,received_at=core.now(),response=result))
            usage = {k:result.get(k) for k in ('input_tokens','output_tokens','thought_tokens','total_tokens','latency_ms')}
            usage.update(call_id=record['call_id'],sample_index=index,category=category,schema_retry=bool(retry))
            state['usage'].append(usage)
            state['pending_call'] = record if result.get('outcome_uncertain') else None
            row['category'] = category
            if category in TECHNICAL:
                state['error_counts'][category] += 1
                state.update(status='PARTIAL' if state['completed_model_targets'] else 'BLOCKED',reason=category)
                break
            state['successful_model_responses'] += 1
            if category == VALID:
                row['llm_probability'] = core.parse_probability(result['text'])
                break
            state['schema_invalid_outputs'] += 1
        state['rows'].append(row)
        if row['category'] not in TECHNICAL:
            state['completed_model_targets'] += 1
            state['valid_targets'] += int(row['llm_probability'] is not None)
            state['final_schema_invalid_targets'] += int(row['llm_probability'] is None)
            if state['final_schema_invalid_targets']/state['completed_model_targets'] > .10:
                state.update(status='PARTIAL',reason='FINAL_SCHEMA_INVALID_RATE_EXCEEDS_10_PERCENT')
        if index == 0:
            state['preflight_status'] = 'PASS' if row['llm_probability'] is not None else 'FAILED'
        core.write_json(marker,state)
        print(f"validation target {index+1}/{len(sample)}; category={row['category']}; calls={state['total_api_calls']}",flush=True)
        if state['reason']:
            break
    else:
        state['status'] = 'PASS'
    state['finished_at'] = core.now()
    core.write_json(marker,state)
    return state


def execute(root,directory):
    verify(root,directory)
    frame,sample,membership = load_frozen_inputs(root)
    protocol = core.read_json(directory/'DIRECT_LLM_TECHNICAL_REVISION_FREEZE.json')
    config,key,base = read_configuration(os.environ)
    if protocol['config']!=config:
        raise core.PilotError('FROZEN_ENV_CONFIG_CHANGED')
    auth = core.read_json(directory/'HUMAN_EXPORT_AUTHORIZATION.json')
    if auth['status']!='APPROVED' or auth['step']!='12L-V' or auth['full_test_authorized']:
        raise core.PilotError('HUMAN_AUTHORIZATION_INVALID')
    allowed = core.read_json(directory/'OUTBOUND_REQUEST_ALLOWLIST.json')
    position = 0
    def checked_call(body):
        nonlocal position
        # The runner supplies only this target's initial or repair request, never another target.
        if position>=len(allowed) or core.digest(body) not in (allowed[position]['initial'],allowed[position]['repair']):
            raise core.PilotError('OUTBOUND_VALIDATION_HASH_REJECTED')
        result = provider_call(body,config,key,base)
        if result['category']==VALID or core.digest(body)==allowed[position]['repair']:
            position += 1
        return result
    return run_pilot(directory,frame,sample['rows'],protocol,membership,checked_call)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('mode',choices=['prepare','execute','report'])
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[2]
    core.load_env(root)
    from research_plan.final_experiments.rq1_llm_env_report import write_reports
    try:
        directory = root/OUTPUT if args.mode=='report' else prepare(root)
        if args.mode=='prepare':
            print(core.canonical(dict(status='PREPARED_NO_CALLS',sample_sha=SAMPLE_SHA)))
            return 0
        if args.mode=='execute':
            execute(root,directory)
        write_reports(root,directory)
        state = core.read_json(directory/'PILOT_EXECUTION_MANIFEST.json')
        print(core.canonical({k:state[k] for k in ('status','reason','total_api_calls','valid_targets','full_test_exposure')}))
        return 0 if state['status']=='PASS' else 2
    except core.PilotError as exc:
        print(core.canonical(dict(status='BLOCKED',reason=str(exc))))
        return 2


if __name__=='__main__':
    raise SystemExit(main())
