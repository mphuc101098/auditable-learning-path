"""SDK transport revision of the validation-only pilot. Frozen historical code stays untouched."""
import argparse
import copy
import json
import subprocess
import zipfile
from pathlib import Path

from research_plan.final_experiments import rq1_llm_pilot as core
from research_plan.final_experiments import rq1_llm_env_pilot as old
from research_plan.final_experiments import rq1_llm_validation_pilot as parent
from research_plan.final_experiments import rq1_llm_env_report as old_report

OUTPUT=Path('final_research/rq1_llm_baseline/pilot_validation_v5_sdk')
REPORT='STEP_12L_SDK_VALIDATION_PIPELINE_REPORT.md'
SDK_HOME=Path('.tmp/provider-probes-gemini-20260903/node_modules')
VERSIONS=('gemini-3.5-flash','gemini-3.7-flash')


def classify_sdk(result):
    if result.get('sdk_status')=='RETURNED':
        raw=result.get('sdk_response') or {}
        classified=old.classify(raw,result.get('http_status') or 200)
    else:
        raw={}
        category=old.technical_category(result.get('error_message',''),result.get('http_status') or 0)
        classified=dict(category=category or 'PROVIDER_TRANSPORT_ERROR',text='',probability=None)
    version=classified.get('model_version')
    if classified['category'] not in old.TECHNICAL and version not in VERSIONS:
        classified.update(category='PROVIDER_TRANSPORT_ERROR',probability=None,
                          technical_detail='MODEL_IDENTITY_NOT_IN_FROZEN_POLICY')
    usage=raw.get('usageMetadata') or {}
    for key,field in [('input_tokens','promptTokenCount'),('output_tokens','candidatesTokenCount'),
                      ('thought_tokens','thoughtsTokenCount'),('total_tokens','totalTokenCount')]:
        value=usage.get(field)
        classified[key]=value if type(value) is int and value>=0 else None
    classified.update(latency_ms=result.get('latency_ms'),http_status=result.get('http_status'),
        network_requests=result.get('network_requests',0),wire_body_verified=result.get('wire_body_verified',False),
        wire_request_sha256=result.get('wire_request_sha256'),raw_response=raw,
        outcome_uncertain=result.get('outcome_uncertain',False),sdk_error=result.get('error_message'),
        requested_reported_model_mismatch=version is not None and version!='gemini-3.5-flash',
        provider_model_provenance_verified=False)
    return classified


class ModelGuard:
    def __init__(self):
        self.first_version=None

    def apply(self,result):
        if result['category'] not in old.TECHNICAL:
            version=result['model_version']
            if self.first_version is None:
                self.first_version=version
            elif version!=self.first_version:
                result.update(category='PROVIDER_TRANSPORT_ERROR',probability=None,
                              technical_detail='MODEL_VERSION_CHANGED_WITHIN_RUN')
        return result


def gemini_config(root):
    values={}
    for line in (root/'.env.local').read_text(encoding='utf-8-sig').splitlines():
        if line.lstrip().startswith('#') or '=' not in line:
            continue
        name,value=line.split('=',1)
        name,value=name.strip(),value.strip()
        if name not in ('GEMINI_BASE_URL','GEMINI_API_KEY','GEMINI_MODEL'):
            continue
        if name in values:
            raise core.PilotError('DUPLICATE_GEMINI_CONFIG')
        if len(value)>=2 and value[0]==value[-1] and value[0] in ('"',"'"):
            value=value[1:-1]
        values[name]=value
    config,key,base=old.read_configuration(values)
    if base!='https://api.shopaikey.com' or config['model']!='gemini-3.5-flash':
        raise core.PilotError('HUMAN_APPROVED_GEMINI_CONFIG_CHANGED')
    return config,key,base


