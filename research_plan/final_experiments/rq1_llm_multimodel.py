"""Validation-only multi-model Direct-LLM orchestrator for Step 12L-X."""
from __future__ import annotations

import argparse
import copy
import csv
import json
import math
import statistics
import subprocess
import zipfile
from pathlib import Path

from research_plan.final_experiments import rq1_llm_timeout180_pilot as x

core = x.core
old = x.old
parent = x.parent

MODELS = ('gemini-3.7-flash', 'gpt-5.4-xhigh', 'claude-sonnet-4-6', 'deepseek-v4-flash')
EXECUTABLE_MODELS = MODELS[1:]
OUTPUT = Path('final_research/rq1_llm_baseline/multimodel_validation')
REQUEST = Path('artifacts/local')
FREEZE_JSON = 'MULTIMODEL_VALIDATION_PROTOCOL_FREEZE.json'
REPORT = 'STEP_12L_X_MULTIMODEL_VALIDATION_REPORT.md'
SAMPLE_SHA = x.old.SAMPLE_SHA

CREDENTIAL = x.CREDENTIAL
HTTP_ERROR = x.HTTP_ERROR
MODEL_UNAVAILABLE = x.MODEL_UNAVAILABLE
RATE_LIMIT = x.RATE_LIMIT
TIMEOUT = x.TIMEOUT
EXHAUSTED = x.EXHAUSTED
INVALID = x.INVALID
VALID = x.VALID
STOP_CATEGORIES = x.STOP_CATEGORIES
CATEGORIES = x.CATEGORIES


def protocol_fixture():
    root = Path(__file__).resolve().parents[2]
    return core.read_json(root/x.OUTPUT/x.FREEZE_JSON)


def _usage(result, raw):
    envelope = raw.get('sdk_response') or {}
    usage = envelope.get('usageMetadata') or {}
    for output, field in (
        ('input_tokens', 'promptTokenCount'), ('output_tokens', 'candidatesTokenCount'),
        ('thought_tokens', 'thoughtsTokenCount'), ('total_tokens', 'totalTokenCount')):
        value = usage.get(field)
        result[output] = value if type(value) is int and value >= 0 else None


def classify_sdk(raw, requested_model, expected_sha):
    """Classify one bridge result without provider/model fallback or imputation."""
    result = {
        'category': HTTP_ERROR, 'probability': None, 'text': '',
        'requested_model': requested_model, 'model_version': None,
        'http_status': raw.get('http_status'), 'network_requests': raw.get('network_requests'),
        'wire_body_verified': raw.get('wire_body_verified', False),
        'wire_request_sha256': raw.get('wire_request_sha256'),
        'latency_ms': raw.get('latency_ms'), 'configured_timeout_ms': raw.get('configured_timeout_ms'),
        'outcome_uncertain': bool(raw.get('outcome_uncertain')),
        'transport_api': raw.get('transport_api', 'Gemini-compatible generateContent'),
        'credential_variable': raw.get('credential_variable', 'GEMINI_API_KEY'),
        'sdk_error': raw.get('error_message'),
    }
    if result['network_requests'] and (
            not result['wire_body_verified'] or result['wire_request_sha256'] != expected_sha):
        result['technical_detail'] = 'WIRE_CONTRACT_NOT_VERIFIED'
        return result
    if result['outcome_uncertain'] and result['network_requests'] and result['http_status'] in (None, 0):
        result.update(category=TIMEOUT, pending_or_uncertain=True)
        return result

    status = result['http_status'] or 0
    error_text = str(raw.get('error_message') or '')
    category = old.technical_category(error_text, status)
    if category == 'CREDENTIAL_ERROR':
        result['category'] = CREDENTIAL
        return result
    if category == 'MODEL_UNAVAILABLE':
        result['category'] = MODEL_UNAVAILABLE
        return result
    if category == 'RATE_LIMIT_ERROR':
        result['category'] = RATE_LIMIT
        return result
    if status < 200 or status >= 300:
        result['category'] = HTTP_ERROR
        return result

    envelope = raw.get('sdk_response')
    if not isinstance(envelope, dict):
        return result
    _usage(result, raw)
    result['model_version'] = envelope.get('modelVersion')
    if result['model_version'] is not None and result['model_version'] != requested_model:
        result['technical_detail'] = 'REPORTED_MODEL_SUBSTITUTION_REJECTED'
        return result
    candidates = envelope.get('candidates')
    if not isinstance(candidates, list) or not candidates or not isinstance(candidates[0], dict):
        return result
    candidate = candidates[0]
    result['finish_reason'] = candidate.get('finishReason')
    content = candidate.get('content') or {}
    parts = content.get('parts') if isinstance(content, dict) else None
    if isinstance(parts, list):
        result['text'] = ''.join(
            part.get('text', '') for part in parts
            if isinstance(part, dict) and isinstance(part.get('text'), str) and not part.get('thought'))
    if result['finish_reason'] == 'MAX_TOKENS' and not result['text'].strip():
        result['category'] = EXHAUSTED
        return result
    if result['finish_reason'] in ('SAFETY', 'RECITATION', 'BLOCKLIST', 'PROHIBITED_CONTENT'):
        return result
    if not result['text'].strip():
        return result
    text_category = old.technical_category(result['text'], status)
    if text_category == 'MODEL_UNAVAILABLE':
        result['category'] = MODEL_UNAVAILABLE
        return result
    if text_category == 'RATE_LIMIT_ERROR':
        result['category'] = RATE_LIMIT
        return result
    if text_category == 'CREDENTIAL_ERROR':
        result['category'] = CREDENTIAL
        return result
    if text_category:
        return result
    try:
        result['probability'] = core.parse_probability(result['text'])
        result['category'] = VALID
    except core.PilotError:
        result['category'] = INVALID
    return result


