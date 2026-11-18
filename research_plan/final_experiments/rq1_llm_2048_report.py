"""Local reporting and scale estimates only. Never dispatches model requests."""
import json
import zipfile
from research_plan.final_experiments import rq1_llm_2048_pilot as w
from research_plan.final_experiments.rq1_llm_env_report import usage_summary
from research_plan.final_experiments.rq1_llm_pilot_report import table

REPORT='STEP_12L_W_OUTPUT_BUDGET_VALIDATION_PILOT_REPORT.md'
USAGE_FIELDS=['call_id','sample_index','category','schema_retry','input_tokens','output_tokens',
    'thought_tokens','total_tokens','latency_ms','finish_reason','model_version','network_requests']


def projections(state):
    complete=state['status']=='PASS' and state['targets_attempted']==state['total_targets']==100
    result=dict(base_interactions=47921,base_calls_without_repair=47921,
        projected_calls=47921*state['total_api_calls']/100 if complete else None,
        estimated_cost='NOT_COMPUTED',pricing='No trustworthy pricing configured in the technical freeze',
        status='NAIVE_PLANNING_ONLY' if complete else 'NOT_ESTIMATED_INCOMPLETE_PILOT')
    for field in ('input_tokens','output_tokens','thought_tokens','total_tokens'):
        values=[row.get(field) for row in state['usage']]
        result['projected_'+field]=47921*sum(values)/100 if complete and values and all(v is not None for v in values) else None
    return result


def rates(state):
    cases=[('valid output / attempted targets',state['valid_targets'],state['targets_attempted']),
           ('valid output / frozen targets',state['valid_targets'],state['total_targets']),
           ('schema repairs / attempted targets',state['schema_retries'],state['targets_attempted']),
           ('output exhaustion / API dispatches',state['error_counts'][w.EXHAUSTED],state['total_api_calls']),
           ('provider failures / API dispatches',sum(state['error_counts'][c] for c in w.TECHNICAL),state['total_api_calls']),
           ('final schema-invalid / completed visible-model targets',state['final_schema_invalid_targets'],state['completed_model_targets'])]
    return [dict(measure=name,numerator=n,denominator=d,rate=n/d if d else None) for name,n,d in cases]


def audit(root,directory,state,protocol,sample):
    w.verify(root,directory)
    if state['sample_rows_sha256']!=w.old.SAMPLE_SHA or state['protocol_sha256']!=protocol['protocol_sha256']:
        raise w.core.PilotError('REPORT_BINDING_MISMATCH')
    if state['status']=='RUNNING':
        raise w.core.PilotError('RUN_STILL_ACTIVE')
    raw=[json.loads(x) for x in (directory/'direct_llm_validation_raw_outputs.jsonl').read_text(encoding='utf-8').splitlines()]
    records=[json.loads(x) for x in (directory/'CALL_ATTEMPTS.jsonl').read_text(encoding='utf-8').splitlines()]
    allowed=w.core.read_json(directory/'OUTBOUND_REQUEST_ALLOWLIST.json')
    if len(records)!=state['total_api_calls'] or len(raw)!=len(state['usage']) or len(raw)!=len(records):
        raise w.core.PilotError('API_RECORD_COUNT_MISMATCH')
    if protocol['created_at']>=state['first_call_at']:
        raise w.core.PilotError('FREEZE_NOT_BEFORE_CALL')
    for record,observed in zip(records,raw):
        expected=allowed[record['sample_index']]['repair' if record['schema_retry'] else 'initial']
        result=observed['response']
        if record['request_sha256']!=expected or observed['call_id']!=record['call_id']:
            raise w.core.PilotError('RECORDED_REQUEST_MISMATCH')
        if result.get('network_requests') and (not result.get('wire_body_verified') or result.get('wire_request_sha256')!=expected):
            raise w.core.PilotError('SDK_WIRE_SHA_MISMATCH')
        if result['category'] in (w.VALID,w.INVALID,w.EXHAUSTED) and result.get('model_version')!=w.MODEL:
            raise w.core.PilotError('RECORDED_MODEL_CHANGED')
    for row in state['rows']:
        original=next((r for r in sample['rows'] if r['target_interaction_id']==row['target_interaction_id']),None)
        if original is None or any(row.get(k)!=v for k,v in original.items()):
            raise w.core.PilotError('SCORING_ROW_CHANGED')
    return raw,records


