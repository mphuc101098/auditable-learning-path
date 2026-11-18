"""Step 12M-. separately frozen, single-dispatch infrastructure recovery."""
from __future__ import annotations

import argparse
import csv
import io
import json
import os
import re
import ssl
import time
import urllib.error
import urllib.request
from collections import Counter
from contextlib import contextmanager
from pathlib import Path

import pandas as pd

from research_plan.final_experiments import rq1_llm_heldout_balanced as base

ROOT = base.ROOT
SOURCE = base.OUTPUT
OUTPUT = ROOT / 'final_research/rq1_llm_baseline/gemini_transport_recovery'
REQUEST = Path('artifacts/local')
MODEL = 'gemini-3.7-flash'
EXPECTED = {base.VALID: 2564, base.RATE_LIMIT: 2125, base.CREDENTIAL: 300, base.HTTP_ERROR: 11}
PROTOCOL_SHA = 'de19ae3cee4a1443a5080ff12942a7a2fdec22fe476c65cf0034ed5f2bd8fd34'
FREEZE = 'GEMINI_TRANSPORT_RECOVERY_FREEZE.json'
PROGRESS = 'GEMINI_RECOVERY_PROGRESS.json'
REPORT = 'STEP_12M_D_GEMINI_TRANSPORT_RECOVERY_REPORT.md'


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