def _configuration(root):
    config, key, base = x.configuration(root)
    if base != 'https://api.shopaikey.com' or not key:
        raise core.PilotError('SAME_ENV_ENDPOINT_BINDING_FAILED')
    return config, key, base


def _model_freeze(protocol, model, historical=False):
    return {
        'freeze_version': 'rq1-direct-llm-multimodel-validation-1.0.0',
        'created_at': core.now(),
        'model_id': model,
        'endpoint_hostname': 'api.shopaikey.com',
        'credential_variable': 'GEMINI_API_KEY',
        'credential_value_exported': False,
        'sample_sha256': SAMPLE_SHA,
        'prompt_sha256': protocol['prompt_sha256'],
        'payload_schema_sha256': protocol['payload_schema_sha256'],
        'temperature': 0,
        'top_p': 1,
        'max_output_tokens': 2048,
        'timeout_seconds': 180,
        'transport_adapter': 'Gemini-compatible generateContent through existing ENV endpoint',
        'transport_adapter_sha256': protocol['transport_adapter_sha256'],
        'output_parser': 'strict JSON object with numeric probability_correct in [0,1]',
        'error_policy': list(CATEGORIES),
        'model_substitution_allowed': False,
        'test_authorized': False,
        'historical_arm_imported': historical,
        'status_at_freeze': 'BLOCKED_HISTORICAL_HTTP_524' if historical else 'FROZEN_NOT_EXECUTED',
    }


def verify(root, directory):
    x.verify(root, root/x.OUTPUT)
    bindings = core.read_json(directory/'MULTIMODEL_BINDINGS.json')
    parent.check_snapshot(root, bindings['implementation_sha256'])
    parent.check_snapshot(directory, bindings['files'])
    for path, hashes in bindings['historical_files'].items():
        parent.check_snapshot(root/path, hashes)
    protocol = core.read_json(directory/FREEZE_JSON)
    if protocol['sample_sha256'] != SAMPLE_SHA or protocol['models'] != list(MODELS):
        raise core.PilotError('MULTIMODEL_PROTOCOL_CHANGED')


