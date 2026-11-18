"""Step12M-E: capacity-attested continuation and supplementary final analysis."""
from __future__ import annotations

import argparse
import csv
import json
import re
import shutil
from collections import Counter
from pathlib import Path

import pandas as pd

from research_plan.final_experiments import rq1_gemini_transport_recovery as prior
from research_plan.final_experiments import rq1_llm_heldout_balanced as base

OUT = prior.OUTPUT
CASE_SHA = 'fab724002bdb0e21416b3df8675a2c5236e8a2b97d2bcb99973d9db5fe31857e'
SET_JSON = 'GEMINI_RECOVERY_CONTINUATION_951_FREEZE.json'
SET_CSV = 'GEMINI_RECOVERY_CONTINUATION_951_CASES.csv'
MANIFEST = 'GEMINI_RECOVERY_EXECUTION_MANIFEST_FINAL.json'
PROGRESS = 'GEMINI_RECOVERY_CONTINUATION_PROGRESS.json'
REPORT = 'STEP_12M_E_GEMINI_RECOVERY_COMPLETION_REPORT.md'
AUTH = 'HUMAN_CAPACITY_CONFIRMATION_STEP12ME_01.json'
require = prior.require


def require_capacity(auth, previous):
    require(auth.get('HUMAN_CAPACITY_RESTORED') == 'YES', 'EXPLICIT_CAPACITY_CONFIRMATION_REQUIRED')
    require(auth.get('continuation_set_sha256') == CASE_SHA, 'CAPACITY_SCOPE_MISMATCH')
    require(auth.get('maximum_new_dispatches') == 951, 'CAPACITY_DISPATCH_SCOPE_MISMATCH')
    require(bool(auth.get('statement')) and bool(auth.get('recorded_at')), 'HUMAN_EVIDENCE_MISSING')
    require(re.fullmatch(r'[A-Za-z0-9_-]+', auth.get('confirmation_id', '')) is not None, 'INVALID_CONFIRMATION_ID')
    if previous.get('status', '').startswith('PAUSED'):
        require(previous.get('confirmation_id') != auth['confirmation_id'], 'NEW_CAPACITY_CONFIRMATION_REQUIRED_AFTER_PAUSE')


def advance_safety(result, streak):
    infrastructure = result['category'] in (base.HTTP_ERROR, base.RATE_LIMIT, base.TIMEOUT, base.CREDENTIAL)
    streak = streak + 1 if infrastructure else 0
    immediate = prior.stop_reason(result, 0)
    return streak, immediate or ('THREE_CONSECUTIVE_INFRASTRUCTURE_FAILURES' if streak >= 3 else None)


def verify_prior(frozen):
    require(base.file_sha(OUT / prior.FREEZE) == frozen['source_step12md_freeze_file_sha256'], 'SOURCE_D_FREEZE_CHANGED')
    for name, field in [('gemini_recovery_cache_manifest.json', 'source_step12md_cache_manifest_sha256'),
                        ('GEMINI_RECOVERY_EXECUTION_MANIFEST.json', 'source_step12md_execution_manifest_sha256')]:
        require(base.file_sha(OUT / name) == frozen[field], 'SOURCE_D_MANIFEST_CHANGED')
    source_manifest = base.read_json(OUT / 'GEMINI_RECOVERY_EXECUTION_MANIFEST.json')
    for name, sha in source_manifest['artifact_sha256'].items():
        require(base.file_sha(OUT / name) == sha, 'SOURCE_D_ARTIFACT_CHANGED:' + name)
    cache = base.read_json(OUT / 'gemini_recovery_cache_manifest.json')
    ids, terminal = set(), []
    for name, sha in cache['files'].items():
        path = OUT / name
        require(base.file_sha(path) == sha, 'SOURCE_D_CACHE_CHANGED:' + name)
        row = base.read_json(path)
        if name.endswith('.dispatch.json'):
            require(row['case_id'] not in ids, 'SOURCE_D_DUPLICATE_RECEIPT')
            ids.add(row['case_id'])
        else:
            terminal.append(row)
    require(len(ids) == len(terminal) == 1185, 'SOURCE_D_COUNTS_CHANGED')
    require(sum(r['category'] == base.VALID for r in terminal) == 1148, 'SOURCE_D_VALID_CHANGED')
    return ids


