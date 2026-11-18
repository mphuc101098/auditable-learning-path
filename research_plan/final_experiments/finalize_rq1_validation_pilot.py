"""Local-only post-execution diagnosis; does not alter any execution-bound source or call APIs."""
import json
import zipfile
from pathlib import Path

from research_plan.final_experiments import rq1_llm_pilot as core
from research_plan.final_experiments.rq1_llm_validation_pilot import OUTPUT, OLD, REPORT, verify_preserved


def finalize(root):
    directory=root/OUTPUT
    verify_preserved(root,directory)
    state=core.read_json(directory/'PILOT_EXECUTION_MANIFEST.json')
    raw=[json.loads(line) for line in (directory/'direct_llm_pilot_raw_outputs.jsonl').read_text(encoding='utf-8').splitlines()]
    if state['status']!='PARTIAL' or state['total_api_calls']!=2 or state['valid_targets']!=0:
        raise core.PilotError('POST_EXECUTION_DIAGNOSIS_STATE_UNEXPECTED')
    if len(raw)!=2 or not all('Gemini 3.5 Flash is no longer available.' in item['response'].get('text','') for item in raw):
        raise core.PilotError('MODEL_UNAVAILABLE_EVIDENCE_NOT_PRESENT')
    calls=[json.loads(line) for line in (directory/'CALL_ATTEMPTS.jsonl').read_text().splitlines()]
    sample=core.read_json(directory/'PILOT_SAMPLE_FREEZE.json')
    protocol=core.read_json(directory/'DIRECT_LLM_PROMPT_FREEZE.json')
    payloads={row['target_interaction_id']:row['model_input'] for row in
              (json.loads(line) for line in (directory/'MODEL_INPUTS.jsonl').read_text().splitlines())}
    split=core.read_json(root/'final_research/rq1/split_manifest.json')['learner_ids']
    target=sample['rows'][0]
    if target['learner_id'] not in split['validation'] or target['learner_id'] in split['test']:
        raise core.PilotError('POST_EXECUTION_SOURCE_NOT_VALIDATION')
    for retry,event in enumerate(calls):
        body=core.make_request_body(protocol,payloads[target['target_interaction_id']],retry=bool(retry))
        if event['request_sha256']!=core.digest(body) or raw[retry]['request_sha256']!=event['request_sha256']:
            raise core.PilotError('POST_EXECUTION_REQUEST_SHA_MISMATCH')
    diagnosis=dict(classification='PROVIDER_REPORTED_MODEL_UNAVAILABLE',
        evidence_source='actual gateway response, not an independently verified Google model retirement notice',
        provider_hostname=protocol['config']['provider_hostname'],requested_model=protocol['config']['model'],
        observed_message='Gemini 3.5 Flash is no longer available.',api_attempts=2,
        distinct_validation_targets_dispatched=1,valid_probabilities=0,unattempted_targets=99,
        model_version_returned=False,token_usage_returned=False,estimated_cost='NOT_COMPUTED',
        stop_reason=state['reason'],prompt_changed=False,model_changed=False,additional_calls_authorized=False,
        old_test_sample_calls=0,final_test_llm_exposure={'learners':0,'interactions':0},
        outbound_request_hashes_verified=True,raw_outputs_sha256=core.file_sha(directory/'direct_llm_pilot_raw_outputs.jsonl'))
    core.write_json(directory/'POST_EXECUTION_DIAGNOSIS.json',diagnosis)
    addendum='''### Post-execution technical diagnosis

The configured gateway `api.shopaikey.com` returned **"Gemini 3.5 Flash is no longer
available."** for both the initial call and the one frozen schema-only retry.
This is a provider-reported availability failure, not evidence of poor learner
modeling, a bad probability, or a confirmed global Google model retirement.
The response also suggested a different model; that untrusted suggestion was not
executed. The frozen model/prompt/schema remain unchanged.

- One validation target dispatched twice; 99 targets never dispatched.
- Valid probabilities: 0. AUC/LogLoss/Brier/RMSE/accuracy and paired comparison: NOT COMPUTED.
- API latency: 1379.980 ms and 1165.841 ms; mean 1272.9105 ms.
- Token usage/model-version metadata: NOT AVAILABLE. Estimated cost: NOT_COMPUTED.
- Stop: INVALID_RATE_EXCEEDS_10_PERCENT (1 invalid / 1 completed target).
- Outbound request hashes match the initial and repair bodies for the first validation target.
- Old test sample calls: 0; final test LLM exposure: 0 learners / 0 interactions.

No further call, alternative model, prompt repair or accuracy-driven optimization
is performed. Any availability/configuration correction requires a separately
authorized technical protocol revision and new validation freeze.
'''
    (directory/'POST_EXECUTION_DIAGNOSIS.md').write_text('# Post-Execution Diagnosis\n\n'+addendum,encoding='utf-8')
    for path in (directory/REPORT,root/REPORT):
        text=path.read_text(encoding='utf-8')
        if '### Post-execution technical diagnosis' not in text:
            text=text.replace('## 14. Limitations',addendum+'\n## 14. Limitations')
        path.write_text(text,encoding='utf-8')
    results=directory/'PILOT_RESULTS.md'
    text=results.read_text(encoding='utf-8')
    if '### Post-execution technical diagnosis' not in text:
        results.write_text(text+'\n'+addendum,encoding='utf-8')
    next_request='''# STEP 12M - REVISE AND RE-FREEZE DIRECT LLM BASELINE PROTOCOL

Status: DRAFT ONLY - DO NOT EXECUTE

Step 12L validation-v2 stopped after two provider calls for one validation target.
The gateway reported Gemini 3.5 Flash unavailable, returned no probability and no
token usage. This is technical unavailability, not an accuracy result.

Human decision needed: restore access to the frozen model or explicitly approve a
different available model/provider under a new versioned VALIDATION-only protocol.
Do not automatically follow the gateway's suggested replacement. No availability
probe or additional call is authorized by this draft.

Preserve retired test-v1 and stopped validation-v2 sample, prompt, raw replies,
request hashes and logs. No replacement based on scores, no probability imputation,
no silent reruns, and no prompt optimization by validation correctness. If model or
configuration changes, re-freeze before calling. Disclose the one validation target
already transmitted; the other 99 were not dispatched. Keep the allowed input
fields and model-semantic fairness statement unchanged.

Only after a successful validation feasibility pilot and separate human approval
may a one-shot full held-out protocol be proposed with context/cost preflight,
paired learner bootstrap, missing-output rules and multiplicity controls.

OLD TEST PILOT SAMPLE: RETIRED_BEFORE_EXECUTION; API CALLS = 0
NEW PILOT SOURCE: VALIDATION
FINAL TEST LLM EXPOSURE: 0 learners / 0 interactions
HUMAN VERIFY REQUIRED: YES
FULL TEST EXECUTION: NOT AUTHORIZED
'''
    (root/'NEXT_REQUEST_DRAFT.md').write_text(next_request,encoding='utf-8')
    progress=root/'PIPELINE_PROGRESS.md'
    text=progress.read_text(encoding='utf-8')
    start=text.index('<!-- STEP12L:START -->')
    end=text.index('<!-- STEP12L:END -->',start)
    section=text[start:end]
    note='Gateway reports frozen model unavailable; 2 API calls / 1 validation target, 0 valid predictions. Remaining 99 targets not dispatched. No model switch.\n'
    if note not in section:
        section+='\n'+note
    progress.write_text(text[:start]+section+text[end:],encoding='utf-8')
    for name in ('PIPELINE_PROGRESS.md','NEXT_REQUEST_DRAFT.md'):
        (directory/name).write_bytes((root/name).read_bytes())
    state.update(provider_failure_classification=diagnosis['classification'],
                 distinct_validation_targets_dispatched=1,unattempted_targets=99,
                 final_test_llm_exposure={'learners':0,'interactions':0},outbound_request_hashes_verified=True)
    state['output_sha256']={p.name:core.file_sha(p) for p in directory.iterdir() if p.is_file()
        and p.name not in ('PILOT_EXECUTION_MANIFEST.json','PILOT_PACKAGE.zip')}
    core.write_json(directory/'PILOT_EXECUTION_MANIFEST.json',state)
    with zipfile.ZipFile(directory/'PILOT_PACKAGE.zip','w',compression=zipfile.ZIP_DEFLATED) as archive:
        for p in sorted(directory.iterdir()):
            if p.is_file() and p.name!='PILOT_PACKAGE.zip':
                archive.write(p,p.name)
        for name in ('RETIREMENT.json','RETIREMENT.md'):
            archive.write(root/OLD/name,'retired_test_receipts/'+name)
    verify_preserved(root,directory)
    print(core.canonical(diagnosis))


if __name__=='__main__':
    finalize(Path(__file__).resolve().parents[2])