def prepare(root, output=None):
    x.verify(root, root/x.OUTPUT)
    frame, sample, _ = old.load_frozen_inputs(root)
    directory = Path(output) if output else root/OUTPUT
    if (directory/'MULTIMODEL_BINDINGS.json').exists():
        verify(root, directory)
        return directory
    if directory.exists() and any(directory.iterdir()):
        raise core.PilotError('EXISTING_UNBOUND_MULTIMODEL_DIRECTORY')

    source = core.read_json(root/x.OUTPUT/x.FREEZE_JSON)
    _, _, base = _configuration(root)
    prompt_binding = {
        'system_prompt': source['system_prompt'],
        'user_prompt_template': source['user_prompt_template'],
        'repair_instruction': source['repair_instruction'],
        'history_serialization': source['history_serialization'],
        'history_selection': source['history_selection'],
        'output_schema': source['output_schema'],
    }
    protocol = {
        'version': 'rq1-direct-llm-multimodel-validation-1.0.0',
        'created_at': core.now(),
        'official_request_sha256': core.file_sha(REQUEST),
        'parent_gemini_freeze_sha256': source['protocol_sha256'],
        'sample_sha256': SAMPLE_SHA,
        'sample': {'source_split': 'validation', 'learner_count': 10, 'target_count': 100, 'seed': 20260903},
        'models': list(MODELS),
        'endpoint_hostname': 'api.shopaikey.com',
        'base_url_sha256': core.digest(base),
        'credential_variable': 'GEMINI_API_KEY',
        'credential_value_exported': False,
        'transport_api': 'Gemini-compatible generateContent for the single configured ENV endpoint',
        'transport_adapter_sha256': core.file_sha(root/'research_plan/final_experiments/rq1_llm_multimodel_bridge.mjs'),
        'prompt_sha256': core.digest(prompt_binding),
        'payload_schema_sha256': core.digest({'history': ['sequence_order', 'skill_id', 'outcome'], 'target_skill_id': 'opaque'}),
        'outbound_allowlist': ['relative sequence order', 'opaque skill_id', 'strictly historical binary outcome', 'target_skill_id'],
        'outbound_forbidden': ['learner_id', 'PII', 'question/options/answer key', 'target/future outcomes', 'BKT/PFA/prior output', 'Graph', 'WebDev'],
        'config': {'temperature': 0, 'top_p': 1, 'max_output_tokens': 2048, 'timeout_seconds': 180},
        'task': 'Predict probability_correct for the target using only prior interaction history and target skill ID.',
        'output_schema': source['output_schema'],
        'error_categories': list(CATEGORIES),
        'schema_repair_limit': 1,
        'technical_retry_limit': 0,
        'model_substitution_allowed': False,
        'accuracy_driven_tuning': False,
        'full_test_authorized': False,
        'full_test_exposure': {'learners': 0, 'interactions': 0},
        **prompt_binding,
    }
    protocol['protocol_sha256'] = core.digest(protocol)

    allowed = core.read_json(root/x.OUTPUT/'OUTBOUND_REQUEST_ALLOWLIST.json')
    recalculated = []
    for row in sample['rows']:
        payload = core.target_payload(frame, row)
        recalculated.append({
            'target_interaction_id': row['target_interaction_id'],
            'initial': core.digest(core.make_request_body(source, payload, False)),
            'repair': core.digest(core.make_request_body(source, payload, True)),
        })
    if recalculated != allowed:
        raise core.PilotError('CANONICAL_PAYLOAD_CHANGED')

    directory.mkdir(parents=True, exist_ok=True)
    (directory/'arms').mkdir()
    for model in EXECUTABLE_MODELS:
        (directory/'arms'/model).mkdir()
    for name in ('PILOT_SAMPLE_FREEZE.json', 'PILOT_SAMPLE_FREEZE.csv', 'MODEL_INPUTS.jsonl'):
        (directory/name).write_bytes((root/x.OUTPUT/name).read_bytes())
    (directory/'HUMAN_REQUEST.md').write_bytes(REQUEST.read_bytes())
    core.freeze_json(directory/FREEZE_JSON, protocol)
    (directory/'MULTIMODEL_VALIDATION_PROTOCOL_FREEZE.md').write_text(
        '# Multi-model Validation Protocol Freeze\n\n'
        'Validation only. Same 100 targets, learner evidence, task semantics, schema, endpoint and high-level settings. '
        'Gemini is imported as formally blocked by HTTP 524 and is not replayed. Later model arms are isolated. No TEST execution is authorized.\n\n'
        '```json\n'+json.dumps(protocol, indent=2)+'\n```\n', encoding='utf-8')
    core.freeze_json(directory/'OUTBOUND_REQUEST_ALLOWLIST.json', allowed)
    for model in MODELS:
        core.freeze_json(directory/f'MODEL_FREEZE_{model}.json', _model_freeze(protocol, model, model == MODELS[0]))
    core.freeze_json(directory/'HUMAN_EXPORT_AUTHORIZATION.json', {
        'status': 'APPROVED', 'scope': 'STEP12LX_MULTIMODEL_VALIDATION_ONLY',
        'request_sha256': core.file_sha(REQUEST), 'models': list(MODELS),
        'endpoint_hostname': 'api.shopaikey.com', 'maximum_targets_per_model': 100,
        'sample_sha256': SAMPLE_SHA, 'full_test_authorized': False,
    })
    (directory/'MULTIMODEL_LEAKAGE_AUDIT.md').write_text(
        '# Multi-model Leakage Audit\n\nStatus before execution: PASS_OFFLINE.\n\n'
        'The canonical 100 validation rows and all initial/repair request hashes equal the frozen Gemini arm. '
        'Every model receives only relative order, opaque skill IDs, strictly historical binary outcomes and target skill ID. '
        'Learner IDs, PII, target/future outcomes, question content/keys, BKT/PFA/prior output, Graph and WebDev content are forbidden. '
        'No TEST row is loaded for inference. Transport changes only the requested model ID in the URL/SDK call.\n',
        encoding='utf-8')

    code = [Path('research_plan/final_experiments')/name for name in (
        'rq1_llm_multimodel.py', 'rq1_llm_multimodel_bridge.mjs',
        'test_rq1_llm_multimodel.py', 'test_rq1_llm_multimodel_bridge.mjs')]
    core.freeze_json(directory/'MULTIMODEL_BINDINGS.json', {
        'created_at': core.now(),
        'files': parent.snapshot(directory),
        'implementation_sha256': {path.as_posix(): core.file_sha(root/path) for path in code},
        'historical_files': {x.OUTPUT.as_posix(): parent.snapshot(root/x.OUTPUT)},
    })
    verify(root, directory)
    return directory