def write_reports(root,directory,update_root=True):
    state=w.core.read_json(directory/'PILOT_EXECUTION_MANIFEST.json')
    protocol=w.core.read_json(directory/w.FREEZE_JSON)
    sample=w.core.read_json(directory/'PILOT_SAMPLE_FREEZE.json')
    raw,records=audit(root,directory,state,protocol,sample)
    metrics=w.core.pair_metrics(state['rows'])
    ops=usage_summary(state['usage'])
    scale=projections(state)
    counts=[r['response'].get('network_requests') for r in raw]
    actual_calls=sum(counts) if counts and all(n is not None for n in counts) else None
    state.update(original_rq1='CLOSED_IMMUTABLE',human_verify_required=True,superiority_claimed=False,
        prior_partial_preserved=True,prior_512_outputs_mixed=False,previous_2_row_metrics_used_for_conclusion=False,
        validation_sample_changed=False,thinking_configuration_change=False,accuracy_driven_tuning=False,
        model_change=False,endpoint_change=False,prompt_semantic_change=False,
        max_output_tokens=2048,model=w.MODEL,endpoint_hostname=protocol['config']['provider_hostname'],
        actual_network_requests=actual_calls,metrics=metrics,usage_summary=ops,operational_rates=rates(state),
        scale_projection=scale,prior_research_validation_calls=8,unattempted_targets=100-state['targets_attempted'],
        outbound_request_hashes_verified=True,upstream_model_provenance_verified=False)
    w.core.write_csv(directory/'direct_llm_validation_predictions.csv',state['rows'],
        list(sample['rows'][0])+['llm_probability','category','schema_retry_count'])
    w.core.write_csv(directory/'direct_llm_validation_usage.csv',state['usage'],USAGE_FIELDS)
    w.core.write_csv(directory/'paired_bkt_llm_validation_comparison.csv',metrics,
        ['metric','paired_n','bkt','llm','llm_minus_bkt','difference_direction'])
    w.core.freeze_json(directory/'SCALE_PROJECTION.json',scale) if not (directory/'SCALE_PROJECTION.json').exists() else w.core.write_json(directory/'SCALE_PROJECTION.json',scale)
    metric_text=table(metrics,['metric','paired_n','bkt','llm','llm_minus_bkt']) if metrics else 'AUC, Log Loss, Brier, RMSE, Accuracy: NOT COMPUTED (no valid paired predictions).'
    usage_text=table(ops,['measure','reported_calls','total_calls','reported_sum','complete_total','mean'])
    rates_text=table(state['operational_rates'],['measure','numerator','denominator','rate'])
    scale_text=table([dict(measure=k,value=v) for k,v in scale.items()],['measure','value'])
    error_text='\n'.join(f'- {c}: {state["error_counts"][c]}' for c in w.STOP_CATEGORIES)
    version_text=json.dumps(sorted({r['response'].get('model_version') for r in raw if r['response'].get('model_version')}))
    finish_table=table([dict(call=r['call_id'],category=r['response']['category'],http_status=r['response'].get('http_status'),
        finish_reason=r['response'].get('finish_reason'),reported_model=r['response'].get('model_version')) for r in raw],
        ['call','category','http_status','finish_reason','reported_model'])
    cost=f'''# Step 12L-W Cost, Context and Scale

{usage_text}

{scale_text}

Absent metadata is NOT_AVAILABLE, never zero. Reported sums cover known calls only;
complete_total requires metadata for every call. Mean reported thought tokens uses
only calls that report that field. No thinking/reasoning configuration was changed.
SDK latency includes failed requests and schema repairs, not local process overhead.
Cost is unknown, not free. No reliable provider pricing is frozen.

The 47,921 interactions is a planning count supplied by the request, not TEST data
read for inference. Base calls assume one call per interaction. Completed-pilot
projections multiply observed totals per target by 47,921, including repair overhead.
Incomplete pilots do not support full token/call extrapolation. Missing token fields
are not extrapolated. A complete pilot is still only 10 validation learners: history
length distributions, failures and latency may differ at full scale. These are naive
operational estimates, not a billing quote, guarantee or authorization to run TEST.

History lengths: min {min(r['history_length'] for r in sample['rows'])}, max {max(r['history_length'] for r in sample['rows'])}.
Full prior history is retained. No compression, truncation, or accuracy-driven tuning.
'''
    (directory/'PILOT_COST_AND_CONTEXT_REPORT.md').write_text(cost,encoding='utf-8')
    (directory/'ENDPOINT_PREFLIGHT.md').write_text(f'''# Step 12L-W Endpoint Preflight

Status: {state['preflight_status']}
Requested model: {w.MODEL}; returned versions: {version_text}.
Endpoint hostname: {state['endpoint_hostname']}; Gemini-specific ENV credential pair only.
Max output tokens: 2048; temperature 0; top_p 1; timeout 60s. Thinking configuration unchanged.
Freeze: {protocol['created_at']}; first dispatch: {state['first_call_at']}.
Target 1 is the preflight and part of the 100 frozen targets, not a separate request.
First-target calls including allowed schema repair: {sum(r['sample_index']==0 for r in records)}.
Total dispatches: {state['total_api_calls']}; observed HTTP requests: {actual_calls}.
No technical retry, credential fallback, model substitution or cross-origin redirects.
Model metadata is provider-reported, not independently verified upstream provenance.
''',encoding='utf-8')
    (directory/'PROVIDER_ERROR_AUDIT.md').write_text(f'''# Step 12L-W Error Audit

{error_text}
- Visible schema-invalid outputs: {state['schema_invalid_outputs']}
- Schema repairs: {state['schema_retries']}
- Final schema-invalid targets: {state['final_schema_invalid_targets']}

MAX_TOKENS without usable strict visible probability is OUTPUT_EXHAUSTED_NO_TEXT.
It is not a schema failure and is never schema-retried. Any such response stops the run.
HTTP/model/rate/credential errors stop without retry. Visible invalid content alone
permits one frozen schema-only repair. Metadata mismatch and wire mismatch fail closed.
Final invalid threshold is >10% of completed visible-model targets after repair;
technical failures and exhaustion are excluded from that denominator and stop separately.

{finish_table}
''',encoding='utf-8')
    text=f'''# Step 12L-W Output-Budget Validation Pilot

Status = {state['status']}
Reason = {state['reason'] or 'NONE'}
HUMAN VERIFY REQUIRED = YES

## Freeze and Boundaries

Original RQ1 unchanged = YES / CLOSED_IMMUTABLE
Validation sample changed = NO
Validation sample SHA = {w.old.SAMPLE_SHA}
Sample = 10 validation learners / 100 targets / seed 20260903
Endpoint hostname = {state['endpoint_hostname']}
Model = {w.MODEL}
Previous partial 512-token run preserved = YES
Previous 2-row metrics used for conclusion = NO
Old 512-token outputs mixed into new metrics = NO
New max_output_tokens = 2048 (previous 512)
Other prompt semantic change = NO
History serialization change = NO
JSON schema change = NO
Model change = NO
Endpoint change = NO
Thinking configuration change = NO
Accuracy-driven tuning = NO
Temperature = 0; top_p = 1; timeout = 60s
Technical freeze SHA = {protocol['protocol_sha256']}
Freeze time = {protocol['created_at']}
First call = {state['first_call_at']}
Finished = {state['finished_at']}
Prior research validation calls = 8, recorded separately, never merged

## Clean Execution

Validation targets attempted = {state['targets_attempted']}/100
Unattempted targets = {state['unattempted_targets']}
Valid probabilities = {state['valid_targets']}
Total API dispatches = {state['total_api_calls']}
Observed HTTP requests = {actual_calls}
Schema-invalid outputs = {state['schema_invalid_outputs']}
Schema retries = {state['schema_retries']}
Final schema-invalid targets = {state['final_schema_invalid_targets']}
Pending/uncertain call = {w.core.canonical(state['pending_call'])}

{error_text}

{rates_text}

PASS means all 100 targets processed under the frozen stopping/validity rule, not
scientific superiority. PARTIAL/BLOCKED does not mean a completed 100-target pilot.
No output-budget increase, thinking change or prompt repair by hand after dispatch.

## Paired Descriptive Metrics

{metric_text}

BKT uses saved frozen validation predictions on exactly the same valid new rows.
No old LLM probabilities imported; no failed output imputed. AUC is unavailable when
only one outcome class exists. Very small or selectively surviving subsets cannot
support performance conclusions. No bootstrap, p-values or superiority claim.

{w.parent.FAIRNESS}

Specialized fitted BKT versus zero-shot general-purpose Direct LLM only, not all
possible LLM adaptation strategies. This is validation feasibility, not held-out
evidence, mastery ground truth or proof of pedagogical benefit.

## Tokens, Latency and Cost

{usage_text}

Means use reported fields only. Missing thought tokens are NOT_AVAILABLE, not zero.
Provider-returned finish reasons and model metadata are in usage CSV and error audit.
Reported models: {version_text}; upstream identity independently verified = NO.

## Full-test Scale Planning Only

{scale_text}

Projections require a completed clean pilot and complete metadata for each field.
Base workload is 47,921 calls without repairs. Projected calls include observed
repair overhead. Naive per-target token averages may not represent full-test history
lengths or gateway behavior. Cost is NOT_COMPUTED without trustworthy pricing.
No TEST interaction was loaded for prediction or transmitted for this estimate.

## Leakage, Preservation and Stop

Leakage audit = PASS_OFFLINE; recorded request hashes verified at dispatch and reporting.
Allowed only: relative order, opaque skills, strictly historical outcomes, target skill.
No learner IDs, PII, target/future labels, question/options/keys, BKT/PFA/prior outputs,
Graph or WebDev content sent. Same-event co-tag outcomes excluded. All prior bytes preserved.
Final TEST exposure = 0 learners / 0 interactions
Superiority claimed = NO
HUMAN VERIFY REQUIRED = YES

STOP. Review NEXT_REQUEST_DRAFT.md; it authorizes no execution. No full TEST run,
automatic output-budget increase, thinking change or further technical rerun.
'''
    for name in (REPORT,'PILOT_RESULTS.md'):
        (directory/name).write_text(text,encoding='utf-8')
    if state['status']=='PASS' and state['targets_attempted']==100:
        title='STEP 12M - FULL ONE-SHOT DIRECT LLM BASELINE ON FROZEN HELD-OUT TEST SET'
        action='Human review only: propose exact frozen task/model/input boundaries, reliable cost cap and missing-output policy before any one-shot TEST authorization.'
    elif state['reason']==w.EXHAUSTED:
        title='STEP 12L-X - REVIEW MODEL REASONING/OUTPUT-BUDGET POLICY'
        action='Output exhaustion recurred at 2048. Review the technical evidence only. Do not change thinking, increase tokens, rerun targets or execute TEST without a new human decision.'
    else:
        title='STEP 12L-W - HUMAN TECHNICAL REVIEW REQUIRED'
        action='Pilot did not pass. Review the classified failure; no automatic rerun, provider fallback, budget increase or TEST execution.'
    draft=f'# {title}\n\nDRAFT ONLY - DO NOT EXECUTE\n\n{action}\n\nCurrent status: {state["status"]}; reason: {state["reason"] or "NONE"}.\n\n{scale_text}\n\nPreserve all previous evidence. No accuracy-driven prompt/model tuning.\nHUMAN VERIFY REQUIRED: YES. TEST LLM exposure remains ZERO.\n'
    (directory/'NEXT_REQUEST_DRAFT.md').write_text(draft,encoding='utf-8')
    if update_root:
        (root/REPORT).write_text(text,encoding='utf-8')
        (root/'NEXT_REQUEST_DRAFT.md').write_text(draft,encoding='utf-8')
        path=root/'PIPELINE_PROGRESS.md'
        progress=path.read_text(encoding='utf-8')
        section=f'''<!-- STEP12LW:START -->
## Step 12L-W Output-budget Validation Pilot

Original RQ1 = CLOSED_IMMUTABLE. RQ1 LLM extension = VALIDATION FEASIBILITY ONLY.
Status {state['status']}; reason {state['reason'] or 'NONE'}.
Same 100-target validation sample; model {w.MODEL}; max_output_tokens 2048 only change.
Attempted {state['targets_attempted']}; valid {state['valid_targets']}; dispatches {state['total_api_calls']}.
Prior partial 512 run preserved; previous probabilities not merged.
TEST LLM exposure = ZERO. Human verify required. No further execution.
Artifacts: {w.OUTPUT.as_posix()}.
<!-- STEP12LW:END -->'''
        if '<!-- STEP12LW:START -->' in progress:
            a=progress.index('<!-- STEP12LW:START -->'); b=progress.index('<!-- STEP12LW:END -->',a)+len('<!-- STEP12LW:END -->')
            progress=progress[:a]+section+progress[b:]
        else:
            progress=progress.rstrip()+'\n\n'+section+'\n'
        path.write_text(progress,encoding='utf-8')
        (directory/'PIPELINE_PROGRESS.md').write_bytes(path.read_bytes())
    state['output_sha256']={p.name:w.core.file_sha(p) for p in directory.iterdir() if p.is_file() and p.name not in ('PILOT_EXECUTION_MANIFEST.json','PILOT_PACKAGE.zip')}
    w.core.write_json(directory/'PILOT_EXECUTION_MANIFEST.json',state)
    with zipfile.ZipFile(directory/'PILOT_PACKAGE.zip','w',compression=zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(directory.iterdir()):
            if path.is_file() and path.name!='PILOT_PACKAGE.zip':
                archive.write(path,path.name)
    w.verify(root,directory)