def archive_preflight():
    directory = OUT / 'checkpoints/step12me_before_execution'
    if directory.exists():
        return
    directory.mkdir(parents=True)
    for name in (MANIFEST, REPORT):
        if (OUT / name).exists():
            shutil.copyfile(OUT / name, directory / name)


def prepare(auth_path):
    frozen = base.read_json(OUT / SET_JSON)
    require(base.file_sha(OUT / SET_CSV) == CASE_SHA == frozen['continuation_set_sha256'], 'CONTINUATION_SET_CHANGED')
    auth = base.read_json(auth_path)
    previous = base.read_json(OUT / PROGRESS) if (OUT / PROGRESS).exists() else {}
    require_capacity(auth, previous)
    print('Verifying original source, prior recovery cache and exact request hashes (offline).', flush=True)
    cases, originals, all_rows, _ = prior.prepare()
    prior_ids = verify_prior(frozen)
    with (OUT / SET_CSV).open(encoding='utf-8', newline='') as stream:
        rows = list(csv.DictReader(stream))
    ids = [r['case_id'] for r in rows]
    require(len(ids) == len(set(ids)) == 951, 'CONTINUATION_COUNT_MISMATCH')
    expected = [r for r in all_rows if r['eligibility'] == 'ELIGIBLE' and r['case_id'] not in prior_ids]
    require(ids == [r['case_id'] for r in expected], 'CONTINUATION_MEMBERSHIP_OR_ORDER_CHANGED')
    for row, source in zip(rows, expected):
        require(row['original_request_sha256'] == source['original_request_sha256'], 'CONTINUATION_REQUEST_CHANGED')
        require(row['previous_recovery_dispatch'] == row['original_valid_prediction'] == row['uncertain_http403'] == row['prior_recovery_failed'] == 'NO', 'CONTINUATION_EXCLUSION_CHANGED')
        require(row['original_failed_terminal'] == row['recovery_eligible'] == row['frozen_subset_membership'] == 'YES', 'CONTINUATION_PROVENANCE_CHANGED')
    current_ids = {p.parent.name for p in (OUT / 'cache').glob('*/recovery.dispatch.json')}
    require(current_ids <= prior_ids | set(ids), 'UNAUTHORIZED_RECOVERY_RECEIPT')
    if not (OUT / PROGRESS).exists():
        require(current_ids == prior_ids, 'UNBOUND_CONTINUATION_ALREADY_DISPATCHED')
    control_path = OUT / ('EXECUTION_FREEZE_' + auth['confirmation_id'] + '.json')
    existing = base.read_json(control_path) if control_path.exists() else {}
    control = dict(version='step12me-execution-v1', created_at=existing.get('created_at', base.now()),
        HUMAN_CAPACITY_RESTORED='YES', confirmation_id=auth['confirmation_id'],
        confirmation_file=auth_path.name, confirmation_sha256=base.file_sha(auth_path),
        continuation_csv_sha256=CASE_SHA, set_freeze_sha256=base.file_sha(OUT / SET_JSON),
        implementation_sha256=base.file_sha(Path(__file__)), prior_implementation_sha256=base.file_sha(Path(prior.__file__)),
        model=prior.MODEL, endpoint=base.ENDPOINT, parser_v2_sha256=base.EXPECTED_PARSER_SHA,
        generation=dict(temperature=0, top_p=1, max_tokens=2048, stream=False), timeout_seconds=180,
        concurrency=1, maximum_continuation_dispatches=951, retries=0,
        safety='Three consecutive infrastructure failures across categories; immediate explicit capacity/identity stop',
        analysis=dict(bootstrap_replicates=1000, seed=20260818, unit='joint learner', holm=False, interim_scoring=False),
        source_step12md_execution_manifest_sha256=frozen['source_step12md_execution_manifest_sha256'])
    base.freeze_json(control_path, control)
    archive_preflight()
    print(base.canonical(dict(preflight='PASS', prior_attempted=1185, continuation_cases=951, already_continued=len(current_ids-prior_ids), HUMAN_CAPACITY_RESTORED='YES')), flush=True)
    return cases, originals, rows, all_rows, frozen, auth, control