@contextmanager
def run_lock(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        stream = path.open('x', encoding='utf-8')
    except FileExistsError:
        raise RuntimeError('RUN_LOCK_EXISTS; inspect owner before manual recovery') from None
    try:
        with stream:
            stream.write(json.dumps(dict(pid=os.getpid(), created_at=base.now())))
            stream.flush()
            os.fsync(stream.fileno())
        yield
    finally:
        path.unlink()


def eligibility(row):
    if row.get('category') == base.VALID or row.get('probability') is not None or row.get('text'):
        return 'INELIGIBLE', 'Valid or semantic output is never recoverable'
    if row.get('category') == base.RATE_LIMIT and row.get('http_status') == 429:
        return 'ELIGIBLE', 'HTTP 429 gateway rate-limit rejection; no semantic response'
    if row.get('category') == base.HTTP_ERROR and row.get('http_status') == 524:
        return 'ELIGIBLE', 'HTTP 524 gateway timeout; no semantic response'
    return 'RECOVERY_ELIGIBILITY_UNCERTAIN', 'HTTP status alone insufficient; original raw error body unavailable; human review required'


def paths(cache, case_id):
    require(re.fullmatch(r'CASE_\d{4}', case_id) is not None, 'INVALID_CASE_ID')
    directory = cache / case_id
    return dict(receipt=directory / 'recovery.dispatch.json', result=directory / 'recovery.result.json')


def dispatch_once(cache, case_id, body, call):
    target = paths(cache, case_id)
    sha = base.digest(body)
    if target['result'].exists():
        require(target['receipt'].exists(), 'TERMINAL_WITHOUT_RECEIPT')
        result = base.read_json(target['result'])
        require(result['request_sha256'] == sha, 'RECOVERY_REQUEST_CHANGED')
        require(base.read_json(target['receipt'])['request_sha256'] == sha, 'RECOVERY_RECEIPT_CHANGED')
        return result
    target['receipt'].parent.mkdir(parents=True, exist_ok=True)
    receipt = dict(case_id=case_id, model=MODEL, request_sha256=sha,
                   cache_key=base.transport.cache_key(MODEL, body, base.ENDPOINT),
                   endpoint=base.ENDPOINT, reserved_at=base.now(), pid=os.getpid())
    try:
        with target['receipt'].open('x', encoding='utf-8') as stream:
            json.dump(receipt, stream, indent=2)
            stream.flush()
            os.fsync(stream.fileno())
    except FileExistsError:
        require(base.read_json(target['receipt'])['request_sha256'] == sha, 'RECOVERY_RECEIPT_CHANGED')
        raw = dict(category=base.TIMEOUT, probability=None,
                   technical_detail='UNCERTAIN_RESERVED_DISPATCH; REPLAY_FORBIDDEN')
    else:
        try:
            raw = call(body)
            require(isinstance(raw, dict), 'INVALID_PROVIDER_ENVELOPE')
        except Exception as exc:
            raw = dict(category=base.TIMEOUT, probability=None,
                       technical_detail='UNCERTAIN_DISPATCH:' + type(exc).__name__)
    normalized = base.normalize_provider_result(raw, requested_model=MODEL)
    result = dict(normalized, case_id=case_id, model=MODEL, request_sha256=sha,
                  cached_at=base.now(), recovery_status='RECOVERY_VALID' if normalized['category'] == base.VALID else 'RECOVERY_FAILED')
    base.write_json_atomic(target['result'], result)
    return result


def has_billing_signal(text):
    lowered = text.lower()
    return any(phrase in lowered for phrase in (
        'insufficient balance', 'insufficient funds', 'insufficient credit', 'balance exhausted',
        'pool exhausted', 'pool unavailable', 'billing required', 'payment required',
        'quota exhausted', 'quota exceeded', 'insufficient_quota', 'no available channel',
        'no available key', 'no available credential', 'credit balance', 'out of credits',
        'not enough balance', 'not enough quota', '\u4f59\u989d\u4e0d\u8db3', '\u989d\u5ea6\u4e0d\u8db3'))


def sanitize(text, key):
    if key:
        text = text.replace(key, '[REDACTED]')
    text = re.sub(r'(?i)Bearer\s+[^\s"<>]+', 'Bearer [REDACTED]', text)
    return re.sub(r'\bsk-[A-Za-z0-9_-]+', '[REDACTED]', text)


def stop_reason(result, rate_streak):
    if result.get('infrastructure_signal'):
        return result['infrastructure_signal']
    if result['category'] == base.CREDENTIAL:
        return 'CREDENTIAL_OR_POOL_UNAVAILABLE'
    if result['category'] in (base.IDENTITY_MISMATCH, base.MODEL_UNAVAILABLE):
        return 'MODEL_OR_IDENTITY_MISMATCH'
    if rate_streak >= 3:
        return 'SUSTAINED_RATE_LIMIT_3_CONSECUTIVE'
    return None


def provider_call(body, key):
    request = urllib.request.Request(base.ENDPOINT, data=base.canonical(body).encode(), method='POST',
        headers={'Authorization': 'Bearer ' + key, 'Content-Type': 'application/json', 'Accept': 'application/json'})
    opener = urllib.request.build_opener(base.transport.NoRedirect(),
        urllib.request.HTTPSHandler(context=ssl.create_default_context()))
    started, status, raw_text = time.perf_counter(), None, ''
    try:
        try:
            with opener.open(request, timeout=180) as response:
                status = response.status
                raw_text = response.read().decode('utf-8', errors='replace')
        except urllib.error.HTTPError as exc:
            status = exc.code
            raw_text = exc.read().decode('utf-8', errors='replace')
        try:
            raw = json.loads(raw_text)
        except ValueError:
            raw = None
        result = base.transport.classify_response(raw, status, MODEL)
        # Inspect errors, not a successful model's semantic output, for capacity signals.
        error_text = raw_text if status is None or not 200 <= status < 300 else json.dumps(raw.get('error', {})) if isinstance(raw, dict) else ''
        if status == 402 or has_billing_signal(error_text):
            result['infrastructure_signal'] = 'POOL_OR_BILLING_UNAVAILABLE'
    except (OSError, TimeoutError, urllib.error.URLError) as exc:
        result = dict(category=base.TIMEOUT, probability=None, http_status=status,
                      technical_detail='NETWORK_OUTCOME_UNCERTAIN:' + type(exc).__name__)
    result['raw_http_body_redacted'] = sanitize(raw_text, key)
    result['text'] = sanitize(result.get('text', ''), key)
    result['latency_ms'] = round((time.perf_counter() - started) * 1000, 3)
    result['endpoint'] = base.ENDPOINT
    result['credential_persisted'] = False
    return result


def csv_text(rows, fields=None):
    output = io.StringIO(newline='')
    fields = fields or list(rows[0])
    writer = csv.DictWriter(output, fieldnames=fields, lineterminator='\n')
    writer.writeheader()
    writer.writerows(rows)
    return output.getvalue()


def freeze_text(path, text):
    if path.exists():
        require(path.read_text(encoding='utf-8') == text, 'IMMUTABLE_FREEZE_CHANGED:' + path.name)
    else:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open('x', encoding='utf-8', newline='') as stream:
            stream.write(text)


def verify_original():
    base.verify_sources()
    base.verify_subset()
    protocol = base.read_json(SOURCE / 'HELDOUT_LLM_EXECUTION_PROTOCOL_FREEZE.json')
    unsigned = {k: v for k, v in protocol.items() if k != 'protocol_sha256'}
    require(protocol['protocol_sha256'] == PROTOCOL_SHA == base.digest(unsigned), 'SOURCE_PROTOCOL_CHANGED')
    require(base.file_sha(Path(base.__file__)) == protocol['implementation_sha256'], 'FROZEN_RUNNER_CHANGED')
    require(base.file_sha(Path(base.parser_v2.__file__)) == protocol['parser']['implementation_sha256'], 'FROZEN_PARSER_CHANGED')
    for model in base.MODELS:
        manifest = base.read_json(SOURCE / f'{model}_cache_manifest.json')
        require(manifest['dispatch_receipts'] == manifest['terminal_results'] == 5000, 'SOURCE_CACHE_COUNT')
        actual_paths = {p.relative_to(SOURCE).as_posix() for p in (SOURCE / 'cache' / model).rglob('*.json')}
        require(actual_paths == set(manifest['files']), 'SOURCE_CACHE_FILE_SET_CHANGED')
        for relative, sha in manifest['files'].items():
            require(base.file_sha(SOURCE / relative) == sha, 'SOURCE_CACHE_SHA_MISMATCH:' + relative)
    return {p.relative_to(SOURCE).as_posix(): base.file_sha(p) for p in sorted(SOURCE.rglob('*')) if p.is_file()}


def prepare():
    OUTPUT.mkdir(parents=True, exist_ok=True)
    print('Verifying immutable source artifacts (offline).', flush=True)
    originals_sha = verify_original()
    cases = base.build_cases()
    metadata = [{k: v for k, v in case.items() if k != 'user'} for case in cases]
    require(metadata == base.read_json(SOURCE / 'HELDOUT_CASE_INPUT_MANIFEST.json'), 'CASE_INPUT_CHANGED')
    originals, rows = {}, []
    for case in cases:
        body = base.chat_body(MODEL, base.SYSTEM_PROMPT, case['user'])
        oldpaths = base.cache_paths(SOURCE / 'cache', case['case_id'], body)
        require(all(p.is_file() for p in oldpaths.values()), 'ORIGINAL_RECEIPT_OR_RESULT_MISSING')
        receipt, result = (base.read_json(oldpaths[k]) for k in ('receipt', 'result'))
        require(receipt['request_sha256'] == result['request_sha256'] == base.digest(body), 'ORIGINAL_REQUEST_CHANGED')
        require(receipt['endpoint'] == base.ENDPOINT and result['model'] == MODEL, 'ORIGINAL_TRANSPORT_CHANGED')
        require(receipt['case_id'] == result['case_id'] == case['case_id'], 'ORIGINAL_CASE_ID_CHANGED')
        originals[case['case_id']] = result
        if result['category'] == base.VALID:
            continue
        decision, reason = eligibility(result)
        rows.append(dict(case_id=case['case_id'], subset_order=case['subset_order'],
            original_category=result['category'], original_http_status=result.get('http_status'),
            original_dispatch_receipt_exists='YES', original_valid_prediction_exists='NO',
            frozen_subset_membership='YES', original_request_sha256=base.digest(body),
            original_cache_key=receipt['cache_key'], original_result_sha256=base.file_sha(oldpaths['result']),
            eligibility=decision, infrastructure_evidence=reason))
    require(dict(Counter(r['category'] for r in originals.values())) == EXPECTED, 'ORIGINAL_FAILURE_COUNTS_MISMATCH')
    require(len(rows) == 2436, 'CANDIDATE_COUNT_MISMATCH')
    require(sum(row['eligibility'] == 'ELIGIBLE' for row in rows) == 2136, 'ELIGIBLE_SET_CHANGED')
    candidate_text = csv_text(rows)
    freeze_text(OUTPUT / 'GEMINI_TRANSPORT_RECOVERY_CASES.csv', candidate_text)
    freeze_text(OUTPUT / 'ORIGINAL_SOURCE_SHA256.json', json.dumps(originals_sha, indent=2) + '\n')
    freeze_path = OUTPUT / FREEZE
    existing = base.read_json(freeze_path) if freeze_path.exists() else None
    freeze = dict(version='step12m-d-v1', created_at=existing['created_at'] if existing else base.now(),
        status='FROZEN_BEFORE_FIRST_RECOVERY_CALL', source_run='STEP_12M_C',
        source_protocol_sha256=PROTOCOL_SHA, subset_sha256=base.EXPECTED_SUBSET_SHA,
        subset_size=5000, represented_learners=604, zero_eligible_learners=21,
        original_counts=EXPECTED, candidate_cases=2436, eligible_cases=2136, uncertain_cases=300,
        candidate_set_sha256=base.digest(rows), candidate_csv_sha256=base.file_sha(OUTPUT / 'GEMINI_TRANSPORT_RECOVERY_CASES.csv'),
        original_tree_sha256=base.digest(originals_sha), model=MODEL, endpoint=base.ENDPOINT,
        parser_v2_sha256=base.EXPECTED_PARSER_SHA, system_prompt_sha256=base.digest(base.SYSTEM_PROMPT),
        transport_implementation_sha256=base.file_sha(Path(base.transport.__file__)),
        analysis_implementation_sha256=base.file_sha(ROOT / 'research_plan/final_experiments/rq1_methods.py'),
        implementation_sha256=base.file_sha(Path(__file__)), request_sha256=base.file_sha(REQUEST),
        generation=dict(temperature=0, top_p=1, max_tokens=2048, stream=False), timeout_seconds=180,
        concurrency=1, order='ascending_original_subset_order', maximum_recovery_dispatches_per_case=1,
        retries=0, selection_uses_outcomes=False, selection_uses_bkt=False, selection_uses_metrics=False,
        selection_uses_failure_and_infrastructure_only=True,
        billing_exhaustion_context='HUMAN_ATTESTED; not independently verified per original error',
        credential_decision='300 HTTP403 held for human review; original raw error bodies unavailable',
        fail_safe='Explicit billing/pool or any credential or model mismatch: immediate stop. Three consecutive 429 or three consecutive transport failures: stop. No automatic resume.',
        inference_scope='SUPPLEMENTARY_POST_HOC_TRANSPORT_RECOVERY',
        analysis=dict(bootstrap=1000, seed=20260818, unit='learner', holm=False,
                      timing='Only after all eligible recovery cases terminal; no interim predictive scoring'))
    freeze['freeze_sha256'] = base.digest(freeze)
    base.freeze_json(freeze_path, freeze)
    freeze_text(OUTPUT / 'GEMINI_TRANSPORT_RECOVERY_FREEZE.md', '# Gemini Transport Recovery Freeze\n\n'
        + '\n'.join(f'- {k}: `{base.canonical(v)}`' for k, v in freeze.items()) + '\n\nHUMAN VERIFY REQUIRED: YES\n')
    print(json.dumps(dict(candidate_cases=len(rows), eligible=2136, uncertain=300, freeze_sha256=freeze['freeze_sha256'])), flush=True)
    return cases, originals, rows, freeze


def eventual(original, recovered):
    if original.get('category') == base.VALID:
        return original['probability'], 'ORIGINAL_FIRST_SHOT'
    if recovered and recovered.get('category') == base.VALID:
        return recovered['probability'], 'RECOVERY_VALID'
    return None, 'MISSING'


def cached_results(rows):
    results = {}
    eligible = {row['case_id']: row for row in rows if row['eligibility'] == 'ELIGIBLE'}
    cache = OUTPUT / 'cache'
    for directory in cache.iterdir() if cache.exists() else []:
        require(directory.name in eligible and directory.is_dir(), 'UNAUTHORIZED_RECOVERY_CACHE')
        target = paths(cache, directory.name)
        require({p.name for p in directory.iterdir()} <= {'recovery.dispatch.json', 'recovery.result.json'}, 'UNEXPECTED_CACHE_FILE')
        require(target['receipt'].exists(), 'RECOVERY_RECEIPT_MISSING')
        receipt = base.read_json(target['receipt'])
        require(receipt['request_sha256'] == eligible[directory.name]['original_request_sha256'], 'RECOVERY_RECEIPT_HASH_CHANGED')
        if target['result'].exists():
            result = base.read_json(target['result'])
            require(result['request_sha256'] == receipt['request_sha256'], 'RECOVERY_RESULT_HASH_CHANGED')
            require(result['case_id'] == directory.name and result['model'] == MODEL, 'RECOVERY_RESULT_ID_CHANGED')
            results[directory.name] = result
    return results


def execute(cases, originals, rows, freeze, capacity_restored=False):
    previous = base.read_json(OUTPUT / PROGRESS) if (OUTPUT / PROGRESS).exists() else {}
    if previous.get('status', '').startswith('PAUSED'):
        require(capacity_restored, 'CAPACITY_RESTORATION_CONFIRMATION_REQUIRED; no call made')
        base.freeze_json(OUTPUT / 'pause_history' / (previous['updated_at'].replace(':', '-') + '.json'), previous)
    config, key = base.transport.read_configuration(ROOT)
    require(config['endpoint'] == base.ENDPOINT, 'ENDPOINT_CHANGED')
    eligible = {row['case_id']: row for row in rows if row['eligibility'] == 'ELIGIBLE'}
    results = cached_results(rows)
    rate_streak = transport_streak = 0
    status, reason = 'ELIGIBLE_COMPLETE_HUMAN_REVIEW_300_HELD', None
    for case in cases:
        cid = case['case_id']
        if cid not in eligible or cid in results:
            continue
        require(eligibility(originals[cid])[0] == 'ELIGIBLE', 'ORIGINAL_NO_LONGER_ELIGIBLE')
        body = base.chat_body(MODEL, base.SYSTEM_PROMPT, case['user'])
        require(base.digest(body) == eligible[cid]['original_request_sha256'], 'FROZEN_REQUEST_MISMATCH')
        result = dispatch_once(OUTPUT / 'cache', cid, body, lambda value: provider_call(value, key))
        results[cid] = result
        rate_streak = rate_streak + 1 if result['category'] == base.RATE_LIMIT else 0
        transport_streak = transport_streak + 1 if result['category'] in (base.HTTP_ERROR, base.TIMEOUT) else 0
        reason = stop_reason(result, rate_streak)
        if transport_streak >= 3 and not reason:
            reason = 'SUSTAINED_TRANSPORT_FAILURE_3_CONSECUTIVE'
        progress = dict(status='PAUSED_INFRASTRUCTURE' if reason else 'RUNNING', updated_at=base.now(),
            current_case_id=cid, attempted=len(results), valid=sum(r['category'] == base.VALID for r in results.values()),
            reason=reason, freeze_sha256=freeze['freeze_sha256'])
        base.write_json_atomic(OUTPUT / PROGRESS, progress)
        print(base.canonical(progress), flush=True)
        if reason:
            status = 'PAUSED_INFRASTRUCTURE'
            break
    progress = dict(status=status, updated_at=base.now(), attempted=len(results), reason=reason,
                    freeze_sha256=freeze['freeze_sha256'])
    base.write_json_atomic(OUTPUT / PROGRESS, progress)
    return progress


def render(cases, originals, rows, freeze, progress):
    results = cached_results(rows)
    manifest_sources = base.read_json(OUTPUT / 'ORIGINAL_SOURCE_SHA256.json')
    require(verify_original() == manifest_sources, 'ORIGINAL_ARTIFACTS_CHANGED_DURING_RECOVERY')
    case_map = {case['case_id']: case for case in cases}
    candidate_map = {row['case_id']: row for row in rows}
    predictions, usage, eventual_rows = [], [], []
    for cid, candidate in candidate_map.items():
        result = results.get(cid)
        predictions.append(dict(case_id=cid, original_category=candidate['original_category'],
            eligibility=candidate['eligibility'], recovery_status=result['recovery_status'] if result else 'NOT_DISPATCHED',
            category=result['category'] if result else 'NOT_DISPATCHED', probability=result.get('probability') if result else None))
        if result:
            usage.append(dict(case_id=cid, **{k: result.get(k) for k in ('category', 'http_status', 'input_tokens', 'output_tokens', 'total_tokens', 'latency_ms', 'reported_model')}))
    for case in cases:
        cid = case['case_id']
        probability, origin = eventual(originals[cid], results.get(cid))
        eventual_rows.append(dict(case_id=cid, subset_order=case['subset_order'], local_learner_id=case['local_learner_id'],
            target_skill_id=case['target_skill_id'], history_length=case['history_length'],
            original_category=originals[cid]['category'], prediction_source=origin, probability=probability))
    base.write_text_atomic(OUTPUT / 'gemini_recovery_predictions.csv', csv_text(predictions))
    base.write_text_atomic(OUTPUT / 'gemini_recovery_usage.csv', csv_text(usage, ['case_id', 'category', 'http_status', 'input_tokens', 'output_tokens', 'total_tokens', 'latency_ms', 'reported_model']))
    base.write_text_atomic(OUTPUT / 'gemini_recovery_raw_outputs.jsonl', ''.join(base.canonical(results[cid]) + '\n' for cid in sorted(results)))
    base.write_text_atomic(OUTPUT / 'GEMINI_EVENTUAL_AVAILABLE_PREDICTIONS.csv', csv_text(eventual_rows))
    cache_files = {p.relative_to(OUTPUT).as_posix(): base.file_sha(p) for p in sorted((OUTPUT / 'cache').rglob('*.json'))}
    receipt_count = sum(k.endswith('.dispatch.json') for k in cache_files)
    require(receipt_count == len(results), 'RECOVERY_UNACCOUNTED_RECEIPT')
    base.write_json_atomic(OUTPUT / 'gemini_recovery_cache_manifest.json', dict(
        dispatch_receipts=receipt_count, terminal_results=len(results), tree_sha256=base.digest(cache_files), files=cache_files))
    valid = sum(row['category'] == base.VALID for row in results.values())
    failure_counts = dict(Counter(row['category'] for row in results.values() if row['category'] != base.VALID))
    summary = dict(status=progress['status'], original_unchanged=True,
        original_attempted=5000, original_valid=2564, first_shot_reliability=.5128,
        original_failure_counts={k: v for k, v in EXPECTED.items() if k != base.VALID},
        recovery_candidate_cases=2436, recovery_eligible_cases=2136, eligibility_uncertain=300,
        recovery_attempted=len(results), recovery_valid=valid, recovery_failed=len(results)-valid,
        recovery_success_rate=valid/len(results) if results else None, recovery_failure_counts=failure_counts,
        eligible_not_dispatched=2136-len(results), eventual_valid=2564+valid, eventual_coverage=(2564+valid)/5000,
        pause_reason=progress.get('reason'), original_valid_rerun=0, cases_with_more_than_one_recovery_dispatch=0,
        retries_after_recovery_failure=0, imputation=False, resampling=False,
        prompt_changed=False, parser_changed=False, model_changed=False, subset_changed=False,
        selection_used_outcomes=False, selection_used_metrics=False, claude_primary_changed=False,
        primary_analysis_changed=False, human_verify_required=True)
    for field in ('input_tokens', 'output_tokens', 'total_tokens'):
        values = [r.get(field) for r in results.values()]
        summary[field] = dict(known_subtotal=sum(v for v in values if type(v) is int),
                              missing_records=sum(type(v) is not int for v in values))
    latencies = [r['latency_ms'] for r in results.values() if r.get('latency_ms') is not None]
    summary['latency_ms'] = pd.Series(latencies, dtype=float).describe().dropna().to_dict()
    summary['cost'] = 'NOT_COMPUTED: verified provider tariff and complete billing metadata unavailable'
    complete = len(results) == 2136
    metrics, bootstrap = pd.DataFrame(), pd.DataFrame()
    if complete:
        reference = base._prediction_reference(ROOT, cases)
        frame = pd.DataFrame(eventual_rows).rename(columns={'probability': 'llm_probability'})
        paired = reference.merge(frame[['case_id', 'llm_probability']], on='case_id', validate='one_to_one').dropna(subset=['llm_probability'])
        metrics, bootstrap = base.paired_analysis(paired, model_name=MODEL, adjust_holm=False)
        summary['paired_n'] = len(paired)
        summary['paired_learners'] = int(paired.student_id.nunique())
        metrics.to_csv(OUTPUT / 'BKT_GEMINI_RECOVERY_PAIRED_RESULTS.csv', index=False)
        bootstrap.to_csv(OUTPUT / 'BKT_GEMINI_RECOVERY_BOOTSTRAP_RESULTS.csv', index=False)
        summary['predictive_analysis_status'] = 'COMPLETE_SUPPLEMENTARY_POST_HOC'
    else:
        summary['paired_n'] = None
        summary['paired_learners'] = None
        summary['predictive_analysis_status'] = 'NOT_RUN: eligible recovery not terminal; no interim predictive scoring'
        base.write_text_atomic(OUTPUT / 'BKT_GEMINI_RECOVERY_PAIRED_RESULTS.csv', 'model,metric,paired_n,paired_learners,bkt,llm,difference,difference_direction\n')
        base.write_text_atomic(OUTPUT / 'BKT_GEMINI_RECOVERY_BOOTSTRAP_RESULTS.csv', 'model,metric,difference,ci_low,ci_high,raw_p,replicates,seed\n')
    frame = pd.DataFrame(eventual_rows)
    groups = dict(original_valid=frame[frame.original_category.eq(base.VALID)],
                  original_failed=frame[~frame.original_category.eq(base.VALID)],
                  recovered_valid=frame[frame.prediction_source.eq('RECOVERY_VALID')],
                  still_missing=frame[frame.prediction_source.eq('MISSING')])
    structural = {}
    for name, group in groups.items():
        structural[name] = dict(n=len(group), learners=int(group.local_learner_id.nunique()),
            history_length=group.history_length.describe().dropna().to_dict(),
            segments={str(k): int(v) for k, v in ((group.subset_order-1)//500+1).value_counts().sort_index().items()},
            target_skills={str(k): int(v) for k, v in group.target_skill_id.value_counts().sort_index().items()},
            learner_distribution={str(k): int(v) for k, v in group.local_learner_id.value_counts().sort_index().items()})
    base.write_json_atomic(OUTPUT / 'GEMINI_RECOVERY_STRUCTURAL_MISSINGNESS.json', structural)
    missingness = '# Gemini Recovery Missingness Audit\n\nStructural only; no target outcome or BKT score used.\n\n'
    missingness += '| Group | N | Learners | Mean history | Cases 1-2500 | Cases 2501-5000 |\n|---|---:|---:|---:|---:|---:|\n'
    for name, group in groups.items():
        missingness += f'| {name} | {len(group)} | {group.local_learner_id.nunique()} | {group.history_length.mean():.3f} | {group.subset_order.le(2500).sum()} | {group.subset_order.gt(2500).sum()} |\n'
    missingness += '\nFull 500-case segment, history, skill and learner distributions are in GEMINI_RECOVERY_STRUCTURAL_MISSINGNESS.json.\n\nThe original first-shot valid predictions concentrate in earlier execution segments. This is consistent with the human-reported later pool exhaustion, but does not establish the cause of every failure. Original raw HTTP error bodies were not preserved. HTTP403 cases remain uncertain. No assumption of missing-at-random is justified. Current still-missing includes never-dispatched eligible cases and held cases when paused.\n'
    base.write_text_atomic(OUTPUT / 'GEMINI_RECOVERY_MISSINGNESS_AUDIT.md', missingness)
    operational = '# Gemini Recovery Operational Report\n\n' + '\n'.join(f'- {k}: `{base.canonical(v)}`' for k, v in summary.items()) + '\n\nEventual coverage is NOT first-shot reliability. Funding attribution is human-attested. Provider-reported model metadata does not independently verify the upstream model.\n'
    base.write_text_atomic(OUTPUT / 'GEMINI_RECOVERY_OPERATIONAL_REPORT.md', operational)
    predictive = '# Gemini Recovery Predictive Report\n\nSUPPLEMENTARY / POST-HOC TRANSPORT-RECOVERY ANALYSIS.\n\n' + summary['predictive_analysis_status'] + '\n'
    if complete:
        predictive += '\nMetrics (positive difference favors Gemini):\n\n' + metrics.to_csv(index=False)
        predictive += '\nBootstrap: 1000 joint learner resamples; seed 20260818; 95% CIs; no primary Holm family.\n\n' + bootstrap.to_csv(index=False)
        predictive += '\nEmpirical bootstrap p=0, if present, means no sampled opposite-sign replicate at finite resolution, not literal zero probability.\n'
    predictive += '\nClaude remains primary. No inference of pedagogical superiority or replacement of frozen RQ1.\n'
    base.write_text_atomic(OUTPUT / 'GEMINI_RECOVERY_PREDICTIVE_REPORT.md', predictive)
    leakage = '# Gemini Recovery Leakage Audit\n\nPASS: source subset, source protocol, all 20,000 original cache files, source runner and Parser V2 hashes verified. All 5,000 reconstructed request bodies match original receipt/result request SHA.\n\nCandidate selection reads only terminal categories and HTTP status/no-semantic-output evidence. Outbound requests contain only frozen system prompt and allowed pre-target history/target skill, reconstructed by the immutable Step12M-C builder; learner IDs, target/future outcomes, BKT/PFA probabilities, questions and graph are not transmitted.\n\nSource target outcomes are used locally by analysis only after eligible inference is complete. All original valid cases excluded from recovery. Each recovery receipt is exclusively reserved, flushed before dispatch, and never replayed. Interrupted reservations are terminally uncertain, never retried.\n\nOriginal Step12M-C source tree hashes unchanged: YES. Secret header persistence: NO. Same model/prompt/parser/config/subset: YES.\n\nHUMAN VERIFY REQUIRED: YES\n'
    base.write_text_atomic(OUTPUT / 'GEMINI_RECOVERY_LEAKAGE_AUDIT.md', leakage)
    report = '# Step 12M-D Gemini Transport Recovery Report\n\n' + operational.split('\n\n', 1)[1]
    report += '\n## Predictive analysis\n\n' + predictive.split('\n\n', 1)[1]
    report += '\n## Missingness\n\n' + missingness.split('\n\n', 1)[1]
    report += '\n## Stop and review\n\n300 original HTTP403 cases remain RECOVERY_ELIGIBILITY_UNCERTAIN, not dispatched. '
    report += 'All 2136 eligible cases have one terminal result. STOP; no further recovery or Step12N execution.\n' if complete else 'Recovery stopped early. No automatic resume. After capacity restoration is explicitly confirmed, continue ONLY cases without any recovery receipt. Predictive CSVs contain headers only and are NOT final results.\n'
    report += '\nHUMAN VERIFY REQUIRED = YES\n'
    base.write_text_atomic(OUTPUT / REPORT, report)
    draft = '# Proposed Next Request (Not Authorized)\n\nSTEP 12N - OFFLINE CLAIM CLOSURE AND PAPER-READY RQ1-LLM TABLES.\n\nPrerequisites: review Step12M-D, resolve operational pause and uncertain eligibility separately; preserve original first-shot 51.28% and Claude primary. No external calls or additional retries are authorized by this draft.\n'
    base.write_text_atomic(OUTPUT / 'NEXT_REQUEST_DRAFT.md', draft)
    base.write_text_atomic(ROOT / 'NEXT_REQUEST_DRAFT.md', draft)
    artifacts = {p.relative_to(OUTPUT).as_posix(): base.file_sha(p) for p in sorted(OUTPUT.iterdir()) if p.is_file() and p.name not in {'run.lock', 'GEMINI_RECOVERY_EXECUTION_MANIFEST.json'}}
    manifest = dict(summary, updated_at=base.now(), freeze_sha256=freeze['freeze_sha256'],
        original_tree_sha256=base.digest(manifest_sources), source_unchanged=True, artifact_sha256=artifacts,
        bootstrap_replicates=1000, bootstrap_seed=20260818, holm_applied=False,
        automated_tests='See offline unit-test command and VERIFICATION.md; no coverage percentage claimed')
    base.write_json_atomic(OUTPUT / 'GEMINI_RECOVERY_EXECUTION_MANIFEST.json', manifest)
    return summary


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--execute', action='store_true')
    parser.add_argument('--capacity-restored', action='store_true', help='Use only after explicit restoration confirmation, never an automatic retry')
    args = parser.parse_args()
    with run_lock(OUTPUT / 'run.lock'):
        cases, originals, rows, freeze = prepare()
        if args.execute:
            progress = execute(cases, originals, rows, freeze, args.capacity_restored)
        else:
            progress = base.read_json(OUTPUT / PROGRESS) if (OUTPUT / PROGRESS).exists() else dict(status='PREPARED_NO_RECOVERY_CALLS', reason=None)
        summary = render(cases, originals, rows, freeze, progress)
        print(base.canonical(summary), flush=True)


if __name__ == '__main__':
    main()
