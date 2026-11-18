"""Step 12L-X: timeout-only 180-second validation pilot; never runs TEST."""
from __future__ import annotations

import argparse
import copy
import json
import subprocess
import time
from pathlib import Path

from research_plan.final_experiments import rq1_llm_2048_pilot as previous

core = previous.core
old = previous.old
parent = previous.parent
MODEL = previous.MODEL
OUTPUT = Path('final_research/rq1_llm_baseline/pilot_validation_timeout180')
REQUEST = Path('artifacts/local')
FREEZE_JSON = 'DIRECT_LLM_TIMEOUT180_TECHNICAL_FREEZE.json'

CREDENTIAL = 'CREDENTIAL_ERROR'
HTTP_ERROR = 'PROVIDER_HTTP_ERROR'
MODEL_UNAVAILABLE = 'MODEL_UNAVAILABLE'
RATE_LIMIT = 'RATE_LIMIT_ERROR'
TIMEOUT = 'CLIENT_TIMEOUT_AFTER_DISPATCH'
EXHAUSTED = 'OUTPUT_EXHAUSTED_NO_TEXT'
INVALID = 'SUCCESS_SCHEMA_INVALID'
VALID = 'VALID_PROBABILITY'
STOP_CATEGORIES = (CREDENTIAL, HTTP_ERROR, MODEL_UNAVAILABLE, RATE_LIMIT, TIMEOUT, EXHAUSTED)
CATEGORIES = (*STOP_CATEGORIES, INVALID, VALID)


def configuration(root):
    return previous.configuration(root)


def classify(result):
    """Map transport evidence to the frozen Step 12L-X terminal taxonomy."""
    result = copy.deepcopy(result)
    category = result.get('category')
    status = result.get('http_status')
    dispatched = result.get('network_requests')
    uncertain = bool(result.get('outcome_uncertain'))

    if uncertain and dispatched and status in (None, 0):
        result.update(category=TIMEOUT, probability=None, pending_or_uncertain=True)
        return result
    if category in (VALID, INVALID, EXHAUSTED, CREDENTIAL, MODEL_UNAVAILABLE, RATE_LIMIT):
        return result
    if category == previous.VALID:
        result['category'] = VALID
        return result
    if category == previous.INVALID:
        result['category'] = INVALID
        return result
    if category == previous.EXHAUSTED:
        result['category'] = EXHAUSTED
        return result
    if category in ('CREDENTIAL_ERROR', 'MODEL_UNAVAILABLE', 'RATE_LIMIT_ERROR'):
        return result

    # Real provider results still carry the frozen raw envelope. Reuse the audited
    # 2048 parser, then translate its generic transport category.
    if result.get('raw_response') is not None:
        result = previous.classify(result)
        category = result.get('category')
        if result.get('outcome_uncertain') and result.get('network_requests') and result.get('http_status') in (None, 0):
            result.update(category=TIMEOUT, probability=None, pending_or_uncertain=True)
            return result
        translations = {
            previous.VALID: VALID,
            previous.INVALID: INVALID,
            previous.EXHAUSTED: EXHAUSTED,
            'PROVIDER_TRANSPORT_ERROR': HTTP_ERROR,
        }
        result['category'] = translations.get(category, category)
        return result

    result.update(category=HTTP_ERROR, probability=None, pending_or_uncertain=False)
    return result


def _prior_timeout_record(prior_dir, state):
    raw = [json.loads(line) for line in (prior_dir/'direct_llm_validation_raw_outputs.jsonl').read_text(encoding='utf-8').splitlines()]
    if len(raw) != 2:
        raise core.PilotError('PRIOR_TIMEOUT_RECORD_COUNT_CHANGED')
    pending = raw[-1]
    response = pending.get('response') or {}
    if (state.get('targets_attempted') != 2 or state.get('valid_targets') != 1 or
            state.get('pending_call') != {k: pending[k] for k in ('call_id', 'sample_index', 'started_at', 'request_sha256', 'schema_retry')} or
            response.get('network_requests') != 1 or not response.get('outcome_uncertain') or
            response.get('http_status') not in (None, 0)):
        raise core.PilotError('PRIOR_TIMEOUT_EVIDENCE_CHANGED')
    return pending