def prepare(root,output=None):
    old.verify(root,root/old.OUTPUT)
    config,_,_=gemini_config(root)
    frame,sample,membership=old.load_frozen_inputs(root)
    directory=Path(output) if output else root/OUTPUT
    if (directory/'PILOT_BINDINGS.json').exists():
        old.verify(root,directory)
        return directory
    if directory.exists() and any(directory.iterdir()):
        raise core.PilotError('EXISTING_UNBOUND_SDK_DIRECTORY')
    directory.mkdir(parents=True,exist_ok=True)
    protocol=copy.deepcopy(core.read_json(root/old.OUTPUT/'DIRECT_LLM_TECHNICAL_REVISION_FREEZE.json'))
    prior_sha=protocol.pop('protocol_sha256')
    protocol.update(version='rq1-direct-llm-sdk-validation-5.0.0',created_at=core.now(),config=config,
        parent_protocol_sha256=prior_sha,transport='@google/genai 2.21.0; exact frozen REST body checked at fetch boundary',
        sdk_retry_attempts=1,reported_version_allowlist=list(VERSIONS),
        version_policy='Requested alias fixed. Known reported 3.7 metadata disclosed; upstream identity unverified. Missing/other metadata or within-run drift stops before schema retry.',
        model_claim='Gateway-requested gemini-3.5-flash alias, grouped with actual reported modelVersion; not verified official Gemini 3.5 inference',
        prior_validation_exposure='First validation target sent twice in v2 and twice in v4; preserve those records. New SDK technical revision, not a silent continuation.',
        user_authorization='After SDK greeting result and 3.7 metadata disclosure, user said: dung no chay pipeline di; limited to existing validation-only scope, no held-out TEST.',
        prompt_semantic_change=False,accuracy_driven_tuning=False)
    protocol['protocol_sha256']=core.digest(protocol)
    for key in ('system_prompt','user_prompt_template','repair_instruction','output_schema','timeout_seconds'):
        if protocol[key]!=core.read_json(root/old.OUTPUT/'DIRECT_LLM_TECHNICAL_REVISION_FREEZE.json')[key]:
            raise core.PilotError('SEMANTIC_CONTRACT_CHANGED')
    for name in ('PILOT_SAMPLE_FREEZE.json','PILOT_SAMPLE_FREEZE.csv','MODEL_INPUTS.jsonl'):
        (directory/name).write_bytes((root/old.OUTPUT/name).read_bytes())
    core.freeze_json(directory/'DIRECT_LLM_TECHNICAL_REVISION_FREEZE.json',protocol)
    (directory/'DIRECT_LLM_TECHNICAL_REVISION_FREEZE.md').write_text('# SDK Validation Technical Freeze\n\n```json\n'+json.dumps(protocol,indent=2)+'\n```\n',encoding='utf-8')
    allowed=[]
    for row in sample['rows']:
        payload=core.target_payload(frame,row)
        allowed.append(dict(target_interaction_id=row['target_interaction_id'],initial=core.digest(core.make_request_body(protocol,payload)),
            repair=core.digest(core.make_request_body(protocol,payload,True))))
    core.freeze_json(directory/'OUTBOUND_REQUEST_ALLOWLIST.json',allowed)
    core.freeze_json(directory/'HUMAN_EXPORT_AUTHORIZATION.json',dict(status='APPROVED',scope='SDK_VALIDATION_ONLY',
        source='latest explicit user request after SDK/modelVersion disclosure',request_text='dung no chay pipeline di',
        provider_hostname=config['provider_hostname'],requested_model=config['model'],
        known_metadata_mismatch_disclosed=True,upstream_identity_verified=False,
        sample_sha=old.SAMPLE_SHA,max_targets=100,max_learners=10,full_test_authorized=False,
        data_scope='relative sequence order, opaque skill_id, strictly historical binary outcomes, target_skill_id only'))
    (directory/'LLM_HISTORY_LEAKAGE_AUDIT.md').write_text(
        '# SDK Validation Leakage Audit\n\nPASS_OFFLINE\n\n'
        'Frozen 100 validation targets and all reconstructed payload hashes unchanged. No resampling.\n'
        'Validation membership checked; no test rows loaded or dispatched. Same-event and future labels excluded.\n'
        'SDK wire body must exactly equal the frozen REST request before network dispatch.\n'
        'Only prior history order/skill/outcome and target skill enter the body, plus unchanged instructions/schema.\n'
        'No learner IDs, target outcomes, questions/options/keys, BKT/PFA/prior outputs, Graph or WebDev.\n'
        'BKT probabilities reused from saved v2 validation inference; no fitting or inference rerun.\n\n'+parent.FAIRNESS+'\n',encoding='utf-8')
    sdk_files=[SDK_HOME/'@google/genai/package.json',SDK_HOME/'@google/genai/dist/node/index.mjs',SDK_HOME/'.package-lock.json']
    version=core.read_json(root/sdk_files[0])['version']
    if version!='2.21.0':
        raise core.PilotError('SDK_VERSION_CHANGED')
    code=[Path('research_plan/final_experiments')/n for n in ('rq1_llm_sdk_pilot.py','rq1_llm_sdk_bridge.mjs','test_rq1_llm_sdk_pilot.py','test_rq1_llm_sdk_bridge.mjs')]
    core.freeze_json(directory/'PILOT_BINDINGS.json',dict(created_at=core.now(),files=parent.snapshot(directory),
        implementation_sha256={p.as_posix():core.file_sha(root/p) for p in code+sdk_files},
        historical_files={p.as_posix():parent.snapshot(root/p) for p in (*old.HISTORY,old.OUTPUT)}))
    old.verify(root,directory)
    return directory


