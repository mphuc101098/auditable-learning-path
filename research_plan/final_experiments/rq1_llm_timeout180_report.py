"""Step 12L-X local reporting. This module never dispatches model requests."""
from __future__ import annotations

import json
import math
import statistics
import zipfile

from research_plan.final_experiments import rq1_llm_timeout180_pilot as x
from research_plan.final_experiments.rq1_llm_env_report import usage_summary
from research_plan.final_experiments.rq1_llm_pilot_report import table

REPORT = 'STEP_12L_X_TIMEOUT180_VALIDATION_PILOT_REPORT.md'
USAGE_FIELDS = [
    'call_id', 'sample_index', 'category', 'schema_retry', 'input_tokens', 'output_tokens',
    'thought_tokens', 'total_tokens', 'latency_ms', 'finish_reason', 'model_version',
    'network_requests', 'http_status',
]


def _percentile(values, quantile):
    ordered = sorted(values)
    if len(ordered) == 1:
        return ordered[0]
    index = (len(ordered)-1)*quantile
    lower = math.floor(index)
    upper = math.ceil(index)
    if lower == upper:
        return ordered[lower]
    return ordered[lower]+(ordered[upper]-ordered[lower])*(index-lower)


def latency_summary(values):
    values = [float(value) for value in values if value is not None]
    if not values:
        return {
            'reported_calls': 0, 'min_ms': None, 'median_ms': None, 'mean_ms': None,
            'p90_ms': None, 'p95_ms': None, 'max_ms': None, 'calls_gt_30s': 0,
            'calls_gt_60s': 0, 'calls_gt_120s': 0,
        }
    return {
        'reported_calls': len(values),
        'min_ms': min(values),
        'median_ms': statistics.median(values),
        'mean_ms': statistics.fmean(values),
        'p90_ms': _percentile(values, .90),
        'p95_ms': _percentile(values, .95),
        'max_ms': max(values),
        'calls_gt_30s': sum(value > 30000 for value in values),
        'calls_gt_60s': sum(value > 60000 for value in values),
        'calls_gt_120s': sum(value > 120000 for value in values),
    }


def projections(state):
    complete = state['status'] == 'PASS' and state['targets_attempted'] == state['total_targets'] == 100
    result = {
        'base_interactions': 47921,
        'base_calls_without_repair': 47921,
        'projected_calls': 47921*state['total_api_calls']/100 if complete else None,
        'projected_serial_seconds': 47921*sum(row.get('latency_ms') or 0 for row in state['usage'])/100/1000 if complete else None,
        'estimated_cost': 'NOT_COMPUTED',
        'pricing': 'No trustworthy pricing is bound in the technical freeze',
        'operational_practicality': 'UNCERTAIN',
        'status': 'NAIVE_PLANNING_ONLY' if complete else 'NOT_ESTIMATED_INCOMPLETE_PILOT',
    }
    for field in ('input_tokens', 'output_tokens', 'thought_tokens', 'total_tokens'):
        values = [row.get(field) for row in state['usage']]
        result['projected_'+field] = (
            47921*sum(values)/100 if complete and values and all(value is not None for value in values) else None)
    return result


def rates(state):
    cases = [
        ('valid output / attempted targets', state['valid_targets'], state['targets_attempted']),
        ('valid output / frozen targets', state['valid_targets'], state['total_targets']),
        ('client timeout / API dispatches', state['error_counts'][x.TIMEOUT], state['total_api_calls']),
        ('provider HTTP error / API dispatches', state['error_counts'][x.HTTP_ERROR], state['total_api_calls']),
        ('output exhaustion / API dispatches', state['error_counts'][x.EXHAUSTED], state['total_api_calls']),
        ('schema repairs / attempted targets', state['schema_retries'], state['targets_attempted']),
        ('final schema-invalid / completed visible targets', state['final_schema_invalid_targets'], state['completed_model_targets']),
    ]
    return [{'measure': name, 'numerator': numerator, 'denominator': denominator,
             'rate': numerator/denominator if denominator else None}
            for name, numerator, denominator in cases]