def verify(root, directory):
    previous.verify(root, root/previous.OUTPUT)
    old.verify(root, directory)
    protocol = core.read_json(directory/FREEZE_JSON)
    core.validate_protocol(protocol)
    prior = core.read_json(root/previous.OUTPUT/previous.FREEZE_JSON)
    if protocol['config'] != prior['config']:
        raise core.PilotError('UNAUTHORIZED_CONFIG_CHANGE')
    unchanged = ('system_prompt', 'user_prompt_template', 'repair_instruction', 'output_schema',
                 'history_serialization', 'history_selection')
    if any(protocol[key] != prior[key] for key in unchanged):
        raise core.PilotError('UNAUTHORIZED_TASK_CHANGE')
    if prior['timeout_seconds'] != 60 or protocol['timeout_seconds'] != 180:
        raise core.PilotError('TIMEOUT_ONLY_REVISION_CHANGED')


def prepare(root, output=None):
    prior_dir = root/previous.OUTPUT
    previous.verify(root, prior_dir)
    frame, sample, _ = old.load_frozen_inputs(root)
    directory = Path(output) if output else root/OUTPUT
    if (directory/'PILOT_BINDINGS.json').exists():
        verify(root, directory)
        return directory
    if directory.exists() and any(directory.iterdir()):
        raise core.PilotError('EXISTING_UNBOUND_TIMEOUT180_DIRECTORY')

    prior = core.read_json(prior_dir/previous.FREEZE_JSON)
    state = core.read_json(prior_dir/'PILOT_EXECUTION_MANIFEST.json')
    pending = _prior_timeout_record(prior_dir, state)
    protocol = copy.deepcopy(prior)
    parent_sha = protocol.pop('protocol_sha256')
    protocol.update(
        version='rq1-direct-llm-timeout180-validation-8.0.0',
        created_at=core.now(),
        parent_protocol_sha256=parent_sha,
        timeout_seconds=180,
        technical_change={'timeout_seconds': {'from': 60, 'to': 180}},
        request_sha256=core.file_sha(REQUEST),
        user_authorization='Step 12L-X uploaded human decision; validation-only timeout revision',
        error_categories=list(CATEGORIES),
        timeout_policy='After dispatch with no trustworthy completed response by 180s: no retry, preserve pending/uncertain, stop.',
        output_exhaustion_policy='MAX_TOKENS without usable visible probability: no retry, stop.',
        invalid_policy='One frozen schema-only repair for visible invalid output; stop if final invalid rate exceeds 10%.',
        clean_rerun=True,
        historical_outputs_mixed=False,
        thinking_configuration_change=False,
        other_config_changes=False,
        scale_projection={'interactions': 47921, 'purpose': 'planning only; no TEST loading or inference'},
    )
    protocol['protocol_sha256'] = core.digest(protocol)

    allowed = core.read_json(prior_dir/'OUTBOUND_REQUEST_ALLOWLIST.json')
    recalculated = []
    for row in sample['rows']:
        payload = core.target_payload(frame, row)
        recalculated.append({
            'target_interaction_id': row['target_interaction_id'],
            'initial': core.digest(core.make_request_body(protocol, payload, False)),
            'repair': core.digest(core.make_request_body(protocol, payload, True)),
        })
    if recalculated != allowed:
        raise core.PilotError('OUTBOUND_BODY_CHANGED_WITH_TIMEOUT')

    directory.mkdir(parents=True, exist_ok=True)
    for name in ('PILOT_SAMPLE_FREEZE.json', 'PILOT_SAMPLE_FREEZE.csv', 'MODEL_INPUTS.jsonl'):
        (directory/name).write_bytes((prior_dir/name).read_bytes())
    (directory/'HUMAN_REQUEST.md').write_bytes(REQUEST.read_bytes())
    core.freeze_json(directory/FREEZE_JSON, protocol)
    (directory/'DIRECT_LLM_TIMEOUT180_TECHNICAL_FREEZE.md').write_text(
        '# Step 12L-X Timeout-Only Technical Freeze\n\n'
        'Only timeout changes: 60 seconds -> 180 seconds. The validation sample, endpoint, model, prompt, history, schema, decoding and output budget remain unchanged. No TEST execution is authorized.\n\n'
        '```json\n'+json.dumps(protocol, indent=2)+'\n```\n', encoding='utf-8')
    core.freeze_json(directory/'PRIOR_2048_PARTIAL_RUN_RETIREMENT.json', {
        'PARTIAL_TECHNICAL_RUN': True,
        'RETIRED_AS_FINAL_VALIDATION_PILOT': True,
        'REASON': TIMEOUT,
        'prior_directory': previous.OUTPUT.as_posix(),
        'prior_files_sha256': parent.snapshot(prior_dir),
        'pending_uncertain_call_preserved_exactly': pending,
        'prior_calls': state['total_api_calls'],
        'prior_valid_probabilities': state['valid_targets'],
        'historical_outputs_used_in_new_metrics': False,
        'historical_call_recovered_replayed_or_queried': False,
    })
    core.freeze_json(directory/'OUTBOUND_REQUEST_ALLOWLIST.json', allowed)
    core.freeze_json(directory/'HUMAN_EXPORT_AUTHORIZATION.json', {
        'status': 'APPROVED',
        'scope': 'STEP12LX_TIMEOUT180_VALIDATION_ONLY',
        'request_sha256': core.file_sha(REQUEST),
        'authorization_evidence': [
            'User explicitly approved transmitting at most 100 de-identified validation targets to api.shopaikey.com with gemini-3.7-flash and max_output_tokens=2048; no TEST data.',
            'Step 12L-X human verify decision explicitly authorizes the timeout-only 60s -> 180s clean validation rerun.',
        ],
        'requested_model': MODEL,
        'provider_hostname': protocol['config']['provider_hostname'],
        'max_targets': 100,
        'max_learners': 10,
        'max_calls_per_target': 2,
        'max_output_tokens': 2048,
        'timeout_seconds': 180,
        'full_test_authorized': False,
        'sample_rows_sha256': old.SAMPLE_SHA,
        'allowed': ['relative order', 'opaque skill_id', 'strictly historical binary outcomes', 'target_skill_id'],
        'forbidden': ['learner_id', 'PII', 'target/future outcomes', 'question/options/keys', 'BKT/PFA/prior', 'Graph', 'WebDev'],
    })
    core.freeze_json(directory/'DIRECT_EXECUTION_CONFIRMATION_RECORD.json', {
        'status': 'AUTHORIZED_VALIDATION_ONLY',
        'provider_hostname': protocol['config']['provider_hostname'],
        'model': MODEL,
        'max_output_tokens': 2048,
        'timeout_seconds': 180,
        'maximum_validation_targets': 100,
        'sample_sha256': old.SAMPLE_SHA,
        'held_out_test_authorized': False,
        'held_out_test_exposure': {'learners': 0, 'interactions': 0},
    })
    (directory/'LLM_HISTORY_LEAKAGE_AUDIT.md').write_text(
        '# Step 12L-X Leakage Audit\n\nPASS_OFFLINE before first dispatch.\n\n'
        'The frozen sample remains 10 validation learners / 100 targets / seed 20260903. '
        'All initial and repair request hashes are byte-equivalent to Step 12L-W. Only the client wait timeout changes. '
        'Payloads contain relative order, opaque skill IDs, strictly historical binary outcomes and target skill only. '
        'No learner identifier, PII, target/future outcome, question content, key, BKT/PFA/prior output, Graph or WebDev data is sent. '
        'Historical outputs are preservation evidence only and never enter new metrics. TEST exposure remains zero.\n\n'+parent.FAIRNESS+'\n',
        encoding='utf-8')

    files = [Path('research_plan/final_experiments')/name for name in (
        'rq1_llm_timeout180_pilot.py', 'rq1_llm_timeout180_report.py', 'rq1_llm_timeout180_bridge.mjs',
        'test_rq1_llm_timeout180_pilot.py', 'test_rq1_llm_timeout180_bridge.mjs',
        'rq1_llm_2048_pilot.py', 'rq1_llm_2048_report.py', 'rq1_llm_37_bridge.mjs')]
    history = (*old.HISTORY, old.OUTPUT, previous.previous.OUTPUT, previous.OUTPUT)
    core.freeze_json(directory/'PILOT_BINDINGS.json', {
        'created_at': core.now(),
        'files': parent.snapshot(directory),
        'implementation_sha256': {path.as_posix(): core.file_sha(root/path) for path in files},
        'historical_files': {path.as_posix(): parent.snapshot(root/path) for path in history},
    })
    verify(root, directory)
    return directory