def sdk_call(root,body,config,base):
    try:
        completed=subprocess.run(['node',str(root/'research_plan/final_experiments/rq1_llm_sdk_bridge.mjs')],
            input=core.canonical(dict(body=body,baseUrl=base,model=config['model'])),
            text=True,encoding='utf-8',capture_output=True,timeout=75,cwd=root)
        result=json.loads(completed.stdout)
    except (OSError,ValueError,subprocess.TimeoutExpired):
        return dict(category='PROVIDER_TRANSPORT_ERROR',text='',probability=None,outcome_uncertain=True,
                    technical_detail='SDK_BRIDGE_RESULT_UNAVAILABLE',network_requests=None)
    classified=classify_sdk(result)
    if result.get('network_requests') and result.get('wire_request_sha256')!=core.digest(body):
        classified.update(category='PROVIDER_TRANSPORT_ERROR',probability=None,technical_detail='SDK_WIRE_SHA_MISMATCH')
    return classified


def execute(root,directory,call=None):
    old.verify(root,directory)
    frame,sample,membership=old.load_frozen_inputs(root)
    protocol=core.read_json(directory/'DIRECT_LLM_TECHNICAL_REVISION_FREEZE.json')
    config,_,base=gemini_config(root)
    if protocol['config']!=config:
        raise core.PilotError('FROZEN_CONFIG_CHANGED')
    auth=core.read_json(directory/'HUMAN_EXPORT_AUTHORIZATION.json')
    if auth['scope']!='SDK_VALIDATION_ONLY' or auth['full_test_authorized']:
        raise core.PilotError('SDK_AUTHORIZATION_INVALID')
    allowed=core.read_json(directory/'OUTBOUND_REQUEST_ALLOWLIST.json')
    position=0
    guard=ModelGuard()
    def checked(body):
        nonlocal position
        if position>=len(allowed) or core.digest(body) not in (allowed[position]['initial'],allowed[position]['repair']):
            raise core.PilotError('SDK_OUTBOUND_ALLOWLIST_REJECTED')
        result=guard.apply(call(body) if call else sdk_call(root,body,config,base))
        if result['category']==old.VALID or core.digest(body)==allowed[position]['repair']:
            position+=1
        return result
    return old.run_pilot(directory,frame,sample['rows'],protocol,membership,checked)