def run_sequence(output, cases, rows, originals, auth, provider):
    previous = base.read_json(output / PROGRESS) if (output / PROGRESS).exists() else {}
    require_capacity(auth, previous)
    case_map = {c['case_id']: c for c in cases}
    require(len({r['case_id'] for r in rows}) == len(rows), 'DUPLICATE_CONTINUATION')
    manifest = base.read_json(output / MANIFEST) if (output / MANIFEST).exists() else {}
    manifest.update(status='RUNNING', is_final_result=False, HUMAN_CAPACITY_RESTORED='YES',
                    capacity_confirmation=auth, capacity_confirmation_status='RECEIVED',
                    capacity_confirmation_evidence=auth['statement'],
                    confirmation_id=auth['confirmation_id'], continuation_set_sha256=CASE_SHA,
                    execution_control_file='EXECUTION_FREEZE_' + auth['confirmation_id'] + '.json',
                    updated_at=base.now())
    # The durable execution manifest binds the human confirmation BEFORE any request.
    base.write_json_atomic(output / MANIFEST, manifest)
    results, streak, reason = {}, 0, None
    for row in rows:
        cid = row['case_id']
        require(cid in case_map and prior.eligibility(originals[cid])[0] == 'ELIGIBLE', 'INELIGIBLE_CONTINUATION')
        body = base.chat_body(prior.MODEL, base.SYSTEM_PROMPT, case_map[cid]['user'])
        require(base.digest(body) == row['original_request_sha256'], 'CONTINUATION_REQUEST_MISMATCH')
        had_receipt = prior.paths(output / 'cache', cid)['receipt'].exists()
        result = prior.dispatch_once(output / 'cache', cid, body, provider)
        results[cid] = result
        if not had_receipt:
            streak, reason = advance_safety(result, streak)
        progress = dict(status='PAUSED_INFRASTRUCTURE' if reason else 'RUNNING', updated_at=base.now(),
            confirmation_id=auth['confirmation_id'], HUMAN_CAPACITY_RESTORED='YES',
            current_case_id=cid, continuation_attempted=len(results),
            continuation_valid=sum(r['category'] == base.VALID for r in results.values()), reason=reason,
            continuation_set_sha256=CASE_SHA, prior_recovery_attempted=1185)
        base.write_json_atomic(output / PROGRESS, progress)
        if not had_receipt:
            print(base.canonical(progress), flush=True)
        if reason:
            break
    progress['status'] = 'PAUSED_INFRASTRUCTURE' if reason else 'CONTINUATION_INFERENCE_COMPLETE'
    base.write_json_atomic(output / PROGRESS, progress)
    return progress


def write_frame(name, frame):
    base.write_text_atomic(OUT / name, frame.to_csv(index=False, lineterminator='\n'))


def table(frame):
    return '```csv\n' + frame.to_csv(index=False, lineterminator='\n') + '```\n'