def provider_call(root, body, config, base):
    packet = {'body': body, 'model': MODEL, 'envModel': config['env_model_before_override'], 'baseUrl': base}
    try:
        completed = subprocess.run(
            ['node', str(root/'research_plan/final_experiments/rq1_llm_timeout180_bridge.mjs')],
            input=core.canonical(packet), text=True, encoding='utf-8', capture_output=True,
            timeout=195, cwd=root)
        raw = json.loads(completed.stdout)
        base_result = previous.previous.checked_result(body, raw)
        base_result['configured_timeout_ms'] = raw.get('configured_timeout_ms')
        return classify(base_result)
    except subprocess.TimeoutExpired:
        return classify({'category': HTTP_ERROR, 'probability': None, 'text': '',
                         'outcome_uncertain': True, 'network_requests': None,
                         'technical_detail': 'BRIDGE_PROCESS_TIMEOUT_NO_DISPATCH_EVIDENCE'})
    except (OSError, ValueError, json.JSONDecodeError):
        return classify({'category': HTTP_ERROR, 'probability': None, 'text': '',
                         'outcome_uncertain': False, 'network_requests': None,
                         'technical_detail': 'SDK_BRIDGE_RESULT_UNAVAILABLE'})


def run_pilot(directory, frame, sample, protocol, membership, call):
    core.validate_protocol(protocol)
    parent.assert_validation_only(frame, sample, membership)
    if not sample:
        raise core.PilotError('EMPTY_PILOT_REJECTED')
    payloads = [core.target_payload(frame, row) for row in sample]
    state = {
        'status': 'RUNNING', 'reason': None, 'started_at': core.now(), 'first_call_at': None,
        'finished_at': None, 'total_targets': len(sample), 'targets_attempted': 0,
        'total_api_calls': 0, 'completed_model_targets': 0, 'visible_model_responses': 0,
        'schema_invalid_outputs': 0, 'schema_retries': 0, 'final_schema_invalid_targets': 0,
        'valid_targets': 0, 'error_counts': {category: 0 for category in STOP_CATEGORIES},
        'rows': [], 'usage': [], 'pending_call': None, 'preflight_status': 'NOT_RUN',
        'sample_rows_sha256': core.digest(sample), 'protocol_sha256': protocol['protocol_sha256'],
        'full_test_exposure': {'learners': 0, 'interactions': 0}, 'full_test_authorized': False,
        'historical_outputs_mixed': False, 'configured_timeout_seconds': 180,
    }
    marker = directory/'PILOT_EXECUTION_MANIFEST.json'
    core.freeze_json(marker, state)

    for index, (selected, payload) in enumerate(zip(sample, payloads)):
        row = dict(selected, llm_probability=None, category=None, schema_retry_count=0)
        state['targets_attempted'] += 1
        for retry in range(2):
            body = core.make_request_body(protocol, payload, bool(retry))
            stamp = core.now()
            record = {
                'call_id': f'timeout180-validation-{index+1:03d}-{retry}',
                'sample_index': index, 'started_at': stamp,
                'request_sha256': core.digest(body), 'schema_retry': bool(retry),
            }
            state['first_call_at'] = state['first_call_at'] or stamp
            state['total_api_calls'] += 1
            state['schema_retries'] += int(bool(retry))
            row['schema_retry_count'] = retry
            state['pending_call'] = record
            core.write_json(marker, state)
            core.append_jsonl(directory/'CALL_ATTEMPTS.jsonl', record)
            started = time.perf_counter()
            try:
                result = classify(call(body))
            except core.PilotError:
                raise
            except Exception:
                result = {
                    'category': HTTP_ERROR, 'text': '', 'probability': None,
                    'outcome_uncertain': False, 'pending_or_uncertain': False,
                    'technical_detail': 'UNEXPECTED_CALL_FAILURE',
                    'latency_ms': round((time.perf_counter()-started)*1000, 3), 'network_requests': None,
                }
            category = result.get('category')
            if category not in CATEGORIES:
                raise core.PilotError('UNCLASSIFIED_RESPONSE_STOP')
            core.append_jsonl(directory/'direct_llm_validation_raw_outputs.jsonl', {
                **record, 'received_at': core.now(), 'response': result,
            })
            usage = {key: result.get(key) for key in (
                'input_tokens', 'output_tokens', 'thought_tokens', 'total_tokens', 'latency_ms',
                'finish_reason', 'model_version', 'network_requests', 'http_status')}
            usage.update(call_id=record['call_id'], sample_index=index, category=category, schema_retry=bool(retry))
            state['usage'].append(usage)
            state['pending_call'] = record if category == TIMEOUT else None
            row['category'] = category
            if category in STOP_CATEGORIES:
                state['error_counts'][category] += 1
                state.update(status='PARTIAL' if state['completed_model_targets'] else 'BLOCKED', reason=category)
                break
            state['visible_model_responses'] += 1
            if category == VALID:
                row['llm_probability'] = result.get('probability')
                if row['llm_probability'] is None:
                    row['llm_probability'] = core.parse_probability(result['text'])
                break
            state['schema_invalid_outputs'] += 1

        state['rows'].append(row)
        if row['category'] not in STOP_CATEGORIES:
            state['completed_model_targets'] += 1
            state['valid_targets'] += int(row['llm_probability'] is not None)
            state['final_schema_invalid_targets'] += int(row['llm_probability'] is None)
            if state['final_schema_invalid_targets']/state['completed_model_targets'] > .10:
                state.update(status='PARTIAL', reason='FINAL_SCHEMA_INVALID_RATE_EXCEEDS_10_PERCENT')
        if index == 0:
            state['preflight_status'] = 'PASS' if row['llm_probability'] is not None else 'FAILED'
        core.write_json(marker, state)
        print(f"validation timeout180 target {index+1}/{len(sample)}; category={row['category']}; calls={state['total_api_calls']}", flush=True)
        if state['reason']:
            break
    else:
        state['status'] = 'PASS'
    state['finished_at'] = core.now()
    core.write_json(marker, state)
    return state


