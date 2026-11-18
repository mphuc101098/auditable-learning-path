"""Explicit model revision: validation-only Gemini 3.7 pilot; no historical mutation."""
import argparse
import copy
import json
import subprocess
import zipfile
from pathlib import Path
from research_plan.final_experiments import rq1_llm_sdk_pilot as previous

core=previous.core
old=previous.old
parent=previous.parent
MODEL='gemini-3.7-flash'
OUTPUT=Path('final_research/rq1_llm_baseline/pilot_validation_v6_gemini37')
REPORT='STEP_12L_GEMINI37_VALIDATION_PIPELINE_REPORT.md'


def configuration(root):
    config,key,base=previous.gemini_config(root)
    config=copy.deepcopy(config)
    config.update(env_model_before_override=config['model'],model=MODEL,
                  model_selection='Explicit human-approved revision override; ENV unchanged')
    return config,key,base


def classify(raw):
    result=previous.classify_sdk(raw)
    version=result.get('model_version')
    if result['category'] not in old.TECHNICAL and version!=MODEL:
        result.update(category='PROVIDER_TRANSPORT_ERROR',probability=None,
                      technical_detail='EXPECTED_GEMINI37_METADATA')
    result['requested_reported_model_mismatch']=version is not None and version!=MODEL
    return result


def checked_result(body,raw):
    result=classify(raw)
    if raw.get('network_requests') and (not raw.get('wire_body_verified') or raw.get('wire_request_sha256')!=core.digest(body)):
        result.update(category='PROVIDER_TRANSPORT_ERROR',probability=None,technical_detail='WIRE_CONTRACT_NOT_VERIFIED')
    return result


def verify(root,directory):
    old.verify(root,root/old.OUTPUT)
    old.verify(root,root/previous.OUTPUT)
    old.verify(root,directory)


