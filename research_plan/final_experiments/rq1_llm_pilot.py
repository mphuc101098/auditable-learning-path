"""Step 12L supplementary, one-shot Direct LLM pilot. Never invokes RQ1 fitting."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from research_plan.final_experiments.rq1_methods import binary_metrics

SEED = 20260903
OUTPUT = Path('final_research/rq1_llm_baseline/pilot')
SYSTEM = ('Predict the probability that a learner will answer the target interaction correctly '
          'using only the supplied prior history and target skill identifier. Skill identifiers '
          'are opaque labels. Equal sequence_order values denote observations from the same prior '
          'event. Return exactly one JSON object with one numeric field probability_correct in '
          '[0,1]. Do not return prose, explanations, or additional fields.')
USER = 'Predict probability_correct for target_skill_id. Prior observed events only:\n{history_json}'
REPAIR = 'The previous output violated the JSON schema. Return only the required JSON object.'
SCHEMA = {'type':'object', 'properties':{'probability_correct':{'type':'number','minimum':0,'maximum':1}},
          'required':['probability_correct'], 'additionalProperties':False}


class PilotError(RuntimeError):
    pass


def now():
    return datetime.now(timezone.utc).isoformat()


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False, separators=(',',':'))


def digest(value):
    return hashlib.sha256(canonical(value).encode('utf-8')).hexdigest()


def file_sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024*1024), b''):
            h.update(chunk)
    return h.hexdigest()


def read_json(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def write_json(path, value):
    path = Path(path)
    temporary = path.with_suffix(path.suffix+'.tmp')
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False)+'\n',encoding='utf-8')
    temporary.replace(path)


def freeze_json(path, value):
    try:
        with Path(path).open('x',encoding='utf-8') as stream:
            stream.write(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False)+'\n')
    except FileExistsError:
        raise PilotError('FREEZE_ALREADY_EXISTS') from None


def write_csv(path, rows, fields):
    with Path(path).open('w',encoding='utf-8',newline='') as stream:
        writer = csv.DictWriter(stream,fieldnames=fields,extrasaction='ignore')
        writer.writeheader()
        writer.writerows(rows)


def append_jsonl(path, value):
    with Path(path).open('a',encoding='utf-8') as stream:
        stream.write(canonical(value)+'\n')
        stream.flush()
        os.fsync(stream.fileno())


def audit_assets(root):
    root = Path(root)
    lane = root/'final_research/rq1'
    registry = read_json(lane/'rq1_experiment_registry.json')
    attempt = read_json(lane/'FINAL_RUN_ATTEMPT.json')
    manifest = read_json(lane/'final_run/reproducibility_manifest.json')
    if attempt['status']!='COMPLETE' or registry['runStatus']!='COMPLETE_ONE_SHOT_CONSUMED':
        raise PilotError('RQ1_NOT_CLOSED')
    if file_sha(lane/'RQ1_PROTOCOL_FREEZE.md') != attempt['freezeSha256']:
        raise PilotError('RQ1_FREEZE_SHA_MISMATCH')
    if file_sha(lane/'final_run/run_manifest.json') != attempt['details']['runManifestSha256']:
        raise PilotError('RQ1_RUN_MANIFEST_SHA_MISMATCH')
    run_manifest = read_json(lane/'final_run/run_manifest.json')
    without_artifacts = lambda m: {k:v for k,v in m.items() if k!='artifact_sha256'}
    if without_artifacts(manifest) != without_artifacts(run_manifest):
        raise PilotError('RQ1_REPRODUCIBILITY_MANIFEST_MISMATCH')
    if {k:v for k,v in run_manifest['artifact_sha256'].items() if k!='reproducibility_manifest.json'} != manifest['artifact_sha256']:
        raise PilotError('RQ1_REPRODUCIBILITY_ARTIFACT_MISMATCH')
    drift = []
    for name, binding in registry['freezeBinding']['artifacts'].items():
        actual = file_sha(root/binding['path'])
        if actual != binding['sha256']:
            # The shared RQ2 gate evolved after RQ1 closure. This pilot never imports it.
            if name != 'gate':
                raise PilotError('FROZEN_ASSET_MISMATCH:'+name)
            drift.append(dict(artifact=name,path=binding['path'],expected=binding['sha256'],actual=actual,
                              disposition='NOT_EXECUTED; historical shared gate drift recorded, not waived for any RQ1 rerun'))
    for name, expected in run_manifest['artifact_sha256'].items():
        if file_sha(lane/'final_run'/name) != expected:
            raise PilotError('FROZEN_OUTPUT_MISMATCH:'+name)
    if manifest['final_test_used_for_tuning'] is not False:
        raise PilotError('RQ1_TUNING_FLAG_INVALID')
    dataset = root/registry['freezeBinding']['artifacts']['dataset']['path']
    columns = ['student_id','skill_id','interaction_order','event_sequence_index','correct','learner_split']
    data = pd.read_csv(dataset,usecols=columns)
    test = data.loc[data.learner_split.eq('test')].copy()
    predictions = pd.read_csv(lane/'final_run/test_predictions.csv.gz')
    keys = ['student_id','skill_id','interaction_order']
    if test.duplicated(keys).any() or predictions.duplicated(keys).any():
        raise PilotError('AMBIGUOUS_FROZEN_TARGET_ID')
    joined = test.merge(predictions[keys+['actual','bkt_probability']],on=keys,validate='one_to_one',how='outer',indicator=True)
    if not joined['_merge'].eq('both').all() or not joined.correct.eq(joined.actual).all():
        raise PilotError('FROZEN_BKT_PREDICTION_MATCH_FAILED')
    if len(joined)!=47921 or joined.student_id.nunique()!=625:
        raise PilotError('FROZEN_TEST_COUNTS_MISMATCH')
    if joined.duplicated(['student_id','skill_id','event_sequence_index']).any():
        raise PilotError('SAME_SKILL_EVENT_ORDER_AMBIGUOUS')
    for _, group in joined.groupby('student_id'):
        if not group.sort_values('interaction_order').event_sequence_index.is_monotonic_increasing:
            raise PilotError('INTERACTION_ORDER_NOT_RECONSTRUCTABLE')
    bkt = joined.bkt_probability.to_numpy(float)
    if not np.isfinite(bkt).all() or ((bkt<0)|(bkt>1)).any():
        raise PilotError('FROZEN_BKT_INVALID_PROBABILITY')
    before = {p.relative_to(root).as_posix():file_sha(p) for p in sorted(lane.rglob('*')) if p.is_file()}
    for binding in registry['freezeBinding']['artifacts'].values():
        before[binding['path']] = file_sha(root/binding['path'])
    return joined.sort_values(['student_id','interaction_order']), {
        'status':'VERIFIED_FROZEN_DATA_AND_PREDICTIONS', 'matched_test_rows':len(joined),
        'test_learners':625,'prediction_matching_keys':keys,'prediction_reconstruction_performed':False,
        'known_nonexecuted_gate_drift':drift,'frozen_asset_snapshot':before,
        'dataset_sha256':file_sha(dataset),'frozen_bkt_predictions_sha256':file_sha(lane/'final_run/test_predictions.csv.gz')}


def validate_input(payload):
    if set(payload) != {'history','target_skill_id'} or type(payload['target_skill_id']) is not int:
        raise PilotError('INPUT_ALLOWLIST_VIOLATION')
    if not isinstance(payload['history'],list):
        raise PilotError('HISTORY_NOT_LIST')
    last = 0
    for row in payload['history']:
        if set(row) != {'skill_id','outcome','sequence_order'}:
            raise PilotError('HISTORY_ALLOWLIST_VIOLATION')
        if type(row['skill_id']) is not int or type(row['outcome']) is not int or row['outcome'] not in (0,1):
            raise PilotError('HISTORY_VALUE_INVALID')
        if type(row['sequence_order']) is not int or not 1 <= row['sequence_order'] or row['sequence_order']<last:
            raise PilotError('HISTORY_ORDER_INVALID')
        last=row['sequence_order']


def build_input(frame, target):
    prior = frame.loc[(frame.student_id==target['student_id']) &
                      (frame.event_sequence_index<target['event_sequence_index'])].sort_values('interaction_order')
    payload = dict(target_skill_id=int(target['skill_id']),history=[
        dict(skill_id=int(row.skill_id),outcome=int(row.correct),sequence_order=int(row.event_sequence_index))
        for row in prior.itertuples()])
    validate_input(payload)
    return payload


def select_sample(frame, learner_count=10, per_learner=10):
    if learner_count>10 or per_learner>10 or learner_count<1 or per_learner<1:
        raise PilotError('PILOT_LIMIT_EXCEEDED')
    rng=np.random.default_rng(SEED)
    ids=sorted(int(v) for v in frame.student_id.unique())
    selected=sorted(int(v) for v in rng.choice(ids,min(learner_count,len(ids)),replace=False))
    result=[]
    for learner in selected:
        group=frame.loc[frame.student_id.eq(learner)].sort_values('interaction_order')
        eligible=group.loc[group.event_sequence_index>group.event_sequence_index.min()]
        positions=sorted(int(v) for v in rng.choice(len(eligible),min(per_learner,len(eligible)),replace=False))
        for position in positions:
            row=eligible.iloc[position]
            payload=build_input(group,row)
            result.append(dict(learner_id=learner,target_interaction_id=f"rq1:{learner}:{int(row.interaction_order)}:{int(row.skill_id)}",
                target_skill_id=int(row.skill_id),interaction_order=int(row.interaction_order),
                target_event_sequence=int(row.event_sequence_index),actual_outcome=int(row.correct),
                history_length=len(payload['history']),frozen_bkt_probability=float(row.bkt_probability),
                model_input_sha256=digest(payload)))
    return result


def configuration(environment):
    specific = any(environment.get(k) for k in ('RQ1_LLM_MODEL','RQ1_LLM_API_KEY','RQ1_LLM_BASE_URL'))
    if specific:
        model=environment.get('RQ1_LLM_MODEL','').strip()
        key=environment.get('RQ1_LLM_API_KEY','').strip()
        base=environment.get('RQ1_LLM_BASE_URL','').strip()
        source='RQ1_LLM_*'
    else:
        model=environment.get('GEMINI_MODEL','').strip()
        key=(environment.get('GEMINI_API_KEY') or environment.get('GOOGLE_API_KEY') or '').strip()
        base=environment.get('GEMINI_BASE_URL','https://generativelanguage.googleapis.com').strip()
        source='existing authorized Gemini configuration'
    if not model or not key or not base:
        raise PilotError('LLM_API_CONFIGURATION_MISSING')
    parsed=urllib.parse.urlsplit(base)
    if parsed.scheme!='https' or not parsed.hostname or parsed.username or parsed.password or parsed.query or parsed.fragment or parsed.path not in ('','/'):
        raise PilotError('LLM_API_ORIGIN_INVALID')
    if not re.fullmatch(r'[A-Za-z0-9._-]+',model):
        raise PilotError('LLM_MODEL_IDENTIFIER_INVALID')
    public=dict(model=model,provider_hostname=parsed.netloc,provider='Gemini generateContent compatible',
                configuration_source=source,temperature=0,top_p=1,max_output_tokens=512)
    return public,key,base.rstrip('/')


def load_env(root):
    names={'RQ1_LLM_MODEL','RQ1_LLM_API_KEY','RQ1_LLM_BASE_URL','GEMINI_API_KEY','GOOGLE_API_KEY','GEMINI_MODEL','GEMINI_BASE_URL'}
    path=Path(root)/'.env.local'
    if not path.is_file():
        return
    for line in path.read_text(encoding='utf-8-sig').splitlines():
        if '=' not in line or line.lstrip().startswith('#'):
            continue
        name,value=line.split('=',1)
        name=name.strip()
        if name not in names or os.environ.get(name):
            continue
        value=value.strip()
        if len(value)>=2 and value[0]==value[-1] and value[0] in ('\"',"'"):
            value=value[1:-1]
        if value:
            os.environ[name]=value


def freeze_protocol(config):
    value=dict(version='rq1-direct-llm-pilot-1.0.0',created_at=now(),system_prompt=SYSTEM,
        user_prompt_template=USER,repair_instruction=REPAIR,output_schema=SCHEMA,
        history_serialization='canonical sorted-key compact JSON; learner-local event_sequence_index; equal event indices stay tied',
        history_selection='all rows with event_sequence_index strictly less than target event; no truncation',
        eligibility='at least one strictly prior observed event; no selection by correctness or model predictions',
        sampling_seed=SEED,config=config,timeout_seconds=60,
        retry_policy='one schema-only repair retry, no prior response echo; no transport retries',
        invalid_policy='stop immediately when post-retry invalid / completed targets > 0.10; never impute',
        interruption_policy='one-shot execution marker; interrupted/failed calls cannot be silently replayed',
        max_targets=100,max_learners=10,max_calls_per_target=2,estimated_cost='NOT_COMPUTED',
        pricing_source='not explicitly configured',metric_implementation='research_plan/final_experiments/rq1_methods.py:binary_metrics',
        probability_metric_clipping=[1e-7,1-1e-7],accuracy_threshold=0.5,
        context_policy='no truncation; stop on provider context/unsupported config error; no in-flight prompt tuning',
        inference_claims_allowed=False)
    value['protocol_sha256']=digest(value)
    return value


def validate_protocol(protocol):
    payload={k:v for k,v in protocol.items() if k!='protocol_sha256'}
    if digest(payload)!=protocol.get('protocol_sha256'):
        raise PilotError('PROMPT_FREEZE_TAMPERED')


def parse_probability(text):
    def pairs(rows):
        result={}
        for key,value in rows:
            if key in result:
                raise PilotError('DUPLICATE_JSON_KEY')
            result[key]=value
        return result
    try:
        result=json.loads(text,object_pairs_hook=pairs)
    except (ValueError,TypeError) as exc:
        raise PilotError('INVALID_JSON') from exc
    if not isinstance(result,dict) or set(result)!={'probability_correct'}:
        raise PilotError('INVALID_OUTPUT_SCHEMA')
    value=result['probability_correct']
    if type(value) not in (int,float) or not math.isfinite(value) or not 0<=value<=1:
        raise PilotError('INVALID_PROBABILITY')
    return float(value)


def make_request_body(protocol,payload,retry=False):
    validate_protocol(protocol)
    validate_input(payload)
    text=protocol['user_prompt_template'].replace('{history_json}',canonical(payload))
    if retry:
        text+='\n'+protocol['repair_instruction']
    config=protocol['config']
    # Local sample metadata, labels, and baseline columns are never accepted here.
    return dict(systemInstruction={'parts':[{'text':protocol['system_prompt']}]},
        contents=[{'role':'user','parts':[{'text':text}]}],
        generationConfig={'temperature':config['temperature'],'topP':config['top_p'],
            'maxOutputTokens':config['max_output_tokens'],'responseMimeType':'application/json',
            'responseJsonSchema':protocol['output_schema']})


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        raise PilotError('API_REDIRECT_REJECTED')


def provider_call(body,config,key,base):
    endpoint=base+'/v1beta/models/'+urllib.parse.quote(config['model'],safe='')+':generateContent'
    request=urllib.request.Request(endpoint,data=canonical(body).encode(),
        headers={'Content-Type':'application/json','x-goog-api-key':key},method='POST')
    start=time.perf_counter()
    try:
        with urllib.request.build_opener(NoRedirect()).open(request,timeout=60) as response:
            raw=json.loads(response.read().decode('utf-8'))
    except urllib.error.HTTPError as exc:
        raise PilotError(f'HTTP_{exc.code}') from None
    except (urllib.error.URLError,TimeoutError,OSError):
        raise PilotError('NETWORK_OR_TIMEOUT_CALL_OUTCOME_UNCERTAIN') from None
    except (ValueError,TypeError):
        raise PilotError('API_ENVELOPE_INVALID') from None
    latency=round((time.perf_counter()-start)*1000,3)
    candidates=raw.get('candidates') or []
    candidate=candidates[0] if candidates else {}
    parts=candidate.get('content',{}).get('parts',[])
    text=''.join(str(p.get('text','')) for p in parts if not p.get('thought'))
    # Never retain a credential even if a broken gateway reflects it in a response.
    text=text.replace(key,'[REDACTED]')
    usage=raw.get('usageMetadata') or {}
    return dict(text=text,input_tokens=usage.get('promptTokenCount'),output_tokens=usage.get('candidatesTokenCount'),
        thought_tokens=usage.get('thoughtsTokenCount'),total_tokens=usage.get('totalTokenCount'),
        latency_ms=latency,finish_reason=candidate.get('finishReason'),model_version=raw.get('modelVersion'))


def target_payload(frame,row):
    found=frame.loc[(frame.student_id==row['learner_id']) & (frame.interaction_order==row['interaction_order']) &
                    (frame.skill_id==row['target_skill_id'])]
    if len(found)!=1:
        raise PilotError('TARGET_MATCH_FAILED')
    payload=build_input(frame,found.iloc[0])
    if digest(payload)!=row['model_input_sha256'] or len(payload['history'])!=row['history_length']:
        raise PilotError('FROZEN_HISTORY_MISMATCH')
    return payload


def pair_metrics(rows):
    paired=[r for r in rows if r.get('llm_probability') is not None]
    if not paired:
        return []
    labels=np.array([r['actual_outcome'] for r in paired])
    bkt=binary_metrics(labels,np.array([r['frozen_bkt_probability'] for r in paired]))
    llm=binary_metrics(labels,np.array([r['llm_probability'] for r in paired]))
    return [dict(metric=k,paired_n=len(paired),bkt=bkt[k] if math.isfinite(bkt[k]) else None,
                 llm=llm[k] if math.isfinite(llm[k]) else None,
                 llm_minus_bkt=llm[k]-bkt[k] if math.isfinite(bkt[k]) and math.isfinite(llm[k]) else None,
                 difference_direction='raw LLM minus BKT; lower losses / higher AUC and accuracy are better') for k in bkt]


def run_predictions(directory,frame,sample,protocol,call):
    directory=Path(directory)
    validate_protocol(protocol)
    if len(sample)>100 or len({r['learner_id'] for r in sample})>10 or not sample:
        raise PilotError('PILOT_LIMIT_INVALID')
    if read_json(directory/'DIRECT_LLM_PROMPT_FREEZE.json')!=protocol or read_json(directory/'PILOT_SAMPLE_FREEZE.json')['rows']!=sample:
        raise PilotError('FROZEN_INPUT_CHANGED')
    state=dict(status='RUNNING',started_at=now(),first_call_at=None,finished_at=None,reason=None,
        sample_sha256=file_sha(directory/'PILOT_SAMPLE_FREEZE.json'),protocol_sha256=protocol['protocol_sha256'],
        total_targets=len(sample),total_api_calls=0,completed_targets=0,valid_targets=0,invalid_targets=0,
        retry_targets=0,initial_valid_targets=0,rows=[],usage=[],pending_call=None,
        full_run_authorized=False,prompt_changed_after_first_call=False)
    marker=directory/'PILOT_EXECUTION_MANIFEST.json'
    if marker.exists():
        raise PilotError('ONE_SHOT_PILOT_ALREADY_ATTEMPTED')
    freeze_json(marker,state)
    for selected in sample:
        payload=target_payload(frame,selected)
        row=dict(selected,llm_probability=None,llm_valid_initial=False,llm_retry_count=0,bkt_probability=selected['frozen_bkt_probability'])
        target_usage=[]
        for retry in range(2):
            body=make_request_body(protocol,payload,retry=bool(retry))
            timestamp=now()
            if state['first_call_at'] is None:
                state['first_call_at']=timestamp
            state['total_api_calls']+=1
            if retry:
                state['retry_targets']+=1
                row['llm_retry_count']=1
            call_id=f"{selected['target_interaction_id']}:{retry}"
            state['pending_call']=dict(call_id=call_id,started_at=timestamp,request_sha256=digest(body))
            write_json(marker,state)
            append_jsonl(directory/'CALL_ATTEMPTS.jsonl',state['pending_call'])
            try:
                result=call(body)
            except Exception as exc:
                # Do not print raw provider/network error bodies, credentials, or URLs.
                safe=str(exc) if isinstance(exc,PilotError) and re.fullmatch(r'[A-Z0-9_]+',str(exc)) else 'PROVIDER_CALL_FAILED'
                state.update(status='BLOCKED' if not state['completed_targets'] else 'PARTIAL',reason=safe,finished_at=now())
                write_json(marker,state)
                return state
            usage=dict(call_id=call_id,target_interaction_id=selected['target_interaction_id'],retry=retry,
                input_tokens=result.get('input_tokens'),output_tokens=result.get('output_tokens'),
                thought_tokens=result.get('thought_tokens'),total_tokens=result.get('total_tokens'),latency_ms=result.get('latency_ms'))
            target_usage.append(usage)
            state['usage'].append(usage)
            append_jsonl(directory/'direct_llm_pilot_raw_outputs.jsonl',dict(call_id=call_id,received_at=now(),
                request_sha256=digest(body),response=result))
            state['pending_call']=None
            try:
                row['llm_probability']=parse_probability(result.get('text'))
                row['llm_valid_initial']=not retry
                break
            except PilotError:
                pass
        for key in ('input_tokens','output_tokens','latency_ms'):
            vals=[u[key] for u in target_usage]
            row[key]=sum(vals) if all(v is not None for v in vals) else None
        state['rows'].append(row)
        state['completed_targets']+=1
        state['valid_targets']+=int(row['llm_probability'] is not None)
        state['invalid_targets']+=int(row['llm_probability'] is None)
        state['initial_valid_targets']+=int(row['llm_valid_initial'])
        write_json(marker,state)
        print(f"pilot target {state['completed_targets']}/{len(sample)}; valid={state['valid_targets']}; calls={state['total_api_calls']}",flush=True)
        if state['invalid_targets']/state['completed_targets']>0.10:
            state.update(status='PARTIAL',reason='INVALID_RATE_EXCEEDS_10_PERCENT',finished_at=now())
            write_json(marker,state)
            return state
    state.update(status='PASS',finished_at=now())
    write_json(marker,state)
    return state


def prepare(root):
    directory=root/OUTPUT
    frame,audit=audit_assets(root)
    config,_,_=configuration(os.environ)
    if (directory/'PILOT_BINDINGS.json').exists():
        verify_bindings(root,directory)
        return frame,directory
    if directory.exists() and any(directory.iterdir()):
        raise PilotError('EXISTING_UNBOUND_PILOT_DIRECTORY')
    directory.mkdir(parents=True,exist_ok=True)
    sample=select_sample(frame)
    sample_data=dict(created_at=now(),seed=SEED,rng='numpy.default_rng',numpy_version=np.__version__,
        selection_rule='sort held-out learner IDs numerically; sample 10 without replacement; sort selected learners; for each sort eligible targets by interaction_order; sample up to 10 without replacement; sort target positions',
        eligibility='at least one strictly earlier event; includes all such target skills; no outcome/prediction selection',
        target_count=len(sample),learner_count=len({r['learner_id'] for r in sample}),sample_rows_sha256=digest(sample),
        dataset_sha256=audit['dataset_sha256'],frozen_bkt_predictions_sha256=audit['frozen_bkt_predictions_sha256'],rows=sample)
    freeze_json(directory/'PILOT_SAMPLE_FREEZE.json',sample_data)
    write_csv(directory/'PILOT_SAMPLE_FREEZE.csv',sample,list(sample[0]))
    protocol=freeze_protocol(config)
    freeze_json(directory/'DIRECT_LLM_PROMPT_FREEZE.json',protocol)
    (directory/'DIRECT_LLM_PROMPT_FREEZE.md').write_text('# Direct LLM Prompt Freeze\n\nFrozen before the first call. No post-output changes.\n\n```json\n'+json.dumps(protocol,indent=2)+'\n```\n',encoding='utf-8')
    freeze_json(directory/'FROZEN_RQ1_ASSET_AUDIT.json',audit)
    for row in sample:
        append_jsonl(directory/'MODEL_INPUTS.jsonl',dict(target_interaction_id=row['target_interaction_id'],model_input=target_payload(frame,row)))
    (directory/'LLM_HISTORY_LEAKAGE_AUDIT.md').write_text(
        '# LLM History Leakage Audit\n\nStatus: PASS\n\n'
        '- All 47,921 test rows match frozen BKT by learner/skill/interaction_order and label. No BKT rerun.\n'
        '- Each request is reconstructed from events strictly before target event_sequence_index.\n'
        '- Same-event co-tag outcomes are excluded even when their row occurs before the target row.\n'
        '- History contains only skill_id, binary outcome, relative sequence_order. Target supplies skill_id only.\n'
        '- Target outcome absent: YES. Future/same-event outcomes absent: YES.\n'
        '- Question text/options/answers, BKT/PFA/prior predictions, Graph, names, and learner IDs absent: YES.\n'
        '- Unselected earlier targets remain part of subsequent observed history; no truncation.\n'
        '- Same observable prior history available: YES. BKT uses its target-skill subsequence; LLM sees all permitted prior skill events.\n'
        '- Training exposure is NOT matched: BKT was fitted on train/validation; LLM is zero-shot with opaque IDs.\n'
        '- Equal event indices remain tied, rather than introducing a false within-event time order.\n'
        '- Sequence is the frozen ASSISTments event-order proxy, not verified wall-clock time.\n'
        '- Full test outcomes stay in local scoring files and never enter the request builder.\n',encoding='utf-8')
    bound={p.name:file_sha(p) for p in directory.iterdir() if p.is_file()}
    implementation={f'research_plan/final_experiments/{name}':file_sha(root/f'research_plan/final_experiments/{name}')
                    for name in ['rq1_llm_pilot.py','rq1_llm_pilot_report.py']}
    freeze_json(directory/'PILOT_BINDINGS.json',dict(created_at=now(),files=bound,implementation_sha256=implementation))
    return frame,directory


def verify_bindings(root,directory):
    binding=read_json(directory/'PILOT_BINDINGS.json')
    for name,expected in binding['files'].items():
        if file_sha(directory/name)!=expected:
            raise PilotError('PILOT_BOUND_FILE_CHANGED:'+name)
    for name,expected in binding['implementation_sha256'].items():
        if file_sha(root/name)!=expected:
            raise PilotError('PILOT_IMPLEMENTATION_CHANGED:'+name)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('mode',choices=['prepare','execute','report'])
    args=parser.parse_args()
    root=Path(__file__).resolve().parents[2]
    load_env(root)
    from research_plan.final_experiments.rq1_llm_pilot_report import write_reports, write_blocked
    try:
        if args.mode=='report':
            directory=root/OUTPUT
            verify_bindings(root,directory)
            write_reports(root,directory)
            return 0
        frame,directory=prepare(root)
        if args.mode=='prepare':
            print(canonical(dict(status='PREPARED_NO_CALLS',targets=len(read_json(directory/'PILOT_SAMPLE_FREEZE.json')['rows']))))
            return 0
        verify_bindings(root,directory)
        protocol=read_json(directory/'DIRECT_LLM_PROMPT_FREEZE.json')
        config,key,base=configuration(os.environ)
        if protocol['config']!=config:
            raise PilotError('FROZEN_MODEL_PROVIDER_CONFIG_CHANGED')
        sample=read_json(directory/'PILOT_SAMPLE_FREEZE.json')['rows']
        state=run_predictions(directory,frame,sample,protocol,lambda body:provider_call(body,config,key,base))
        write_reports(root,directory)
        print(canonical(dict(status=state['status'],targets=state['completed_targets'],api_calls=state['total_api_calls'],reason=state['reason'])))
        return 0 if state['status']=='PASS' else 2
    except PilotError as exc:
        reason=str(exc)
        print(canonical(dict(status='BLOCKED',reason=reason)))
        write_blocked(root,reason)
        return 2


if __name__=='__main__':
    raise SystemExit(main())