def provider_call(root, body, model, base):
    packet = {'body': body, 'model': model, 'baseUrl': base}
    expected_sha = core.digest(body)
    try:
        completed = subprocess.run(
            ['node', str(root/'research_plan/final_experiments/rq1_llm_multimodel_bridge.mjs')],
            input=core.canonical(packet), text=True, encoding='utf-8', capture_output=True,
            timeout=195, cwd=root)
        return classify_sdk(json.loads(completed.stdout), model, expected_sha)
    except subprocess.TimeoutExpired:
        return {'category': HTTP_ERROR, 'probability': None, 'text': '', 'network_requests': None,
                'http_status': None, 'outcome_uncertain': False,
                'technical_detail': 'BRIDGE_PROCESS_TIMEOUT_WITHOUT_DISPATCH_EVIDENCE'}
    except (OSError, ValueError):
        return {'category': HTTP_ERROR, 'probability': None, 'text': '', 'network_requests': None,
                'http_status': None, 'outcome_uncertain': False,
                'technical_detail': 'BRIDGE_RESULT_UNAVAILABLE'}


def run_arm(directory, frame, sample, protocol, membership, model, call):
    state = x.run_pilot(directory, frame, sample, protocol, membership, call)
    state.update(requested_model=model, endpoint_hostname='api.shopaikey.com',
                 model_substitution=False, accuracy_driven_tuning=False,
                 full_test_exposure={'learners': 0, 'interactions': 0})
    core.write_json(directory/'PILOT_EXECUTION_MANIFEST.json', state)
    return state