def prepare(root,output=None):
    old.verify(root,root/old.OUTPUT)
    old.verify(root,root/previous.OUTPUT)
    config,_,_=configuration(root)
    frame,sample,_=old.load_frozen_inputs(root)
    directory=Path(output) if output else root/OUTPUT
    if (directory/'PILOT_BINDINGS.json').exists():
        verify(root,directory)
        if core.read_json(directory/'DIRECT_LLM_TECHNICAL_REVISION_FREEZE.json')['config']!=config:
            raise core.PilotError('FROZEN_CONFIG_CHANGED')
        return directory
    if directory.exists() and any(directory.iterdir()):
        raise core.PilotError('EXISTING_UNBOUND_REVISION')
    protocol=copy.deepcopy(core.read_json(root/previous.OUTPUT/'DIRECT_LLM_TECHNICAL_REVISION_FREEZE.json'))
    prior_sha=protocol.pop('protocol_sha256')
    protocol.update(version='rq1-direct-llm-gemini37-validation-6.0.0',created_at=core.now(),config=config,
        parent_protocol_sha256=prior_sha,reported_version_allowlist=[MODEL],
        version_policy='Require gemini-3.7-flash metadata on every successful candidate; missing/different metadata stops before schema repair. Upstream identity remains unverified.',
        model_claim='Gateway-requested gemini-3.7-flash with matching reported metadata; not independently verified official Google provenance',
        model_revision=dict(previous_requested_model='gemini-3.5-flash',requested_model=MODEL,
            explicitly_approved=True,reason='Provider availability; successful isolated 3.7 structured probe, not prediction accuracy'),
        prior_validation_exposure='v2=2, v4=2, v5=1 gateway calls, all on the first frozen validation target; preserve all results',
        user_authorization='User said ok lam di after proposal to freeze 3.7 and run only 100 validation targets',
        prompt_semantic_change=False,accuracy_driven_tuning=False)
    protocol['protocol_sha256']=core.digest(protocol)
    allowed=[]
    for row in sample['rows']:
        payload=core.target_payload(frame,row)
        allowed.append(dict(target_interaction_id=row['target_interaction_id'],
            initial=core.digest(core.make_request_body(protocol,payload)),
            repair=core.digest(core.make_request_body(protocol,payload,True))))
    if allowed!=core.read_json(root/previous.OUTPUT/'OUTBOUND_REQUEST_ALLOWLIST.json'):
        raise core.PilotError('PROMPT_OR_SAMPLE_CHANGED')
    directory.mkdir(parents=True,exist_ok=True)
    for name in ('PILOT_SAMPLE_FREEZE.json','PILOT_SAMPLE_FREEZE.csv','MODEL_INPUTS.jsonl','LLM_HISTORY_LEAKAGE_AUDIT.md'):
        (directory/name).write_bytes((root/previous.OUTPUT/name).read_bytes())
    core.freeze_json(directory/'DIRECT_LLM_TECHNICAL_REVISION_FREEZE.json',protocol)
    (directory/'DIRECT_LLM_TECHNICAL_REVISION_FREEZE.md').write_text(
        '# Explicit Gemini 3.7 Validation Revision\n\nFrozen before inference; same sample, prompt, schema and decoding.\n\n```json\n'+json.dumps(protocol,indent=2)+'\n```\n',encoding='utf-8')
    core.freeze_json(directory/'OUTBOUND_REQUEST_ALLOWLIST.json',allowed)
    core.freeze_json(directory/'HUMAN_EXPORT_AUTHORIZATION.json',dict(status='APPROVED',scope='GEMINI37_VALIDATION_ONLY',
        request_text='ok lam di',context='Approval of explicit 3.7 revision and 100-target validation pilot only',
        provider_hostname=config['provider_hostname'],requested_model=MODEL,sample_rows_sha256=old.SAMPLE_SHA,
        max_targets=100,max_learners=10,full_test_authorized=False,upstream_identity_verified=False,
        allowed=['relative sequence order','opaque skill identifiers','strictly historical outcomes','target skill identifier'],
        forbidden=['learner identifiers','PII','target or future outcomes','question content/options/keys','BKT/PFA/prior output','Graph','WebDev']))
    names=['rq1_llm_37_pilot.py','rq1_llm_37_bridge.mjs','test_rq1_llm_37_pilot.py','test_rq1_llm_37_bridge.mjs',
           'rq1_llm_sdk_pilot.py','rq1_llm_env_pilot.py','rq1_llm_env_report.py']
    code=[Path('research_plan/final_experiments')/n for n in names]
    sdk_files=[previous.SDK_HOME/p for p in ('@google/genai/package.json','@google/genai/dist/node/index.mjs','.package-lock.json')]
    if core.read_json(root/sdk_files[0])['version']!='2.21.0':
        raise core.PilotError('SDK_VERSION_CHANGED')
    core.freeze_json(directory/'PILOT_BINDINGS.json',dict(created_at=core.now(),files=parent.snapshot(directory),
        implementation_sha256={p.as_posix():core.file_sha(root/p) for p in code+sdk_files},
        historical_files={p.as_posix():parent.snapshot(root/p) for p in (*old.HISTORY,old.OUTPUT,previous.OUTPUT)}))
    verify(root,directory)
    return directory


def provider_call(root,body,config,base):
    packet=dict(body=body,model=MODEL,envModel=config['env_model_before_override'],baseUrl=base)
    try:
        completed=subprocess.run(['node',str(root/'research_plan/final_experiments/rq1_llm_37_bridge.mjs')],
            input=core.canonical(packet),text=True,encoding='utf-8',capture_output=True,timeout=75,cwd=root)
        return checked_result(body,json.loads(completed.stdout))
    except (OSError,ValueError,subprocess.TimeoutExpired):
        return dict(category='PROVIDER_TRANSPORT_ERROR',text='',probability=None,outcome_uncertain=True,
                    technical_detail='SDK_BRIDGE_RESULT_UNAVAILABLE',network_requests=None)


