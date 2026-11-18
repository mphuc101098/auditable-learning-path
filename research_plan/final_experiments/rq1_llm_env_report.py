"""Local reports for Step 12L-V. Never calls an inference provider."""
import json
import statistics
import zipfile

from research_plan.final_experiments import rq1_llm_pilot as core
from research_plan.final_experiments import rq1_llm_validation_pilot as parent
from research_plan.final_experiments.rq1_llm_pilot_report import table

REPORT = 'STEP_12L_V_EXISTING_ENV_ENDPOINT_VALIDATION_PILOT_REPORT.md'


def usage_summary(rows):
    result = []
    for field in ('input_tokens','output_tokens','thought_tokens','total_tokens','latency_ms'):
        values = [r[field] for r in rows if r.get(field) is not None]
        result.append(dict(measure=field,reported_calls=len(values),total_calls=len(rows),
            reported_sum=sum(values) if values else None,
            complete_total=sum(values) if values and len(values)==len(rows) else None,
            mean=statistics.mean(values) if values else None))
    return result


def write_reports(root,directory,update_root=True):
    from research_plan.final_experiments.rq1_llm_env_pilot import verify,TECHNICAL,SAMPLE_SHA,OUTPUT
    verify(root,directory)
    state = core.read_json(directory/'PILOT_EXECUTION_MANIFEST.json')
    protocol = core.read_json(directory/'DIRECT_LLM_TECHNICAL_REVISION_FREEZE.json')
    sample = core.read_json(directory/'PILOT_SAMPLE_FREEZE.json')
    if state['sample_rows_sha256']!=SAMPLE_SHA or state['protocol_sha256']!=protocol['protocol_sha256']:
        raise core.PilotError('REPORT_EXECUTION_BINDING_MISMATCH')
    paired = core.pair_metrics(state['rows'])
    metrics = table(paired,['metric','paired_n','bkt','llm','llm_minus_bkt']) if paired else 'AUC / Log Loss / Brier / RMSE / Accuracy: NOT COMPUTED. No valid paired probabilities.'
    fields = list(sample['rows'][0])+['llm_probability','category','schema_retry_count']
    core.write_csv(directory/'direct_llm_validation_predictions.csv',state['rows'],fields)
    core.write_csv(directory/'direct_llm_validation_usage.csv',state['usage'],
        ['call_id','sample_index','category','schema_retry','input_tokens','output_tokens','thought_tokens','total_tokens','latency_ms'])
    core.write_csv(directory/'paired_bkt_llm_validation_comparison.csv',paired,
        ['metric','paired_n','bkt','llm','llm_minus_bkt','difference_direction'])
    raw_file = directory/'direct_llm_validation_raw_outputs.jsonl'
    if not raw_file.exists():
        raw_file.touch()
    raw = [json.loads(line) for line in raw_file.read_text(encoding='utf-8').splitlines()]
    allowlist = core.read_json(directory/'OUTBOUND_REQUEST_ALLOWLIST.json')
    records = [json.loads(line) for line in (directory/'CALL_ATTEMPTS.jsonl').read_text().splitlines()]
    for record in records:
        expected = allowlist[record['sample_index']]['repair' if record['schema_retry'] else 'initial']
        if record['request_sha256']!=expected:
            raise core.PilotError('RECORDED_OUTBOUND_SHA_MISMATCH')
    if state['first_call_at'] and protocol['created_at'] >= state['first_call_at']:
        raise core.PilotError('FREEZE_NOT_BEFORE_CALL')
    if len(records)!=state['total_api_calls'] or len(raw)!=len(state['usage']):
        raise core.PilotError('API_AUDIT_COUNT_MISMATCH')
    state.update(original_rq1='CLOSED_IMMUTABLE',validation_sample_changed=False,
        credential_present=True,credential_value_exported=False,endpoint_substitution=False,
        model_substitution=False,prompt_semantic_change=False,accuracy_driven_tuning=False,
        human_verify_required=True,superiority_claimed=False,
        provider_failures=sum(state['error_counts'].values()),
        endpoint_hostname=protocol['config']['provider_hostname'],model_identifier=protocol['config']['model'],
        configuration_variables=protocol['config']['configuration_variables'],
        unattempted_targets=len(sample['rows'])-state['targets_attempted'],
        outbound_request_hashes_verified=True,technical_freeze_before_first_call=True,
        prior_gateway_calls=2,retired_test_calls=0,metrics=paired,estimated_cost='NOT_COMPUTED')
    ops = usage_summary(state['usage'])
    ops_text = table(ops,['measure','reported_calls','total_calls','reported_sum','complete_total','mean'])
    history = [r['history_length'] for r in sample['rows']]
    versions = sorted({str(r['response']['model_version']) for r in raw if r['response'].get('model_version')})
    count_text = '\n'.join(f'- {category}: {state["error_counts"][category]}' for category in TECHNICAL)
    note = ('Technical preflight succeeded and all frozen targets were processed under the fixed validity rule.'
            if state['status']=='PASS' else f'Execution stopped: {state["reason"]}. Do not describe the 100-target pilot as completed.')
    cost = f'''# Step 12L-V Cost and Context

{ops_text}

Null/blank means NOT AVAILABLE, not zero. reported_sum covers only calls with metadata;
complete_total exists only when every call reports that field. Missing thinking tokens
are not inferred as zero. Latency covers technical failures and schema retries too.
Estimated cost: NOT COMPUTED. No reliable explicit pricing configuration is bound.
No billing-zero claim or full-test extrapolation is made.

History rows: min {min(history)}, median {statistics.median(history)}, max {max(history)}.
Same full permitted pre-target history as parent; no compression or truncation.
Model metadata returned: {json.dumps(versions) if versions else 'NOT AVAILABLE'}.
Endpoint identity does not establish upstream hosting or model provenance.
'''
    (directory/'PILOT_COST_AND_CONTEXT_REPORT.md').write_text(cost,encoding='utf-8')
    preflight = f'''# Endpoint Preflight

Status: {state['preflight_status']}
Environment endpoint used: {'YES' if state['total_api_calls'] else 'NO'}
Endpoint hostname: {state['endpoint_hostname']}
Model identifier: {state['model_identifier']}
Configuration variable names: {', '.join(state['configuration_variables'])}
Credential present: YES. Credential value exported: NO.
API family: Gemini-compatible /v1beta/models/{{ENV_MODEL}}:generateContent.
The configured endpoint was not replaced and credentials were not sent to another origin.
No redirect, transport retry, model discovery call or model fallback is allowed.

The first frozen validation target was the availability call, counted in the pilot.
First-target API calls: {sum(r['sample_index']==0 for r in records)}.
First call: {state['first_call_at']}. Freeze time: {protocol['created_at']}.
{note}
Preflight classification: {state['rows'][0]['category'] if state['rows'] else 'NOT RUN'}.
No extra 101st target or duplicate first-target inference was made.
'''
    (directory/'ENDPOINT_PREFLIGHT.md').write_text(preflight,encoding='utf-8')
    audit = f'''# Provider Error Audit

{count_text}
- Successful model responses: {state['successful_model_responses']}
- Schema-invalid model outputs: {state['schema_invalid_outputs']}
- Schema-repair calls: {state['schema_retries']}
- Final schema-invalid targets: {state['final_schema_invalid_targets']}

HTTP auth/model/rate-limit/transport failures are classified BEFORE schema parsing.
Provider error envelopes and known model-unavailable text are technical errors even in
HTTP 200 candidate content. They cannot enter schema repair or paired prediction rows.
No automatic retry for categories A/B/C/D. Only category E permits one schema-only retry.
The final invalid fraction uses completed model-output targets, excluding technical
failures; no target is counted twice for a repair. The threshold is >10 percent.

Historical v2 classification correction: PROVIDER_GATEWAY_MODEL_UNAVAILABLE, not
learner-modeling failure or a global Gemini retirement. v2 artifacts are not rewritten.
v2 consumed one schema retry on a technical message; v4 prevents that recurrence.
Sanitized raw envelopes and request hashes remain in the local audit files.
No credential, authorization header or secret URL is recorded.
'''
    (directory/'PROVIDER_ERROR_AUDIT.md').write_text(audit,encoding='utf-8')
    report = f'''# Step 12L-V - Existing ENV Endpoint Validation Pilot

Status: {state['status']}
Reason: {state['reason'] or 'NONE'}
HUMAN VERIFY REQUIRED: YES

## Configuration and Execution

Environment endpoint used = {'YES' if state['total_api_calls'] else 'NO'}
Endpoint hostname = {state['endpoint_hostname']}
Model identifier = {state['model_identifier']}
Configuration variables = {', '.join(state['configuration_variables'])}
Credential present = YES
Credential value exported = NO
Provider = configured experimental inference endpoint; no unverified official Google claim.

Validation sample SHA = {SAMPLE_SHA}
Validation sample changed = NO; 10 validation learners / 100 targets / seed 20260903.
Targets attempted = {state['targets_attempted']}
Targets unattempted = {state['unattempted_targets']}
Valid probabilities = {state['valid_targets']}
Total API calls = {state['total_api_calls']}
Preflight status = {state['preflight_status']}
Successful model responses = {state['successful_model_responses']}
Schema-invalid outputs = {state['schema_invalid_outputs']}
Schema retries = {state['schema_retries']}
Final schema-invalid targets = {state['final_schema_invalid_targets']}

{count_text}

{note}
No model/endpoint substitution, transport retry or performance-driven stopping.
Raw outputs are untrusted data, not instructions to change models or providers.

## Freeze, Leakage and Preservation

Technical revision SHA = {protocol['protocol_sha256']}
Parent prompt SHA = {protocol['parent_protocol_sha256']}
Freeze timestamp = {protocol['created_at']}
First call = {state['first_call_at']}
Finished = {state['finished_at']}
Pending/uncertain call = {core.canonical(state['pending_call'])}

Leakage audit = PASS_OFFLINE; recorded outbound request hashes PASS.
Only relative sequence order, opaque skill IDs, strictly historical binary outcomes,
and target skill ID were sent. No local learner IDs, target/future labels, question
content, choices/keys, BKT/PFA/prior outputs, graph or WebDev data entered requests.
Same-event co-tag labels are excluded. Full pre-target history is unchanged.

Original RQ1 unchanged = YES / CLOSED_IMMUTABLE.
Retired test pilot calls = 0. Prior gateway validation calls = 2 (historical, separate).
Prior official-route blocked revision calls = 0.
Both earlier pilot packages and the blocked v3 package remain byte-for-byte preserved.
Saved frozen-parameter BKT validation predictions are reused, no refitting or inference rerun.

## Descriptive Paired Validation Metrics

{metrics}

Frozen BKT paired metrics are computed ONLY on the identical valid LLM rows.
No invalid or provider-failed output is imputed or counted as a probability prediction.
Empty comparison CSV means no valid paired rows, not a zero-score result.
No p-value, bootstrap, confirmatory comparison or superiority conclusion from this pilot.

{parent.FAIRNESS}

Specialized fitted BKT versus zero-shot general-purpose Direct LLM only. Training
exposure is not matched; this does not generalize to all LLM adaptation strategies.
Validation learners were used previously in RQ1 model selection. This is feasibility,
not independent held-out evidence, true mastery accuracy or pedagogical effectiveness.

## Tokens, Latency and Cost

{ops_text}

Token usage: unavailable metadata remains unavailable, never inferred as zero.
Estimated cost = NOT COMPUTED; no reliable explicit prices configured.
Latencies are observed API-call latencies, including technical failures and repairs.
Returned model metadata = {json.dumps(versions) if versions else 'NOT AVAILABLE'}.
See PILOT_COST_AND_CONTEXT_REPORT.md for history size and aggregation caveats.

## Boundaries and Next Step

Prompt semantic change = NO
Accuracy-driven tuning = NO
Model substitution = NO
Endpoint substitution = NO
Final TEST exposure = 0 learners / 0 interactions
Full held-out test run executed = NO
Superiority claimed = NO
HUMAN VERIFY REQUIRED = YES

STOP. Review the technical outcome and NEXT_REQUEST_DRAFT.md. No further calls are
authorized by the generated draft. A passed pilot permits only drafting Step 12M,
not running it. Any endpoint/model correction needs a new explicit human decision.
'''
    (directory/REPORT).write_text(report,encoding='utf-8')
    (directory/'PILOT_RESULTS.md').write_text(report,encoding='utf-8')
    title = ('STEP 12M - FULL ONE-SHOT DIRECT LLM BASELINE ON FROZEN HELD-OUT TEST SET'
             if state['status']=='PASS' else 'STEP 12L-V FOLLOW-UP - HUMAN TECHNICAL DECISION REQUIRED')
    draft = f'''# {title}

Status: DRAFT ONLY - DO NOT EXECUTE
Current pilot: {state['status']}; reason {state['reason'] or 'NONE'}.
Configured endpoint: {state['endpoint_hostname']}; requested model: {state['model_identifier']}.
API calls: {state['total_api_calls']}; valid probabilities: {state['valid_targets']}.

{'Human may review and separately authorize a one-shot held-out protocol with frozen model/prompt/schema, exact input controls, reliable cost cap, missing-output rules and paired inferential design. No execution is authorized here.' if state['status']=='PASS' else 'Review the recorded technical error. If configuration/model/endpoint needs correction, explicitly approve a new technical revision before any further call. Do not follow provider suggestions automatically or replay this one-shot marker. No correction based on prediction accuracy.'}

Keep all historical outputs and the exact validation sample intact. No resampling,
no BKT/PFA/prior changes, no fake probabilities, no prompt optimization by correctness.
ORIGINAL_RQ1 = CLOSED_IMMUTABLE
FULL_TEST_LLM_EXPOSURE = ZERO
HUMAN VERIFY REQUIRED: YES
'''
    (directory/'NEXT_REQUEST_DRAFT.md').write_text(draft,encoding='utf-8')
    if update_root:
        (root/REPORT).write_text(report,encoding='utf-8')
        (root/'NEXT_REQUEST_DRAFT.md').write_text(draft,encoding='utf-8')
        progress = root/'PIPELINE_PROGRESS.md'
        text = progress.read_text(encoding='utf-8')
        section = f'''<!-- STEP12LV:START -->
## Step 12L-V - Existing ENV Endpoint Validation Pilot

Status: {state['status']}. Reason: {state['reason'] or 'NONE'}.
Endpoint {state['endpoint_hostname']}; model {state['model_identifier']}; no substitutions.
Unchanged validation sample: 10 learners / 100 targets, SHA {SAMPLE_SHA}.
API calls {state['total_api_calls']}; targets attempted {state['targets_attempted']}; valid probabilities {state['valid_targets']}.
Provider errors {state['provider_failures']}; schema-invalid outputs {state['schema_invalid_outputs']}; schema retries {state['schema_retries']}.
Original artifacts preserved. ORIGINAL_RQ1 = CLOSED_IMMUTABLE. FULL_TEST_LLM_EXPOSURE = ZERO.
HUMAN VERIFY REQUIRED: YES. No full test executed.
Artifacts: {OUTPUT.as_posix()}.
<!-- STEP12LV:END -->'''
        if '<!-- STEP12LV:START -->' in text:
            start = text.index('<!-- STEP12LV:START -->')
            end = text.index('<!-- STEP12LV:END -->',start)+len('<!-- STEP12LV:END -->')
            text = text[:start]+section+text[end:]
        else:
            text = text.rstrip()+'\n\n'+section+'\n'
        progress.write_text(text,encoding='utf-8')
        (directory/'PIPELINE_PROGRESS.md').write_bytes(progress.read_bytes())
    state['output_sha256'] = {p.name:core.file_sha(p) for p in directory.iterdir() if p.is_file()
                             and p.name not in ('PILOT_EXECUTION_MANIFEST.json','PILOT_PACKAGE.zip')}
    core.write_json(directory/'PILOT_EXECUTION_MANIFEST.json',state)
    with zipfile.ZipFile(directory/'PILOT_PACKAGE.zip','w',compression=zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(directory.iterdir()):
            if path.is_file() and path.name!='PILOT_PACKAGE.zip':
                archive.write(path,path.name)
    verify(root,directory)