def audit(root, directory, state, protocol, sample):
    x.verify(root, directory)
    if state['sample_rows_sha256'] != x.old.SAMPLE_SHA or state['protocol_sha256'] != protocol['protocol_sha256']:
        raise x.core.PilotError('REPORT_BINDING_MISMATCH')
    if state['status'] == 'RUNNING':
        raise x.core.PilotError('RUN_STILL_ACTIVE')
    raw = [json.loads(line) for line in (directory/'direct_llm_validation_raw_outputs.jsonl').read_text(encoding='utf-8').splitlines()]
    calls = [json.loads(line) for line in (directory/'CALL_ATTEMPTS.jsonl').read_text(encoding='utf-8').splitlines()]
    allowed = x.core.read_json(directory/'OUTBOUND_REQUEST_ALLOWLIST.json')
    if len(calls) != state['total_api_calls'] or len(raw) != len(calls) or len(state['usage']) != len(calls):
        raise x.core.PilotError('API_RECORD_COUNT_MISMATCH')
    if not state['first_call_at'] or protocol['created_at'] >= state['first_call_at']:
        raise x.core.PilotError('FREEZE_NOT_BEFORE_CALL')
    for record, observed in zip(calls, raw):
        expected = allowed[record['sample_index']]['repair' if record['schema_retry'] else 'initial']
        response = observed['response']
        if record['request_sha256'] != expected or observed['call_id'] != record['call_id']:
            raise x.core.PilotError('RECORDED_REQUEST_MISMATCH')
        if response.get('network_requests') and (
                not response.get('wire_body_verified') or response.get('wire_request_sha256') != expected):
            raise x.core.PilotError('SDK_WIRE_SHA_MISMATCH')
        if response['category'] in (x.VALID, x.INVALID, x.EXHAUSTED) and response.get('model_version') != x.MODEL:
            raise x.core.PilotError('RECORDED_MODEL_CHANGED')
        if response['category'] == x.TIMEOUT and not response.get('outcome_uncertain'):
            raise x.core.PilotError('TIMEOUT_NOT_MARKED_UNCERTAIN')
    for row in state['rows']:
        original = next((item for item in sample['rows'] if item['target_interaction_id'] == row['target_interaction_id']), None)
        if original is None or any(row.get(key) != value for key, value in original.items()):
            raise x.core.PilotError('SCORING_ROW_CHANGED')
    return raw, calls


def _format_error_counts(state):
    return '\n'.join(f'- {category}: {state["error_counts"][category]}' for category in x.STOP_CATEGORIES)