def execute_arm(root, directory, model, call=None):
    verify(root, directory)
    if model not in EXECUTABLE_MODELS:
        raise core.PilotError('MODEL_ARM_NOT_EXECUTABLE')
    arm = directory/'arms'/model
    if (arm/'PILOT_EXECUTION_MANIFEST.json').exists():
        return core.read_json(arm/'PILOT_EXECUTION_MANIFEST.json')
    frame, sample, membership = old.load_frozen_inputs(root)
    source = core.read_json(root/x.OUTPUT/x.FREEZE_JSON)
    freeze = core.read_json(directory/f'MODEL_FREEZE_{model}.json')
    if freeze['model_id'] != model or freeze['sample_sha256'] != SAMPLE_SHA or freeze['test_authorized']:
        raise core.PilotError('MODEL_FREEZE_INVALID')
    _, _, base = _configuration(root)
    allowed = core.read_json(directory/'OUTBOUND_REQUEST_ALLOWLIST.json')
    position = 0

    def checked(body):
        nonlocal position
        sha = core.digest(body)
        if position >= len(allowed) or sha not in (allowed[position]['initial'], allowed[position]['repair']):
            raise core.PilotError('OUTBOUND_VALIDATION_HASH_REJECTED')
        result = call(body) if call else provider_call(root, body, model, base)
        if result['category'] == VALID or sha == allowed[position]['repair']:
            position += 1
        return result

    return run_arm(arm, frame, sample['rows'], source, membership, model, checked)


def _import_gemini_state(root):
    state = core.read_json(root/x.OUTPUT/'PILOT_EXECUTION_MANIFEST.json')
    if state['status'] != 'BLOCKED' or state['reason'] != HTTP_ERROR or state['total_api_calls'] != 1:
        raise core.PilotError('GEMINI_TERMINAL_STATE_CHANGED')
    imported = copy.deepcopy(state)
    imported.update(requested_model=MODELS[0], imported_historical_arm=True,
                    model_substitution=False, full_test_exposure={'learners': 0, 'interactions': 0})
    return imported


def common_valid_rows(model_rows):
    valid_maps = {
        model: {row['target_interaction_id']: row for row in rows if row.get('llm_probability') is not None}
        for model, rows in model_rows.items()
    }
    common = set.intersection(*(set(rows) for rows in valid_maps.values())) if valid_maps else set()
    output = []
    for target in sorted(common):
        first = valid_maps[MODELS[0]][target]
        row = {
            'target_interaction_id': target,
            'actual_outcome': first.get('actual_outcome'),
            'frozen_bkt_probability': first.get('frozen_bkt_probability'),
        }
        for model in MODELS:
            row[f'{model}_probability'] = valid_maps[model][target]['llm_probability']
        output.append(row)
    return output


def _write_csv(path, rows, fields):
    with path.open('w', encoding='utf-8', newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction='ignore')
        writer.writeheader()
        writer.writerows(rows)


def _latency(usage):
    values = sorted(float(row['latency_ms']) for row in usage if row.get('latency_ms') is not None)
    if not values:
        return {'mean': None, 'median': None, 'p95': None}
    index = (len(values)-1)*.95
    lo, hi = math.floor(index), math.ceil(index)
    p95 = values[lo] if lo == hi else values[lo]+(values[hi]-values[lo])*(index-lo)
    return {'mean': statistics.fmean(values), 'median': statistics.median(values), 'p95': p95}