def execute(root,directory,call=None):
    verify(root,directory)
    frame,sample,membership=old.load_frozen_inputs(root)
    protocol=core.read_json(directory/'DIRECT_LLM_TECHNICAL_REVISION_FREEZE.json')
    config,_,base=configuration(root)
    if protocol['config']!=config:
        raise core.PilotError('FROZEN_CONFIG_CHANGED')
    auth=core.read_json(directory/'HUMAN_EXPORT_AUTHORIZATION.json')
    if auth['status']!='APPROVED' or auth['scope']!='GEMINI37_VALIDATION_ONLY' or auth['full_test_authorized']:
        raise core.PilotError('HUMAN_AUTHORIZATION_INVALID')
    allowed=core.read_json(directory/'OUTBOUND_REQUEST_ALLOWLIST.json')
    position=0
    def checked(body):
        nonlocal position
        sha=core.digest(body)
        if position>=len(allowed) or sha not in (allowed[position]['initial'],allowed[position]['repair']):
            raise core.PilotError('OUTBOUND_VALIDATION_HASH_REJECTED')
        result=call(body) if call else provider_call(root,body,config,base)
        if result['category']==old.VALID or sha==allowed[position]['repair']:
            position+=1
        return result
    return old.run_pilot(directory,frame,sample['rows'],protocol,membership,checked)