def execute(root, directory, call=None):
    verify(root, directory)
    if (directory/'PILOT_EXECUTION_MANIFEST.json').exists():
        raise core.PilotError('PILOT_REPLAY_REJECTED')
    frame, sample, membership = old.load_frozen_inputs(root)
    protocol = core.read_json(directory/FREEZE_JSON)
    config, _, base = configuration(root)
    if protocol['config'] != config:
        raise core.PilotError('FROZEN_CONFIG_CHANGED')
    auth = core.read_json(directory/'HUMAN_EXPORT_AUTHORIZATION.json')
    if auth['status'] != 'APPROVED' or auth['scope'] != 'STEP12LX_TIMEOUT180_VALIDATION_ONLY' or auth['full_test_authorized']:
        raise core.PilotError('HUMAN_AUTHORIZATION_INVALID')
    allowed = core.read_json(directory/'OUTBOUND_REQUEST_ALLOWLIST.json')
    position = 0

    def checked(body):
        nonlocal position
        sha = core.digest(body)
        if position >= len(allowed) or sha not in (allowed[position]['initial'], allowed[position]['repair']):
            raise core.PilotError('OUTBOUND_VALIDATION_HASH_REJECTED')
        result = classify(call(body) if call else provider_call(root, body, config, base))
        if result['category'] == VALID or sha == allowed[position]['repair']:
            position += 1
        return result

    return run_pilot(directory, frame, sample['rows'], protocol, membership, checked)


def main():
    from research_plan.final_experiments.rq1_llm_timeout180_report import write_reports
    parser = argparse.ArgumentParser()
    parser.add_argument('mode', choices=['prepare', 'execute', 'report'])
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[2]
    try:
        directory = prepare(root) if args.mode != 'report' else root/OUTPUT
        if args.mode == 'prepare':
            print(core.canonical({'status': 'PREPARED_NO_CALLS', 'model': MODEL, 'timeout_seconds': 180,
                                  'max_output_tokens': 2048, 'sample_sha': old.SAMPLE_SHA}))
            return 0
        if args.mode == 'execute':
            execute(root, directory)
        write_reports(root, directory)
        state = core.read_json(directory/'PILOT_EXECUTION_MANIFEST.json')
        print(core.canonical({key: state[key] for key in (
            'status', 'reason', 'targets_attempted', 'valid_targets', 'total_api_calls', 'full_test_exposure')}))
        return 0 if state['status'] == 'PASS' else 2
    except core.PilotError as exc:
        print(core.canonical({'status': 'BLOCKED', 'reason': str(exc)}))
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