def _arm_summary(model, state):
    metrics = core.pair_metrics(state.get('rows', []))
    metric_map = {row['metric']: row for row in metrics}
    latency = _latency(state.get('usage', []))
    valid = state.get('valid_targets', 0)
    attempted = state.get('targets_attempted', 0)
    total_calls = state.get('total_api_calls', 0)
    token_means = {}
    for field in ('input_tokens', 'output_tokens', 'thought_tokens', 'total_tokens'):
        values = [row.get(field) for row in state.get('usage', []) if row.get(field) is not None]
        token_means[field] = statistics.fmean(values) if values else None
    return {
        'model': model, 'status': state.get('status'), 'reason': state.get('reason'),
        'targets_attempted': attempted, 'valid_n': valid,
        'valid_rate': valid/attempted if attempted else 0,
        'auc': metric_map.get('auc', {}).get('llm'),
        'log_loss': metric_map.get('log_loss', {}).get('llm'),
        'brier': metric_map.get('brier', {}).get('llm'),
        'rmse': metric_map.get('rmse', {}).get('llm'),
        'accuracy': metric_map.get('accuracy', {}).get('llm'),
        'mean_input_tokens': token_means['input_tokens'],
        'mean_output_tokens': token_means['output_tokens'],
        'mean_thought_tokens': token_means['thought_tokens'],
        'mean_total_tokens': token_means['total_tokens'],
        'mean_latency_ms': latency['mean'], 'median_latency_ms': latency['median'], 'p95_latency_ms': latency['p95'],
        'failure_rate': (attempted-valid)/attempted if attempted else 1,
        'api_dispatches': total_calls,
        'projected_47921_calls': 47921*total_calls/100 if state.get('status') == 'PASS' and attempted == 100 else None,
        'projected_serial_seconds': 47921*sum((row.get('latency_ms') or 0) for row in state.get('usage', []))/100/1000 if state.get('status') == 'PASS' and attempted == 100 else None,
        'estimated_cost': 'NOT_COMPUTED',
    }, metrics