def finish(cases, originals, rows, all_rows, frozen, auth, control, progress):
    require(prior.verify_original() == base.read_json(OUT / 'ORIGINAL_SOURCE_SHA256.json'), 'ORIGINAL_C_CHANGED')
    verify_prior(frozen)
    results = prior.cached_results(all_rows)
    ids = {r['case_id'] for r in rows}
    continued = {cid: r for cid, r in results.items() if cid in ids}
    receipts = {p.parent.name for p in (OUT / 'cache').glob('*/recovery.dispatch.json') if p.parent.name in ids}
    require(receipts == set(continued), 'CONTINUATION_UNACCOUNTED_RECEIPT')
    valid = sum(r['category'] == base.VALID for r in continued.values())
    complete = len(continued) == 951
    summary = dict(status='COMPLETE_SUPPLEMENTARY_POST_HOC' if complete else progress['status'],
        HUMAN_CAPACITY_RESTORED='YES', capacity_confirmation=auth, confirmation_id=auth['confirmation_id'],
        original_step12mc_unchanged=True, original_first_shot_reliability=.5128,
        prior_recovery_attempted=1185, prior_recovery_valid=1148, prior_recovery_failed=37,
        continuation_frozen_cases=951, continuation_attempted=len(continued), continuation_valid=valid,
        continuation_failed=len(continued)-valid, continuation_unopened=951-len(continued),
        continuation_failure_counts=dict(Counter(r['category'] for r in continued.values() if r['category'] != base.VALID)),
        continuation_http_failure_counts=dict(Counter(str(r.get('http_status')) for r in continued.values() if r['category'] != base.VALID)),
        uncertain_http403_dispatched=0, previously_recovery_failed_retried=0, original_valid_rerun=0,
        recovery_attempted_total=1185+len(continued), recovery_valid_total=1148+valid,
        recovery_failed_total=37+len(continued)-valid,
        current_eventual_valid=3712+valid, current_eventual_coverage=(3712+valid)/5000,
        final_eventual_valid=3712+valid if complete else None, final_eventual_coverage=(3712+valid)/5000 if complete else None,
        maximum_possible_coverage=.9326, still_missing=1288-valid,
        still_missing_categories=dict(uncertain_http403=300, terminal_recovery_failures=37+len(continued)-valid, unopened_eligible=951-len(continued)),
        prompt_changed=False, parser_changed=False, model_changed=False, subset_changed=False,
        imputation=False, resampling=False, claude_primary_changed=False, primary_analysis_changed=False,
        human_verify_required=True, is_final_result=complete, pause_reason=progress.get('reason'))
    predictions, usage = [], []
    for row in rows:
        r = continued.get(row['case_id'])
        predictions.append(dict(case_id=row['case_id'], category=r['category'] if r else 'NOT_DISPATCHED',
            probability=r.get('probability') if r else None,
            recovery_status=r['recovery_status'] if r else 'NOT_DISPATCHED'))
        if r:
            usage.append(dict(case_id=row['case_id'], **{k:r.get(k) for k in ('category','http_status','input_tokens','output_tokens','total_tokens','latency_ms','reported_model')}))
    base.write_text_atomic(OUT / 'gemini_recovery_continuation_predictions.csv', prior.csv_text(predictions))
    base.write_text_atomic(OUT / 'gemini_recovery_continuation_usage.csv', prior.csv_text(usage, ['case_id','category','http_status','input_tokens','output_tokens','total_tokens','latency_ms','reported_model']))
    base.write_text_atomic(OUT / 'gemini_recovery_continuation_raw_outputs.jsonl', ''.join(base.canonical(continued[k])+'\n' for k in sorted(continued)))
    cache_files = {p.relative_to(OUT).as_posix(): base.file_sha(p) for cid in sorted(continued) for p in sorted((OUT/'cache'/cid).glob('*.json'))}
    base.write_json_atomic(OUT / 'gemini_recovery_continuation_cache_manifest.json', dict(
        dispatch_receipts=len(receipts), terminal_results=len(continued), files=cache_files, tree_sha256=base.digest(cache_files)))
    eventual = []
    for case in cases:
        cid=case['case_id']
        probability, source = prior.eventual(originals[cid], results.get(cid))
        eventual.append(dict(case_id=cid, subset_order=case['subset_order'], local_learner_id=case['local_learner_id'],
            target_skill_id=case['target_skill_id'], history_length=case['history_length'],
            original_category=originals[cid]['category'], prediction_source=source,
            recovery_phase=('12M-E' if cid in ids else '12M-D') if cid in results else 'NONE',
            recovery_category=results[cid]['category'] if cid in results else 'NOT_DISPATCHED', probability=probability))
    frame=pd.DataFrame(eventual)
    require(frame.probability.notna().sum() == summary['current_eventual_valid'], 'EVENTUAL_ACCOUNTING_MISMATCH')
    event_file = 'GEMINI_EVENTUAL_AVAILABLE_PREDICTIONS_FINAL.csv' if complete else 'GEMINI_EVENTUAL_AVAILABLE_PREDICTIONS_STEP12ME_PARTIAL.csv'
    write_frame(event_file, frame)
    metrics, bootstrap = pd.DataFrame(), pd.DataFrame()
    summary.update(final_paired_n=None, final_paired_learners=None, predictive_analysis='NOT_RUN: continuation incomplete')
    if complete:
        reference=base._prediction_reference(base.ROOT,cases)
        paired=reference.merge(frame[['case_id','probability']].rename(columns={'probability':'llm_probability'}),on='case_id',validate='one_to_one').dropna(subset=['llm_probability'])
        metrics, bootstrap=base.paired_analysis(paired,model_name=prior.MODEL,adjust_holm=False)
        write_frame('BKT_GEMINI_RECOVERY_PAIRED_RESULTS_FINAL.csv',metrics)
        write_frame('BKT_GEMINI_RECOVERY_BOOTSTRAP_RESULTS_FINAL.csv',bootstrap)
        summary.update(final_paired_n=len(paired), final_paired_learners=int(paired.student_id.nunique()),predictive_analysis='COMPLETE_SUPPLEMENTARY_POST_HOC')
    groups=dict(original_first_shot_valid=frame[frame.original_category.eq(base.VALID)],
        recovery_valid=frame[frame.prediction_source.eq('RECOVERY_VALID')],
        recovery_failed=frame[~frame.recovery_category.isin([base.VALID,'NOT_DISPATCHED'])],
        eligibility_uncertain=frame[frame.original_category.eq(base.CREDENTIAL)],
        still_missing=frame[frame.probability.isna()])
    structure={}
    missing='# Gemini Recovery Structural Missingness\n\n'+summary['status']+'\n\nNo missing-at-random assumption. Structural quantities only.\n\n'
    missing+='| Group | N | Learners | Mean history | Cases 1-2500 | Cases 2501-5000 |\n|---|---:|---:|---:|---:|---:|\n'
    for name,group in groups.items():
        structure[name]=dict(n=len(group),learners=int(group.local_learner_id.nunique()),
            history_length=group.history_length.describe().dropna().to_dict(),
            execution_segments={str(k):int(v) for k,v in ((group.subset_order-1)//500+1).value_counts().sort_index().items()},
            target_skills={str(k):int(v) for k,v in group.target_skill_id.value_counts().sort_index().items()},
            learner_distribution={str(k):int(v) for k,v in group.local_learner_id.value_counts().sort_index().items()})
        missing+=f'| {name} | {len(group)} | {group.local_learner_id.nunique()} | {group.history_length.mean():.3f} | {group.subset_order.le(2500).sum()} | {group.subset_order.gt(2500).sum()} |\n'
    missing+='\nThe original valid subset is concentrated in early execution segments. Infrastructure-related selection limits complete-case interpretation. The 300 HTTP403 causes remain unverified. Recovery failed and uncertain groups are subsets of still missing; group counts are not additive across all rows. Full distributions are in GEMINI_RECOVERY_MISSINGNESS_DISTRIBUTIONS_FINAL.json.\n'
    base.write_json_atomic(OUT/'GEMINI_RECOVERY_MISSINGNESS_DISTRIBUTIONS_FINAL.json',structure)
    base.write_text_atomic(OUT/'GEMINI_RECOVERY_MISSINGNESS_AUDIT_FINAL.md',missing)
    for field in ('input_tokens','output_tokens','total_tokens'):
        values=[r.get(field) for r in continued.values()]
        summary['continuation_'+field]=dict(known_subtotal=sum(v for v in values if type(v)is int),missing_records=sum(type(v)is not int for v in values))
    summary['continuation_latency_ms']=pd.Series([r['latency_ms'] for r in continued.values() if r.get('latency_ms') is not None],dtype=float).describe().dropna().to_dict()
    summary['cost']='NOT_COMPUTED: complete billing metadata and verified tariffs unavailable'
    operational='# Gemini Recovery Operational Report\n\n'+ '\n'.join(f'- {k}: `{base.canonical(v)}`' for k,v in summary.items())+'\n\nFirst-shot reliability remains 51.28%; eventual coverage is distinct. Maximum allowed coverage is 93.26%, not 100%.\n'
    base.write_text_atomic(OUT/'GEMINI_RECOVERY_OPERATIONAL_REPORT_FINAL.md',operational)
    predictive='# Gemini Recovery Predictive Report\n\nSUPPLEMENTARY / POST-HOC TRANSPORT-RECOVERY ANALYSIS.\n\n'+summary['predictive_analysis']+'\n'
    if complete:
        predictive+='\nPositive differences favor Gemini. Identical paired rows for all metrics.\n\n'+table(metrics)
        predictive+='\n1,000 joint learner bootstrap replicates, seed 20260818, 95% CIs. No primary Holm family.\n\n'+table(bootstrap)
        predictive+='\nEmpirical p=0, if present, indicates finite bootstrap resolution, not literally zero probability.\n'
    predictive+='\nClaude remains primary. Do not generalize this result to all BKT or LLM methods, pedagogical gains, or upstream model identity beyond provider-reported metadata.\n'
    base.write_text_atomic(OUT/'GEMINI_RECOVERY_PREDICTIVE_REPORT_FINAL.md',predictive)
    leakage='# Gemini Continuation Leakage Audit\n\nPASS: 951-case membership SHA and original request SHA checked. Only pre-target allowed history/target skill is sent, through unchanged Step12M-C body builder and D provider. No learner IDs, target/future outcomes, questions, graph or model probabilities transmitted.\n\nOriginal Step12M-C source tree and all prior D cache/report hashes remain unchanged. Prior valid predictions take precedence. Zero original-valid reruns, prior-failure retries and uncertain HTTP403 dispatches. Each continuation receipt is exclusively reserved before sending; cached/orphan receipts are never replayed. Selection uses original technical failures and receipt absence, not outcomes.\n\nHuman capacity confirmation was bound in the execution manifest before dispatch. Earlier failure causes are not proven by the confirmation. No alternate model/endpoint or new parallelism.\n\nHUMAN VERIFY REQUIRED: YES\n'
    base.write_text_atomic(OUT/'GEMINI_RECOVERY_LEAKAGE_AUDIT_FINAL.md',leakage)
    report='# Step12M-E Gemini Recovery Completion Report\n\n'+operational.split('\n\n',1)[1]+'\n## Predictive Results\n\n'+predictive.split('\n\n',1)[1]+'\n## Structural Missingness\n\n'+missing.split('\n\n',1)[1]
    report+='\nSTOP: '+('All 951 continuation cases have one terminal result; no further inference authorized.' if complete else 'Infrastructure pause. A NEW explicit capacity-restored confirmation is required before only never-dispatched cases can continue. No retry of terminal failures.')+'\n\nHUMAN VERIFY REQUIRED = YES\n'
    base.write_text_atomic(OUT/REPORT,report)
    files=[SET_JSON,SET_CSV,'gemini_recovery_continuation_predictions.csv','gemini_recovery_continuation_usage.csv','gemini_recovery_continuation_raw_outputs.jsonl','gemini_recovery_continuation_cache_manifest.json',event_file,
           'GEMINI_RECOVERY_MISSINGNESS_DISTRIBUTIONS_FINAL.json','GEMINI_RECOVERY_MISSINGNESS_AUDIT_FINAL.md','GEMINI_RECOVERY_OPERATIONAL_REPORT_FINAL.md','GEMINI_RECOVERY_PREDICTIVE_REPORT_FINAL.md','GEMINI_RECOVERY_LEAKAGE_AUDIT_FINAL.md',REPORT,PROGRESS]
    if complete:
        files+=['BKT_GEMINI_RECOVERY_PAIRED_RESULTS_FINAL.csv','BKT_GEMINI_RECOVERY_BOOTSTRAP_RESULTS_FINAL.csv']
    manifest=dict(summary,updated_at=base.now(),execution_control=control,
        continuation_set_sha256=CASE_SHA,artifact_sha256={name:base.file_sha(OUT/name) for name in files},
        original_source_unchanged=True,prior_d_artifacts_unchanged=True)
    base.write_json_atomic(OUT/MANIFEST,manifest)
    checkpoint=OUT/'checkpoints'/('step12me_'+progress['updated_at'].replace(':','-'))
    checkpoint.mkdir(parents=True,exist_ok=False)
    for name in [MANIFEST,REPORT,PROGRESS,'gemini_recovery_continuation_cache_manifest.json']:
        shutil.copyfile(OUT/name,checkpoint/name)
    return summary


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--execute',action='store_true')
    parser.add_argument('--confirmation',default=AUTH)
    args=parser.parse_args()
    auth_path=(OUT/args.confirmation).resolve()
    require(auth_path.parent==OUT.resolve(), 'CONFIRMATION_OUTSIDE_OUTPUT')
    with prior.run_lock(OUT/'run.lock'):
        cases,originals,rows,all_rows,frozen,auth,control=prepare(auth_path)
        if not args.execute:
            print('PREPARED_ONLY; no new external calls',flush=True)
            return
        config,key=base.transport.read_configuration(base.ROOT)
        require(config['endpoint']==base.ENDPOINT,'ENDPOINT_CHANGED')
        progress=run_sequence(OUT,cases,rows,originals,auth,lambda body:prior.provider_call(body,key))
        summary=finish(cases,originals,rows,all_rows,frozen,auth,control,progress)
        print(base.canonical(summary),flush=True)


if __name__=='__main__':
    main()