def write_reports(root, directory, update_root=True):
    state = x.core.read_json(directory/'PILOT_EXECUTION_MANIFEST.json')
    protocol = x.core.read_json(directory/x.FREEZE_JSON)
    sample = x.core.read_json(directory/'PILOT_SAMPLE_FREEZE.json')
    raw, calls = audit(root, directory, state, protocol, sample)
    metrics = x.core.pair_metrics(state['rows'])
    usage = usage_summary(state['usage'])
    latency = latency_summary([row.get('latency_ms') for row in state['usage']])
    scale = projections(state)
    operational_rates = rates(state)
    confirmed_http = sum(record['response'].get('http_status') is not None for record in raw)
    network_counts = [record['response'].get('network_requests') for record in raw]
    network_requests = sum(network_counts) if network_counts and all(value is not None for value in network_counts) else None
    timeouts = state['error_counts'][x.TIMEOUT]

    state.update(
        original_rq1='CLOSED_IMMUTABLE', human_verify_required=True, superiority_claimed=False,
        prior_partial_preserved=True, historical_outputs_mixed=False, validation_sample_changed=False,
        thinking_configuration_change=False, other_config_changes=False, accuracy_driven_tuning=False,
        model=x.MODEL, endpoint_hostname=protocol['config']['provider_hostname'], max_output_tokens=2048,
        timeout_seconds=180, actual_network_requests=network_requests,
        confirmed_http_responses=confirmed_http, metrics=metrics, usage_summary=usage,
        latency_summary=latency, operational_rates=operational_rates, scale_projection=scale,
        unattempted_targets=100-state['targets_attempted'], outbound_request_hashes_verified=True,
        upstream_model_provenance_verified=False,
    )
    x.core.write_csv(directory/'direct_llm_validation_predictions.csv', state['rows'],
        list(sample['rows'][0])+['llm_probability', 'category', 'schema_retry_count'])
    x.core.write_csv(directory/'direct_llm_validation_usage.csv', state['usage'], USAGE_FIELDS)
    x.core.write_csv(directory/'paired_bkt_llm_validation_comparison.csv', metrics,
        ['metric', 'paired_n', 'bkt', 'llm', 'llm_minus_bkt', 'difference_direction'])
    x.core.write_json(directory/'SCALE_PROJECTION.json', scale)

    metric_text = table(metrics, ['metric', 'paired_n', 'bkt', 'llm', 'llm_minus_bkt']) if metrics else 'AUC, Log Loss, Brier, RMSE, Accuracy: NOT COMPUTED.'
    usage_text = table(usage, ['measure', 'reported_calls', 'total_calls', 'reported_sum', 'complete_total', 'mean'])
    latency_text = table([{'measure': key, 'value': value} for key, value in latency.items()], ['measure', 'value'])
    rate_text = table(operational_rates, ['measure', 'numerator', 'denominator', 'rate'])
    scale_text = table([{'measure': key, 'value': value} for key, value in scale.items()], ['measure', 'value'])
    error_text = _format_error_counts(state)

    (directory/'ENDPOINT_PREFLIGHT.md').write_text(f'''# Step 12L-X Endpoint Preflight

Status: {state['preflight_status']}
Endpoint hostname: {state['endpoint_hostname']}
Requested model: {x.MODEL}
Temperature: 0; top_p: 1; max_output_tokens: 2048; timeout: 180 seconds.
Thinking/reasoning configuration change: NO.
Freeze: {protocol['created_at']}; first dispatch: {state['first_call_at']}.
Total dispatches: {state['total_api_calls']}; confirmed HTTP responses: {confirmed_http}; observed network requests: {network_requests}.
No technical retry, credential fallback, model substitution, redirect or endpoint fallback is permitted.
''', encoding='utf-8')
    (directory/'PROVIDER_ERROR_AUDIT.md').write_text(f'''# Step 12L-X Provider Error Audit

{error_text}
- Visible schema-invalid outputs: {state['schema_invalid_outputs']}
- Schema repairs: {state['schema_retries']}
- Client timeouts: {timeouts}
- Confirmed HTTP responses: {confirmed_http}

CLIENT_TIMEOUT_AFTER_DISPATCH requires a dispatched request, absent completed HTTP evidence, and outcome_uncertain=true. It is never retried.
OUTPUT_EXHAUSTED_NO_TEXT is never schema-retried. Only visible schema-invalid content permits one frozen repair. Every technical category stops the run.
''', encoding='utf-8')
    (directory/'PILOT_COST_AND_CONTEXT_REPORT.md').write_text(f'''# Step 12L-X Cost, Context and Workload

{usage_text}

## Latency

{latency_text}

Client timeouts = {timeouts}. Percentiles use linear interpolation over SDK call latency, including failed calls and schema repairs.

## Full-test Planning

{scale_text}

Projection is produced only for a completed 100-target pilot. Cost remains NOT_COMPUTED because trustworthy pricing is not frozen. Operational practicality remains UNCERTAIN because no approved SLA, concurrency, cost ceiling or missing-output policy exists. No TEST row is loaded or transmitted for planning.
''', encoding='utf-8')

    report = f'''# Step 12L-X Timeout-180 Validation Pilot

Status = {state['status']}
Reason = {state['reason'] or 'NONE'}
HUMAN VERIFY REQUIRED = YES

## Frozen Boundary

Original RQ1 unchanged = YES / CLOSED_IMMUTABLE
Validation sample changed = NO
Validation sample SHA = {x.old.SAMPLE_SHA}
Sample = 10 validation learners / 100 targets / seed 20260903
Endpoint hostname = {state['endpoint_hostname']}
Model = {x.MODEL}
Previous partial run preserved = YES
Historical rows mixed into new metrics = NO
Timeout = 60 -> 180 seconds
max_output_tokens = 2048 (unchanged)
Other config changes = NO
Prompt/history/schema changes = NO
Thinking/reasoning setting changes = NO
Accuracy-driven tuning = NO

## Execution

Validation targets attempted = {state['targets_attempted']}/100
Unattempted targets = {state['unattempted_targets']}
Valid probabilities = {state['valid_targets']}
API dispatches = {state['total_api_calls']}
Confirmed HTTP responses = {confirmed_http}
Observed network requests = {network_requests}
Pending/uncertain call = {x.core.canonical(state['pending_call'])}

{error_text}

{rate_text}

## Paired Descriptive Metrics

{metric_text}

Metrics use only identical valid paired rows. Frozen BKT probabilities are reused; no old LLM output is imported and no missing prediction is imputed. No superiority claim is made from validation.

{x.parent.FAIRNESS}

This compares specialized fitted BKT with a zero-shot general-purpose Direct LLM under their frozen model semantics. It does not generalize to all LLM adaptation strategies.

## Tokens and Latency

{usage_text}

{latency_text}

Client timeouts = {timeouts}. Missing token metadata is NOT_AVAILABLE, never zero.

## Full-test Planning Only

{scale_text}

Operational practicality = {scale['operational_practicality']}. Projection exists only after a completed pilot. No held-out interaction is loaded, scored or transmitted.

## Closure

Allowed outbound fields only: relative order, opaque skill ID, strictly historical binary outcomes, target skill ID.
Forbidden data remained excluded. Outbound hashes were checked against the frozen 100-target allowlist.
Final TEST exposure = 0 learners / 0 interactions
Superiority claimed = NO
HUMAN VERIFY REQUIRED = YES

STOP. This report authorizes no additional inference, timeout extension, provider fallback or held-out TEST execution.
'''
    for name in (REPORT, 'PILOT_RESULTS.md'):
        (directory/name).write_text(report, encoding='utf-8')

    if state['status'] == 'PASS' and state['targets_attempted'] == 100:
        title = 'STEP 12M - REVIEW FULL-TEST FEASIBILITY AND AUTHORIZE ONE-SHOT HELD-OUT LLM BASELINE'
        action = 'Human review only. Bind cost, runtime, missing-output policy and exact one-shot authorization before any TEST exposure.'
    elif state['reason'] == x.TIMEOUT:
        title = 'STEP 12L-Y - REVIEW PROVIDER/MODEL LATENCY FEASIBILITY'
        action = 'The 180-second timeout recurred. Review feasibility only; do not extend timeout, replay the uncertain call or execute TEST.'
    else:
        title = 'STEP 12L-X - HUMAN TECHNICAL REVIEW REQUIRED'
        action = 'Review the terminal failure. No automatic rerun, provider fallback, model change or TEST execution.'
    draft = f'''# {title}

DRAFT ONLY - DO NOT EXECUTE

{action}

Current status: {state['status']}; reason: {state['reason'] or 'NONE'}.
TEST LLM exposure remains 0 learners / 0 interactions.
HUMAN VERIFY REQUIRED: YES.
'''
    (directory/'NEXT_REQUEST_DRAFT.md').write_text(draft, encoding='utf-8')

    if update_root:
        (root/REPORT).write_text(report, encoding='utf-8')
        (root/'NEXT_REQUEST_DRAFT.md').write_text(draft, encoding='utf-8')
        progress_path = root/'PIPELINE_PROGRESS.md'
        progress = progress_path.read_text(encoding='utf-8') if progress_path.exists() else '# Pipeline Progress\n'
        section = f'''<!-- STEP12LX:START -->
## Step 12L-X Timeout-180 Validation Pilot

Original RQ1 remains CLOSED_IMMUTABLE. Status {state['status']}; reason {state['reason'] or 'NONE'}.
Same validation sample/model/endpoint/prompt/history/schema; sole technical change timeout 60 -> 180 seconds.
Attempted {state['targets_attempted']}; valid {state['valid_targets']}; dispatches {state['total_api_calls']}.
Previous partial run preserved and excluded from metrics. TEST exposure remains ZERO. Human verify required.
Artifacts: {x.OUTPUT.as_posix()}.
<!-- STEP12LX:END -->'''
        if '<!-- STEP12LX:START -->' in progress:
            start = progress.index('<!-- STEP12LX:START -->')
            end = progress.index('<!-- STEP12LX:END -->', start)+len('<!-- STEP12LX:END -->')
            progress = progress[:start]+section+progress[end:]
        else:
            progress = progress.rstrip()+'\n\n'+section+'\n'
        progress_path.write_text(progress, encoding='utf-8')
        (directory/'PIPELINE_PROGRESS.md').write_bytes(progress_path.read_bytes())

    state['output_sha256'] = {
        path.name: x.core.file_sha(path) for path in directory.iterdir()
        if path.is_file() and path.name not in ('PILOT_EXECUTION_MANIFEST.json', 'PILOT_PACKAGE.zip')
    }
    x.core.write_json(directory/'PILOT_EXECUTION_MANIFEST.json', state)
    with zipfile.ZipFile(directory/'PILOT_PACKAGE.zip', 'w', compression=zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(directory.iterdir()):
            if path.is_file() and path.name != 'PILOT_PACKAGE.zip':
                archive.write(path, path.name)
    x.verify(root, directory)