def write_reports(root, directory, states):
    sample = core.read_json(directory/'PILOT_SAMPLE_FREEZE.json')
    model_rows = {model: states[model].get('rows', []) for model in MODELS}
    common = common_valid_rows(model_rows)
    comparisons = []
    operational = []
    for model in MODELS:
        summary, metrics = _arm_summary(model, states[model])
        operational.append(summary)
        for metric in metrics:
            comparisons.append({'model': model, **metric})
        prediction_fields = list(sample['rows'][0])+['llm_probability', 'category', 'schema_retry_count']
        _write_csv(directory/f'{model}_predictions.csv', states[model].get('rows', []), prediction_fields)
        usage_fields = ['call_id', 'sample_index', 'category', 'schema_retry', 'input_tokens', 'output_tokens',
                        'thought_tokens', 'total_tokens', 'latency_ms', 'finish_reason', 'model_version',
                        'network_requests', 'http_status']
        _write_csv(directory/f'{model}_usage.csv', states[model].get('usage', []), usage_fields)

    _write_csv(directory/'MULTIMODEL_PAIRED_COMPARISON.csv', comparisons,
               ['model', 'metric', 'paired_n', 'bkt', 'llm', 'llm_minus_bkt', 'difference_direction'])
    common_fields = ['target_interaction_id', 'actual_outcome', 'frozen_bkt_probability']+[f'{model}_probability' for model in MODELS]
    _write_csv(directory/'MULTIMODEL_COMMON_VALID_ROWS.csv', common, common_fields)
    operational_fields = list(operational[0])
    _write_csv(directory/'MULTIMODEL_OPERATIONAL_COMPARISON.csv', operational, operational_fields)

    errors = []
    for model in MODELS:
        state = states[model]
        errors.append(f'## {model}\n\nStatus: {state.get("status")}; reason: {state.get("reason") or "NONE"}; '
                      f'attempted: {state.get("targets_attempted", 0)}; valid: {state.get("valid_targets", 0)}; '
                      f'error counts: `{core.canonical(state.get("error_counts", {}))}`.\n')
    (directory/'MULTIMODEL_ERROR_AUDIT.md').write_text(
        '# Multi-model Error Audit\n\nEach technical error stops only its arm. No arm was retried after a terminal technical failure.\n\n'+'\n'.join(errors), encoding='utf-8')

    scale_rows = []
    for row in operational:
        scale_rows.append({key: row[key] for key in ('model', 'projected_47921_calls', 'projected_serial_seconds', 'estimated_cost')})
    scale_text = '\n'.join(f'- {row["model"]}: calls={row["projected_47921_calls"]}, serial_seconds={row["projected_serial_seconds"]}, cost={row["estimated_cost"]}' for row in scale_rows)
    (directory/'MULTIMODEL_COST_AND_SCALE_REPORT.md').write_text(
        '# Multi-model Cost and Scale Report\n\nProjections are emitted only for a completed 100-target arm. '
        'Cost is NOT_COMPUTED because no trustworthy pricing is frozen. No TEST data is loaded for planning.\n\n'+scale_text+'\n', encoding='utf-8')

    sections = []
    for row in operational:
        state = states[row['model']]
        sections.append(f'''## {row['model']}

Status = {row['status']}
Reason = {row['reason'] or 'NONE'}
Targets attempted = {row['targets_attempted']}
Valid predictions = {row['valid_n']}
AUC = {row['auc']}
LogLoss = {row['log_loss']}
Brier = {row['brier']}
RMSE = {row['rmse']}
Accuracy = {row['accuracy']}
Mean / median / p95 latency ms = {row['mean_latency_ms']} / {row['median_latency_ms']} / {row['p95_latency_ms']}
Mean input / output / thought / total tokens = {row['mean_input_tokens']} / {row['mean_output_tokens']} / {row['mean_thought_tokens']} / {row['mean_total_tokens']}
Failure categories = `{core.canonical(state.get('error_counts', {}))}`
Endpoint = api.shopaikey.com
Requested model = {row['model']}
Reported models = {sorted({u.get('model_version') for u in state.get('usage', []) if u.get('model_version')})}
Model substitution = NO
Accuracy-driven tuning = NO
''')
    report = f'''# Step 12L-X Multi-model Validation Report

Status = {'PASS' if all(state.get('status') == 'PASS' for state in states.values()) else 'PARTIAL'}
Requested Task = validation-only BKT versus four Direct-LLM arms under identical observable evidence
HUMAN VERIFY REQUIRED = YES

## Inputs and validation

Validation sample = 10 learners / 100 targets / seed 20260903
Sample SHA = {SAMPLE_SHA}
Endpoint family = api.shopaikey.com from local ENV
Prompt/task semantics identical = YES
Canonical request hashes identical = YES
Historical outputs imputed = NO
Held-out TEST exposure = 0 learners / 0 interactions
Original RQ1 unchanged = YES / CLOSED_IMMUTABLE

{''.join(sections)}
## BKT paired reference

BKT is recomputed descriptively on each model arm's identical valid rows. Failed LLM predictions are never imputed. See `MULTIMODEL_PAIRED_COMPARISON.csv`.

## Common-row analysis

COMMON_VALID_ROWS_ACROSS_ALL_MODELS = {len(common)}
No common-row predictive claim is made when this set is empty or too small.

## Cross-model operational comparison

See `MULTIMODEL_OPERATIONAL_COMPARISON.csv` and `MULTIMODEL_COST_AND_SCALE_REPORT.md` for valid rate, failures, token burden, latency and projections. Cost remains NOT_COMPUTED without reliable pricing.

## Research impact and boundaries

This is fitted specialized BKT versus zero-shot/general-purpose Direct LLM inference, not all possible LLM adaptation strategies. Validation metrics are descriptive. No winner is forced, no result is tuned away, and no pedagogical, universal-superiority or learning-gain claim is made.

Final Gate Status = WAITING_HUMAN
Recommended Next Step = human audit of freezes, transport equivalence, per-arm failures, paired-row handling and zero TEST exposure.
HUMAN VERIFY REQUIRED = YES

STOP. No full held-out TEST execution is authorized.
'''
    for name in (REPORT, 'MULTIMODEL_RESULTS.md'):
        (directory/name).write_text(report, encoding='utf-8')
    (root/REPORT).write_text(report, encoding='utf-8')
    draft = '''# NEXT REQUEST DRAFT - HUMAN REVIEW OF MULTI-MODEL VALIDATION\n\nDRAFT ONLY - NOT AUTHORIZATION.\n\nReview the model freezes, same-input evidence, per-arm terminal outcomes, paired BKT comparisons, operational burden and zero held-out TEST exposure. Decide separately whether any one-shot held-out protocol should be proposed.\n\nHUMAN VERIFY REQUIRED: YES.\n'''
    (directory/'NEXT_REQUEST_DRAFT.md').write_text(draft, encoding='utf-8')
    (root/'NEXT_REQUEST_DRAFT.md').write_text(draft, encoding='utf-8')

    status = 'PASS' if all(state.get('status') == 'PASS' for state in states.values()) else 'PARTIAL'
    manifest = {
        'status': status, 'created_at': core.now(), 'protocol_sha256': core.read_json(directory/FREEZE_JSON)['protocol_sha256'],
        'models': {model: states[model] for model in MODELS},
        'sample_sha256': SAMPLE_SHA, 'common_valid_rows': len(common),
        'full_test_exposure': {'learners': 0, 'interactions': 0},
        'full_test_authorized': False, 'historical_outputs_imputed': False,
        'human_verify_required': True, 'superiority_claimed': False,
    }
    core.write_json(directory/'MULTIMODEL_EXECUTION_MANIFEST.json', manifest)
    progress_path = root/'PIPELINE_PROGRESS.md'
    progress = progress_path.read_text(encoding='utf-8')
    summary = ', '.join(f'{model}={states[model].get("status")}/{states[model].get("reason") or "NONE"}' for model in MODELS)
    section = f'''<!-- STEP12LMM:START -->
## Step 12L-X Multi-model Validation

Status {status}. {summary}.
Same 100-target validation sample SHA {SAMPLE_SHA}; no resampling or imputation.
Original RQ1 remains CLOSED_IMMUTABLE. TEST exposure remains 0 learners / 0 interactions.
Human verification required. Artifacts: {OUTPUT.as_posix()}.
<!-- STEP12LMM:END -->'''
    if '<!-- STEP12LMM:START -->' in progress:
        start = progress.index('<!-- STEP12LMM:START -->')
        end = progress.index('<!-- STEP12LMM:END -->', start)+len('<!-- STEP12LMM:END -->')
        progress = progress[:start]+section+progress[end:]
    else:
        progress = progress.rstrip()+'\n\n'+section+'\n'
    progress_path.write_text(progress, encoding='utf-8')
    (directory/'PIPELINE_PROGRESS.md').write_bytes(progress_path.read_bytes())
    manifest['output_sha256'] = {
        path.name: core.file_sha(path) for path in directory.iterdir()
        if path.is_file() and path.name not in ('MULTIMODEL_EXECUTION_MANIFEST.json', 'MULTIMODEL_PACKAGE.zip')
    }
    core.write_json(directory/'MULTIMODEL_EXECUTION_MANIFEST.json', manifest)
    with zipfile.ZipFile(directory/'MULTIMODEL_PACKAGE.zip', 'w', zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(directory.rglob('*')):
            if path.is_file() and path.name != 'MULTIMODEL_PACKAGE.zip':
                archive.write(path, path.relative_to(directory).as_posix())
    return manifest


def orchestrate(root, directory, calls=None):
    verify(root, directory)
    states = {MODELS[0]: _import_gemini_state(root)}
    calls = calls or {}
    for model in EXECUTABLE_MODELS:
        states[model] = execute_arm(root, directory, model, calls.get(model))
    return write_reports(root, directory, states)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('mode', choices=['prepare', 'execute', 'report'])
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[2]
    try:
        directory = prepare(root) if args.mode != 'report' else root/OUTPUT
        if args.mode == 'prepare':
            print(core.canonical({'status': 'PREPARED_NO_CALLS', 'models': MODELS, 'sample_sha': SAMPLE_SHA}))
            return 0
        if args.mode == 'execute':
            manifest = orchestrate(root, directory)
        else:
            states = {MODELS[0]: _import_gemini_state(root)}
            for model in EXECUTABLE_MODELS:
                states[model] = core.read_json(directory/'arms'/model/'PILOT_EXECUTION_MANIFEST.json')
            manifest = write_reports(root, directory, states)
        print(core.canonical({'status': manifest['status'], 'models': {
            model: {'status': state['status'], 'reason': state.get('reason'), 'attempted': state.get('targets_attempted'), 'valid': state.get('valid_targets')}
            for model, state in manifest['models'].items()}, 'full_test_exposure': manifest['full_test_exposure']}))
        return 0 if manifest['status'] == 'PASS' else 2
    except core.PilotError as exc:
        print(core.canonical({'status': 'BLOCKED', 'reason': str(exc), 'full_test_exposure': {'learners': 0, 'interactions': 0}}))
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