def reports(root,directory,update_root=True):
    old_report.write_reports(root,directory,update_root=False)
    state=core.read_json(directory/'PILOT_EXECUTION_MANIFEST.json')
    raw=[json.loads(line) for line in (directory/'direct_llm_validation_raw_outputs.jsonl').read_text(encoding='utf-8').splitlines()]
    versions=sorted({r['response']['model_version'] for r in raw if r['response'].get('model_version')})
    requests=[r['response'].get('network_requests') for r in raw]
    actual_calls=sum(requests) if requests and all(v is not None for v in requests) else None
    state.update(sdk_version='2.21.0',actual_network_requests=actual_calls,reported_model_versions=versions,
        model_policy='Known gateway metadata mismatch accepted for validation feasibility only; upstream model identity unverified',
        client_model_substitution=False,upstream_model_provenance_verified=False,
        prior_validation_gateway_calls=4,prior_gateway_calls=4)
    note=f'''## SDK Revision and Interpretation

Transport: @google/genai 2.21.0, retries disabled; same prompt/schema and 0/1/512/60s settings.
Requested model remains gemini-3.5-flash at api.shopaikey.com using the Gemini-specific key.
Reported model versions: {json.dumps(versions)}. Actual observed SDK network requests: {actual_calls}.
Both requested 3.5 and previously observed reported 3.7 are predeclared metadata labels
for this gateway-alias feasibility run. This does not verify the underlying model or
make these results official Gemini 3.5 benchmark evidence. No client-side model change.
Missing/unapproved metadata or within-run modelVersion drift is a technical stop before schema repair.
The same SDK request is hash-checked at the network boundary; no manual JSON fence stripping.

Earlier validation calls: v2=2, v4=2; both touched the first target. Those packages and
blocked v3 remain immutable. This is an explicitly requested SDK technical revision,
not a resume of their one-shot markers. All 100 targets and scoring rows are unchanged.
Original RQ1 remains CLOSED_IMMUTABLE. No held-out TEST exposure or full comparison.

Status: {state['status']}. Reason: {state['reason'] or 'NONE'}. Human verification required.
'''
    text=(directory/old_report.REPORT).read_text(encoding='utf-8').replace('Step 12L-V','Step 12L SDK')
    text=text.replace('No model/endpoint substitution, transport retry or performance-driven stopping.',
        'No client-side model/endpoint substitution, transport retry or performance-driven stopping.')
    text=text.replace('Model substitution = NO\n','Model substitution = NO BY CLIENT; UPSTREAM IDENTITY UNVERIFIED\n')
    text=text.replace('Prior gateway validation calls = 2 (historical, separate).',
        'Prior gateway validation calls = 4 (v2=2, v4=2; historical, separate).')
    text=text.replace('Both earlier pilot packages and the blocked v3 package remain byte-for-byte preserved.',
        'Retired test, validation v2, blocked v3 and executed v4 packages remain byte-for-byte preserved.')
    text=text.replace('Parent prompt SHA =','Parent technical protocol SHA =')
    text=text.replace('## Configuration and Execution',note+'\n## Configuration and Execution')
    for name in (REPORT,'PILOT_RESULTS.md',old_report.REPORT):
        (directory/name).write_text(text,encoding='utf-8')
    draft=(directory/'NEXT_REQUEST_DRAFT.md').read_text(encoding='utf-8')
    draft+='\nSDK revision: only a later explicit human request can authorize another run.\n'
    draft+='Keep requested alias vs reported modelVersion distinction; do not claim verified Gemini 3.5 provenance.\n'
    (directory/'NEXT_REQUEST_DRAFT.md').write_text(draft,encoding='utf-8')
    if update_root:
        (root/REPORT).write_text(text,encoding='utf-8')
        (root/'NEXT_REQUEST_DRAFT.md').write_text(draft,encoding='utf-8')
        path=root/'PIPELINE_PROGRESS.md'
        progress=path.read_text(encoding='utf-8')
        section=f'''<!-- STEP12LSDK:START -->
## Step 12L SDK Validation Pipeline

Status {state['status']}; reason {state['reason'] or 'NONE'}.
SDK 2.21.0; requested gemini-3.5-flash, reported {json.dumps(versions)}; provenance unverified.
Targets attempted {state['targets_attempted']}/100; valid {state['valid_targets']}; API dispatches {state['total_api_calls']}.
Original RQ1 CLOSED_IMMUTABLE; full TEST exposure ZERO. Human verify required.
Artifacts: {OUTPUT.as_posix()}.
<!-- STEP12LSDK:END -->'''
        if '<!-- STEP12LSDK:START -->' in progress:
            start=progress.index('<!-- STEP12LSDK:START -->')
            end=progress.index('<!-- STEP12LSDK:END -->',start)+len('<!-- STEP12LSDK:END -->')
            progress=progress[:start]+section+progress[end:]
        else:
            progress=progress.rstrip()+'\n\n'+section+'\n'
        path.write_text(progress,encoding='utf-8')
        (directory/'PIPELINE_PROGRESS.md').write_bytes(path.read_bytes())
    state['output_sha256']={p.name:core.file_sha(p) for p in directory.iterdir() if p.is_file() and p.name not in ('PILOT_EXECUTION_MANIFEST.json','PILOT_PACKAGE.zip')}
    core.write_json(directory/'PILOT_EXECUTION_MANIFEST.json',state)
    with zipfile.ZipFile(directory/'PILOT_PACKAGE.zip','w',compression=zipfile.ZIP_DEFLATED) as z:
        for p in sorted(directory.iterdir()):
            if p.is_file() and p.name!='PILOT_PACKAGE.zip':
                z.write(p,p.name)
    old.verify(root,directory)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('mode',choices=['prepare','execute','report'])
    args=parser.parse_args()
    root=Path(__file__).resolve().parents[2]
    directory=root/OUTPUT
    try:
        if args.mode!='report':
            directory=prepare(root)
        if args.mode=='prepare':
            print(core.canonical(dict(status='PREPARED_NO_CALLS',directory=str(directory),sample_sha=old.SAMPLE_SHA)))
            return 0
        if args.mode=='execute':
            execute(root,directory)
        reports(root,directory)
        state=core.read_json(directory/'PILOT_EXECUTION_MANIFEST.json')
        print(core.canonical({k:state[k] for k in ('status','reason','valid_targets','total_api_calls','actual_network_requests','full_test_exposure')}))
        return 0 if state['status']=='PASS' else 2
    except core.PilotError as exc:
        print(core.canonical(dict(status='BLOCKED',reason=str(exc))))
        return 2


if __name__=='__main__':
    raise SystemExit(main())