def reports(root,directory,update_root=True):
    verify(root,directory)
    previous.old_report.write_reports(root,directory,update_root=False)
    state=core.read_json(directory/'PILOT_EXECUTION_MANIFEST.json')
    raw=[json.loads(line) for line in (directory/'direct_llm_validation_raw_outputs.jsonl').read_text(encoding='utf-8').splitlines()]
    counts=[r['response'].get('network_requests') for r in raw]
    versions=sorted({r['response']['model_version'] for r in raw if r['response'].get('model_version')})
    actual=sum(counts) if counts and all(n is not None for n in counts) else None
    for row in raw:
        result=row['response']
        if result.get('network_requests') and (not result.get('wire_body_verified') or result.get('wire_request_sha256')!=row['request_sha256']):
            raise core.PilotError('POST_RUN_WIRE_AUDIT_FAILED')
        if result['category'] not in old.TECHNICAL and result.get('model_version')!=MODEL:
            raise core.PilotError('POST_RUN_MODEL_AUDIT_FAILED')
    state.update(sdk_version='2.21.0',actual_network_requests=actual,reported_model_versions=versions,
        prior_gateway_calls=5,prior_validation_gateway_calls=5,model_revision_explicit=True,
        model_substitution=True,in_run_model_substitution=False,upstream_model_provenance_verified=False)
    note=f'''## Explicit Revision and Interpretation

Explicit model revision: gemini-3.5-flash -> gemini-3.7-flash, approved before inference.
No in-run model fallback. ENV remains unchanged; the freeze binds this explicit override.
SDK 2.21.0; Gemini-specific key and endpoint; one HTTP attempt per dispatch.
Reported model versions: {json.dumps(versions)}. Actual observed HTTP requests: {actual}.
Every successful candidate requires matching 3.7 metadata; missing/other metadata stops.
Matching gateway metadata does not independently establish official Google model provenance.
All 100 validation target payloads and initial/repair body hashes equal the prior freeze.
Only requested model and revision/provenance metadata changed. No refit or prompt tuning.
Earlier research validation calls: v2=2, v4=2, v5=1, all on the first validation target.
The isolated 3.7 synthetic format probe was separate, with no learner data or scoring use.
This is a new authorized validation run, not replay of an interrupted run marker.

'''
    text=(directory/previous.old_report.REPORT).read_text(encoding='utf-8')
    text=text.replace('# Step 12L-V - Existing ENV Endpoint Validation Pilot','# Step 12L - Gemini 3.7 Validation Pilot')
    text=text.replace('## Configuration and Execution',note+'## Configuration and Execution')
    text=text.replace('No model/endpoint substitution, transport retry or performance-driven stopping.',
        'No in-run model/endpoint substitution, transport retry or performance-driven stopping.')
    text=text.replace('Model substitution = NO\n','Model substitution = EXPLICIT PRE-RUN REVISION TO 3.7; NONE DURING RUN\n')
    text=text.replace('Prior gateway validation calls = 2 (historical, separate).','Prior gateway validation calls = 5 (v2=2, v4=2, v5=1; historical, separate).')
    text=text.replace('Both earlier pilot packages and the blocked v3 package remain byte-for-byte preserved.',
        'Retired test, v2, blocked v3, v4 and v5 packages remain byte-for-byte preserved.')
    text=text.replace('Parent prompt SHA =','Parent technical protocol SHA =')
    for name in (REPORT,'PILOT_RESULTS.md',previous.old_report.REPORT):
        (directory/name).write_text(text,encoding='utf-8')
    draft=(directory/'NEXT_REQUEST_DRAFT.md').read_text(encoding='utf-8')
    draft+='\nExplicit revision requests 3.7. Keep gateway provenance caveats and preserve all earlier runs.\nNo additional external calls or held-out test are authorized by this generated draft.\n'
    (directory/'NEXT_REQUEST_DRAFT.md').write_text(draft,encoding='utf-8')
    if update_root:
        (root/REPORT).write_text(text,encoding='utf-8')
        (root/'NEXT_REQUEST_DRAFT.md').write_text(draft,encoding='utf-8')
        path=root/'PIPELINE_PROGRESS.md'
        progress=path.read_text(encoding='utf-8')
        section=f'''<!-- STEP12L37:START -->
## Step 12L Gemini 3.7 Validation Revision

Status {state['status']}; reason {state['reason'] or 'NONE'}.
Requested {MODEL}; reported {json.dumps(versions)}; upstream identity unverified.
Targets attempted {state['targets_attempted']}/100; valid {state['valid_targets']}; HTTP requests {actual}.
Original RQ1 CLOSED_IMMUTABLE. Full TEST exposure ZERO. Human verify required.
Artifacts: {OUTPUT.as_posix()}.
<!-- STEP12L37:END -->'''
        if '<!-- STEP12L37:START -->' in progress:
            start=progress.index('<!-- STEP12L37:START -->')
            end=progress.index('<!-- STEP12L37:END -->',start)+len('<!-- STEP12L37:END -->')
            progress=progress[:start]+section+progress[end:]
        else:
            progress=progress.rstrip()+'\n\n'+section+'\n'
        path.write_text(progress,encoding='utf-8')
        (directory/'PIPELINE_PROGRESS.md').write_bytes(path.read_bytes())
    state['output_sha256']={p.name:core.file_sha(p) for p in directory.iterdir() if p.is_file() and p.name not in ('PILOT_EXECUTION_MANIFEST.json','PILOT_PACKAGE.zip')}
    core.write_json(directory/'PILOT_EXECUTION_MANIFEST.json',state)
    with zipfile.ZipFile(directory/'PILOT_PACKAGE.zip','w',compression=zipfile.ZIP_DEFLATED) as z:
        for path in sorted(directory.iterdir()):
            if path.is_file() and path.name!='PILOT_PACKAGE.zip':
                z.write(path,path.name)
    verify(root,directory)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('mode',choices=['prepare','execute','report'])
    args=parser.parse_args()
    root=Path(__file__).resolve().parents[2]
    try:
        directory=prepare(root) if args.mode!='report' else root/OUTPUT
        if args.mode=='prepare':
            print(core.canonical(dict(status='PREPARED_NO_CALLS',requested_model=MODEL,sample_sha=old.SAMPLE_SHA)))
            return 0
        if args.mode=='execute':
            execute(root,directory)
        reports(root,directory)
        state=core.read_json(directory/'PILOT_EXECUTION_MANIFEST.json')
        print(core.canonical({k:state[k] for k in ('status','reason','valid_targets','actual_network_requests','full_test_exposure')}))
        return 0 if state['status']=='PASS' else 2
    except core.PilotError as exc:
        print(core.canonical(dict(status='BLOCKED',reason=str(exc))))
        return 2


if __name__=='__main__':
    raise SystemExit(main())
