"""Human-corrected Step 12L: validation-only pilot, with immutable retired test sample."""
from __future__ import annotations

import argparse
import copy
import csv
import json
import os
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

from research_plan.final_experiments import rq1_llm_pilot as core
from research_plan.final_experiments.rq1_llm_pilot_report import (
    FIELDS, USAGE_FIELDS, operations, table, replace_progress,
)
from research_plan.final_experiments.rq1_methods import BktParameters, binary_metrics
from research_plan.final_experiments.rq1_training import predict_bkt_frame

OLD = Path('final_research/rq1_llm_baseline/pilot')
OUTPUT = Path('final_research/rq1_llm_baseline/pilot_validation_v2')
REPORT = 'STEP_12L_RQ1_DIRECT_LLM_BASELINE_PILOT_REPORT.md'
FAIRNESS = ('Both methods operate on the same observable pre-target interaction stream, but '
            'use it according to their model semantics. Frozen BKT updates its target-skill '
            'state according to the existing RQ1 protocol, whereas Direct LLM receives the '
            'allowed prior multi-skill interaction sequence.')
PROMPT_KEYS = ('system_prompt','user_prompt_template','repair_instruction','output_schema','config',
               'history_serialization','history_selection','timeout_seconds','retry_policy','invalid_policy',
               'context_policy')


def snapshot(directory, exclude=()):
    return {p.relative_to(directory).as_posix():core.file_sha(p)
            for p in sorted(directory.rglob('*')) if p.is_file() and p.name not in exclude}


def check_snapshot(directory, hashes):
    changed=[name for name,expected in hashes.items()
             if not (directory/name).is_file() or core.file_sha(directory/name)!=expected]
    if changed:
        raise core.PilotError('PRESERVED_ARTIFACT_CHANGED:'+','.join(changed))


def verify_zero_calls(old):
    state=core.read_json(old/'PILOT_EXECUTION_MANIFEST.json')
    if state.get('total_api_calls')!=0 or state.get('first_call_at') or state.get('pending_call') or state.get('rows'):
        raise core.PilotError('OLD_TEST_SAMPLE_HAS_EXECUTION_EVIDENCE')
    for name in ('CALL_ATTEMPTS.jsonl','direct_llm_pilot_raw_outputs.jsonl'):
        path=old/name
        if path.exists() and path.stat().st_size:
            raise core.PilotError('OLD_TEST_SAMPLE_HAS_NETWORK_RECORDS')
    predictions=old/'direct_llm_pilot_predictions.csv'
    if predictions.exists():
        with predictions.open(encoding='utf-8',newline='') as stream:
            if any(csv.DictReader(stream)):
                raise core.PilotError('OLD_TEST_SAMPLE_HAS_PREDICTIONS')


def retire_test_pilot(root):
    old=Path(root)/OLD
    verify_zero_calls(old)
    marker=old/'RETIREMENT.json'
    if marker.exists():
        value=core.read_json(marker)
        if not value['RETIRED_BEFORE_EXECUTION'] or value['LLM_CALLS_ON_SAMPLE']!=0:
            raise core.PilotError('RETIREMENT_INVALID')
        check_snapshot(old,value['preserved_files_sha256'])
        return value
    sample=core.read_json(old/'PILOT_SAMPLE_FREEZE.json')
    value=dict(RETIRED_BEFORE_EXECUTION=True,LLM_CALLS_ON_SAMPLE=0,source_split='test',
        learner_count=sample['learner_count'],target_count=sample['target_count'],retired_at=core.now(),
        reason='Human review: test learners prohibited in pilot before any external execution',
        superseded_by=OUTPUT.as_posix(),preserved_files_sha256=snapshot(old))
    core.freeze_json(marker,value)
    (old/'RETIREMENT.md').write_text('# Retired test pilot\n\nRETIRED_BEFORE_EXECUTION = TRUE\n'
        'LLM_CALLS_ON_SAMPLE = 0\n\nThe 10 test learners / 91 targets were never dispatched. '
        'Original sample, prompt, manifests, reports and ZIP are unchanged. RETIREMENT.json binds '
        'their original hashes. All prior execution permission is superseded by validation-only '
        'human approval. Do not execute or reuse this sample for pilot calls.\n',encoding='utf-8')
    return value


def load_validation_rows(dataset):
    fields=['student_id','skill_id','interaction_order','event_sequence_index','correct']
    rows=[]
    # Filter before constructing any numeric learner record; test predictions are never opened.
    with Path(dataset).open(encoding='utf-8',newline='') as stream:
        for row in csv.DictReader(stream):
            if row['learner_split']=='validation':
                rows.append({**{key:int(row[key]) for key in fields},'learner_split':'validation'})
    return pd.DataFrame(rows).sort_values(['student_id','interaction_order']).reset_index(drop=True)


def audit_validation(root):
    root=Path(root)
    lane=root/'final_research/rq1'
    registry=core.read_json(lane/'rq1_experiment_registry.json')
    attempt=core.read_json(lane/'FINAL_RUN_ATTEMPT.json')
    if attempt['status']!='COMPLETE' or registry['runStatus']!='COMPLETE_ONE_SHOT_CONSUMED':
        raise core.PilotError('RQ1_CLOSURE_INVALID')
    if core.file_sha(lane/'RQ1_PROTOCOL_FREEZE.md')!=attempt['freezeSha256']:
        raise core.PilotError('RQ1_FREEZE_CHANGED')
    if core.file_sha(lane/'final_run/run_manifest.json')!=attempt['details']['runManifestSha256']:
        raise core.PilotError('RQ1_FINAL_RUN_MANIFEST_CHANGED')
    manifest=core.read_json(lane/'final_run/run_manifest.json')
    drift=[]
    for name,binding in registry['freezeBinding']['artifacts'].items():
        actual=core.file_sha(root/binding['path'])
        if actual!=binding['sha256']:
            if name!='gate':
                raise core.PilotError('RQ1_FROZEN_BINDING_CHANGED:'+name)
            drift.append(dict(name=name,path=binding['path'],frozen_sha256=binding['sha256'],current_sha256=actual,
                              disposition='Shared RQ2 gate evolved; not imported or executed by pilot'))
    for name,expected in manifest['artifact_sha256'].items():
        if core.file_sha(lane/'final_run'/name)!=expected:
            raise core.PilotError('RQ1_FINAL_ARTIFACT_CHANGED:'+name)
    dataset=root/registry['freezeBinding']['artifacts']['dataset']['path']
    frame=load_validation_rows(dataset)
    split=core.read_json(lane/'split_manifest.json')['learner_ids']
    if len(frame)!=52789 or frame.student_id.nunique()!=624:
        raise core.PilotError('VALIDATION_COUNTS_INVALID')
    if set(frame.student_id)!=set(split['validation']) or set(frame.student_id)&set(split['test']):
        raise core.PilotError('VALIDATION_MEMBERSHIP_INVALID')
    keys=['student_id','skill_id','interaction_order']
    if frame.duplicated(keys).any() or frame.duplicated(['student_id','skill_id','event_sequence_index']).any():
        raise core.PilotError('VALIDATION_EVENT_ORDER_AMBIGUOUS')
    if not frame.correct.isin([0,1]).all():
        raise core.PilotError('VALIDATION_OUTCOME_INVALID')
    for _,group in frame.groupby('student_id'):
        if not group.event_sequence_index.is_monotonic_increasing:
            raise core.PilotError('VALIDATION_ORDER_INVALID')
    diagnostics=core.read_json(lane/'final_run/bkt_fit_diagnostics.json')
    pooled=BktParameters(**diagnostics['pooled']['parameters'])
    params=pd.read_csv(lane/'final_run/bkt_parameters.csv',float_precision='round_trip')
    per_skill={int(row.skill_id):BktParameters(row.l0,row.learn,row.guess,row.slip)
               for row in params.itertuples() if row.parameter_source=='per_skill'}
    frame['bkt_probability']=predict_bkt_frame(frame,pooled,per_skill)
    metrics=binary_metrics(frame.correct.to_numpy(),frame.bkt_probability.to_numpy())
    expected=diagnostics['validation_log_loss']
    if abs(metrics['log_loss']-expected)>1e-12:
        raise core.PilotError('FROZEN_VALIDATION_LOSS_RECONSTRUCTION_MISMATCH')
    preserved={p.relative_to(root).as_posix():core.file_sha(p) for p in lane.rglob('*') if p.is_file()}
    for binding in registry['freezeBinding']['artifacts'].values():
        preserved[binding['path']]=core.file_sha(root/binding['path'])
    return frame,dict(source_split='validation',validation_rows=52789,validation_learners=624,
        test_prediction_rows_loaded=0,test_rows_materialized=0,bkt_fitted_or_tuned=False,
        bkt_prediction_source='NEW validation inference from immutable frozen BKT parameters; not a pre-existing saved prediction file',
        validation_log_loss_reconstructed=metrics['log_loss'],validation_log_loss_frozen=expected,
        reconstruction_tolerance=1e-12,dataset_sha256=core.file_sha(dataset),
        bkt_parameters_sha256=core.file_sha(lane/'final_run/bkt_parameters.csv'),
        methods_sha256=core.file_sha(root/'research_plan/final_experiments/rq1_methods.py'),
        training_sha256=core.file_sha(root/'research_plan/final_experiments/rq1_training.py'),
        nonexecuted_gate_drift=drift,frozen_asset_snapshot=preserved)


def assert_validation_only(frame,sample,membership):
    allowed=set(membership['validation'])
    forbidden=set(membership['test'])|set(membership['train'])
    if set(frame.learner_split)!={'validation'} or not set(frame.student_id)<=allowed or set(frame.student_id)&forbidden:
        raise core.PilotError('NON_VALIDATION_STREAM_REJECTED')
    if any(row['learner_id'] not in allowed or row['learner_id'] in forbidden for row in sample):
        raise core.PilotError('NON_VALIDATION_TARGET_REJECTED')
    if len(sample)>100 or len({r['learner_id'] for r in sample})>10:
        raise core.PilotError('VALIDATION_PILOT_LIMIT_EXCEEDED')
    for row in sample:
        core.target_payload(frame,row)


def sample_validation(frame,membership):
    assert_validation_only(frame,[],membership)
    sample=core.select_sample(frame)
    assert_validation_only(frame,sample,membership)
    return sample


def revised_protocol(old):
    core.validate_protocol(old)
    new=copy.deepcopy(old)
    new.update(version='rq1-direct-llm-validation-pilot-2.0.0',created_at=core.now(),source_split='validation',
        supersedes_test_pilot_before_execution=True,parent_protocol_sha256=old['protocol_sha256'],
        human_revision='validation-only sample; identical prompt/request schema, model and decoding; no prediction-accuracy optimization',
        fairness_semantics=FAIRNESS,final_test_llm_exposure={'learners':0,'interactions':0})
    del new['protocol_sha256']
    new['protocol_sha256']=core.digest(new)
    if any(new[k]!=old[k] for k in PROMPT_KEYS):
        raise core.PilotError('PROMPT_BEHAVIOR_CHANGED')
    return new


def verify_preserved(root,directory):
    bindings=core.read_json(directory/'PILOT_BINDINGS.json')
    for name,expected in bindings['files'].items():
        if core.file_sha(directory/name)!=expected:
            raise core.PilotError('VALIDATION_FROZEN_FILE_CHANGED:'+name)
    check_snapshot(root,bindings['implementation_sha256'])
    check_snapshot(root,core.read_json(directory/'FROZEN_RQ1_ASSET_AUDIT.json')['frozen_asset_snapshot'])
    check_snapshot(root/OLD,bindings['retired_test_files_sha256'])
    verify_zero_calls(root/OLD)


def prepare_validation(root,output=None,retire=True):
    root=Path(root)
    if retire:
        retire_test_pilot(root)
    old=core.read_json(root/OLD/'DIRECT_LLM_PROMPT_FREEZE.json')
    frame,audit=audit_validation(root)
    directory=Path(output) if output else root/OUTPUT
    if (directory/'PILOT_BINDINGS.json').exists():
        verify_preserved(root,directory)
        return frame,directory
    if directory.exists() and any(directory.iterdir()):
        raise core.PilotError('EXISTING_UNBOUND_VALIDATION_DIRECTORY')
    directory.mkdir(parents=True,exist_ok=True)
    membership=core.read_json(root/'final_research/rq1/split_manifest.json')['learner_ids']
    sample=sample_validation(frame,membership)
    freeze=dict(source_split='validation',created_at=core.now(),seed=core.SEED,rng='numpy.default_rng',numpy_version=np.__version__,
        selection_rule='sort validation learner IDs numerically; sample 10 without replacement; sort selected learners; sort each eligible pool by interaction_order; sample up to 10 without replacement; sort sampled positions',
        eligibility='at least one strictly earlier observed event; no selection by outcome, BKT or expected LLM performance',
        learner_count=len({r['learner_id'] for r in sample}),target_count=len(sample),
        sample_rows_sha256=core.digest(sample),dataset_sha256=audit['dataset_sha256'],
        bkt_probability_provenance=audit['bkt_prediction_source'],bkt_parameters_sha256=audit['bkt_parameters_sha256'],
        old_test_sample_retired_before_execution=True,old_test_sample_llm_calls=0,rows=sample)
    core.freeze_json(directory/'PILOT_SAMPLE_FREEZE.json',freeze)
    core.write_csv(directory/'PILOT_SAMPLE_FREEZE.csv',sample,list(sample[0]))
    protocol=revised_protocol(old)
    core.freeze_json(directory/'DIRECT_LLM_PROMPT_FREEZE.json',protocol)
    (directory/'DIRECT_LLM_PROMPT_FREEZE.md').write_text('# Validation-Only Direct LLM Prompt Freeze\n\n'
        'The prior task, prompts, schema, retry rule and model are unchanged. Only split/provenance metadata changes.\n\n'
        '```json\n'+json.dumps(protocol,indent=2)+'\n```\n',encoding='utf-8')
    core.freeze_json(directory/'FROZEN_RQ1_ASSET_AUDIT.json',audit)
    validation_predictions=frame[['student_id','skill_id','interaction_order','event_sequence_index','correct','bkt_probability']]
    validation_predictions.to_csv(directory/'validation_bkt_predictions.csv.gz',index=False,compression={'method':'gzip','mtime':0})
    authorization=dict(status='APPROVED',source='explicit human correction in current task',recorded_at=core.now(),
        scope='VALIDATION_ONLY_STEP_12L',provider_hostname=old['config']['provider_hostname'],
        model=old['config']['model'],max_learners=10,max_targets=100,
        allowed=['relative sequence order','opaque skill_id','historical binary outcomes','target skill_id'],
        forbidden=['learner ID','PII','question text','answer choices or key','target/future/same-event outcomes','BKT/PFA/prior output','Graph'],
        full_test_authorized=False,prompt_accuracy_optimization_authorized=False)
    core.freeze_json(directory/'HUMAN_EXPORT_AUTHORIZATION.json',authorization)
    for row in sample:
        core.append_jsonl(directory/'MODEL_INPUTS.jsonl',dict(target_interaction_id=row['target_interaction_id'],
            source_split='validation',model_input=core.target_payload(frame,row)))
    (directory/'LLM_HISTORY_LEAKAGE_AUDIT.md').write_text('# Validation-Only Leakage Audit\n\nStatus: PASS_OFFLINE\n\n'
        '- Source: 52,789 validation rows / 624 validation learners, checked against frozen split manifest.\n'
        '- All sample learners belong exclusively to validation; train/test membership is rejected before dispatch.\n'
        '- History event_sequence_index is strictly less than target; co-tagged current event is excluded.\n'
        '- Request fields: history{skill_id,outcome,sequence_order}, target_skill_id only. Local target IDs are not sent.\n'
        '- No target/future outcomes, question content, choices, keys, model outputs, Graph or learner identity.\n'
        '- Full permitted multi-skill history is retained without truncation.\n'
        '- Same-sequence prior co-tags retain tied sequence_order. This is event-order proxy, not a timestamp.\n'
        '- BKT validation predictions are recomputed from frozen parameters, with the original validation loss reproduced; no fitting/tuning.\n\n'
        +FAIRNESS+'\n\nSpecialized fitted BKT versus zero-shot general-purpose Direct LLM only. '
        'No generalization to all possible LLM adaptation/training strategies.\n\nFINAL TEST LLM EXPOSURE: 0 learners / 0 interactions\n',encoding='utf-8')
    code=['rq1_llm_validation_pilot.py','rq1_llm_pilot.py','rq1_llm_pilot_report.py','rq1_methods.py','rq1_training.py']
    core.freeze_json(directory/'PILOT_BINDINGS.json',dict(created_at=core.now(),files=snapshot(directory),
        implementation_sha256={f'research_plan/final_experiments/{name}':core.file_sha(root/f'research_plan/final_experiments/{name}') for name in code},
        retired_test_files_sha256=snapshot(root/OLD)))
    if output is None:
        core.write_json(root/'final_research/rq1_llm_baseline/ACTIVE_PILOT.json',dict(source_split='validation',
            directory=OUTPUT.as_posix(),test_sample=OLD.as_posix(),test_sample_status='RETIRED_BEFORE_EXECUTION',test_sample_calls=0))
    return frame,directory


def execute_validation(root,directory,call=None):
    verify_preserved(root,directory)
    frame,_=audit_validation(root)
    membership=core.read_json(root/'final_research/rq1/split_manifest.json')['learner_ids']
    sample_file=core.read_json(directory/'PILOT_SAMPLE_FREEZE.json')
    if sample_file['source_split']!='validation':
        raise core.PilotError('NON_VALIDATION_SAMPLE_REJECTED')
    sample=sample_file['rows']
    assert_validation_only(frame,sample,membership)
    if sample!=sample_validation(frame,membership):
        raise core.PilotError('VALIDATION_SAMPLE_NOT_REPRODUCIBLE')
    protocol=core.read_json(directory/'DIRECT_LLM_PROMPT_FREEZE.json')
    parent=core.read_json(root/OLD/'DIRECT_LLM_PROMPT_FREEZE.json')
    if protocol.get('source_split')!='validation' or any(protocol[k]!=parent[k] for k in PROMPT_KEYS):
        raise core.PilotError('VALIDATION_PROMPT_CHANGED')
    auth=core.read_json(directory/'HUMAN_EXPORT_AUTHORIZATION.json')
    if auth['status']!='APPROVED' or auth['scope']!='VALIDATION_ONLY_STEP_12L' or auth['full_test_authorized']:
        raise core.PilotError('VALIDATION_AUTHORIZATION_INVALID')
    if call is None:
        config,key,base=core.configuration(os.environ)
        if config!=protocol['config'] or config['provider_hostname']!=auth['provider_hostname']:
            raise core.PilotError('FROZEN_VALIDATION_API_CONFIG_CHANGED')
        call=lambda body:core.provider_call(body,config,key,base)
    allowed_payloads={core.digest(core.make_request_body(protocol,core.target_payload(frame,row),retry=retry))
                      for row in sample for retry in (False,True)}
    def checked_call(body):
        if core.digest(body) not in allowed_payloads:
            raise core.PilotError('OUTBOUND_REQUEST_NOT_VALIDATION_ALLOWLISTED')
        return call(body)
    return core.run_predictions(directory,frame,sample,protocol,checked_call)


def write_reports(root,directory,update_root=True):
    verify_preserved(root,directory)
    state=core.read_json(directory/'PILOT_EXECUTION_MANIFEST.json')
    sample=core.read_json(directory/'PILOT_SAMPLE_FREEZE.json')
    protocol=core.read_json(directory/'DIRECT_LLM_PROMPT_FREEZE.json')
    audit=core.read_json(directory/'FROZEN_RQ1_ASSET_AUDIT.json')
    state.update(source_split='validation',old_test_sample_status='RETIRED_BEFORE_EXECUTION',old_test_sample_api_calls=0,
        final_test_llm_exposure={'learners':0,'interactions':0},rq1_unchanged_after_execution=True,
        retired_test_artifacts_unchanged=True,human_verify_required=True,estimated_cost='NOT_COMPUTED',
        original_prompt_preserved=True,bkt_fitted_or_tuned=False,
        sample_frozen_before_first_call=sample['created_at']<state['first_call_at'] if state['first_call_at'] else None,
        prompt_frozen_before_first_call=protocol['created_at']<state['first_call_at'] if state['first_call_at'] else None)
    rows=state['rows']
    paired=core.pair_metrics(rows)
    core.write_csv(directory/'direct_llm_pilot_predictions.csv',rows,FIELDS)
    core.write_csv(directory/'direct_llm_pilot_usage.csv',state['usage'],USAGE_FIELDS)
    core.write_csv(directory/'paired_bkt_llm_pilot_comparison.csv',paired,
                   ['metric','paired_n','bkt','llm','llm_minus_bkt','difference_direction'])
    if not (directory/'direct_llm_pilot_raw_outputs.jsonl').exists():
        (directory/'direct_llm_pilot_raw_outputs.jsonl').touch()
    metrics=table(paired,['metric','paired_n','bkt','llm','llm_minus_bkt']) if paired else 'NOT RUN: no valid LLM probabilities are available.'
    ops=table(operations(state),['measure','observed_calls','mean','median','total'])
    history=[r['history_length'] for r in sample['rows']]
    status=state['status']
    exposure='''OLD TEST PILOT SAMPLE: RETIRED_BEFORE_EXECUTION
API CALLS = 0
NEW PILOT SOURCE: VALIDATION
FINAL TEST LLM EXPOSURE: 0 learners / 0 interactions
HUMAN VERIFY REQUIRED: YES'''
    limitations=('Validation-only feasibility pilot, not confirmatory performance evidence. These learners '
        'were already part of RQ1 validation/model selection, not an independent held-out comparison. '
        'No prompt optimization by prediction accuracy is authorized or performed. No BKT/LLM superiority, '
        'true mastery, pedagogical effectiveness or learning gain is established. '
        'BKT was train-fitted and validation-selected; LLM is zero-shot/pretrained with opaque skill IDs. '
        'This does not generalize to all LLM adaptation/training strategies. '
        'At most 10 targets per learner and nonempty history do not represent full context tails or cold starts.')
    cost=f'''# Validation Pilot Cost and Context Report

{ops}

History rows: minimum {min(history)}, median {float(np.median(history))}, maximum {max(history)}.
No truncation or compression. All earlier permitted validation interactions remain observable.
Tokens and latency above are per API call, including schema retries. Per-target CSV sums both
calls when known. Missing provider counters are NOT_AVAILABLE, not zero. Thought tokens, if
reported, are separate from visible output tokens. Costs are NOT_COMPUTED: no explicit price
is configured. Obtain actual provider pricing and a human-approved cap before any full run.
No extrapolation to 47,921 targets is treated as a reliable cost estimate from this pilot.
'''
    (directory/'PILOT_COST_AND_CONTEXT_REPORT.md').write_text(cost,encoding='utf-8')
    results=f'''# Validation-Only Direct LLM Pilot Results

Status: {status}
Reason: {state['reason'] or 'NONE'}

{exposure}

Selected: {sample['learner_count']} validation learners / {sample['target_count']} targets.
Completed: {state['completed_targets']}; valid: {state['valid_targets']}; invalid: {state['invalid_targets']}.

{metrics}

Differences are raw LLM minus BKT on identical valid validation targets, descriptive only.
Lower LogLoss/Brier/RMSE and higher AUC/accuracy are better. No p-values or winner claims.

{FAIRNESS}

{limitations}
'''
    (directory/'PILOT_RESULTS.md').write_text(results,encoding='utf-8')
    timing='NOT_APPLICABLE_NO_CALL' if not state['first_call_at'] else str(state['prompt_frozen_before_first_call'])
    report=f'''# Step 12L - Human-Corrected Validation-Only Direct LLM Pilot

Status: {status}

{exposure}

## 1. Requested Task
Retire the never-executed test sample, re-freeze exclusively from validation, and run only
the authorized feasibility pilot. No full test experiment and no accuracy-based prompt optimization.

## 2. Frozen RQ1 Assets Used
Original RQ1 remains CLOSED_IMMUTABLE. Normative protocol, freeze, closure, registry, final
manifest, parameter and method fingerprints are checked. Original RQ1 files are unchanged.
Test predictions are hashed for preservation only, not parsed or sent to an LLM.
The known shared gate drift from later RQ2 work is recorded; that gate is not executed.
Dataset SHA: `{audit['dataset_sha256']}`. BKT parameters SHA: `{audit['bkt_parameters_sha256']}`.

## 3. Pilot Sample Freeze
Source VALIDATION; seed {core.SEED}; {sample['learner_count']} learners / {sample['target_count']} targets.
Same deterministic sampling/eligibility algorithm as retired sample, with validation membership only.
Created: {sample['created_at']}. Sample rows SHA: `{sample['sample_rows_sha256']}`.
All sample and history learners pass validation allowlisting and train/test disjointness checks.
Old 10-test-learner / 91-target artifacts are preserved byte-for-byte with additive RETIREMENT.json.

## 4. LLM Model / Provider Configuration
Model `{protocol['config']['model']}`, hostname `{protocol['config']['provider_hostname']}`.
Explicit human export approval is recorded in HUMAN_EXPORT_AUTHORIZATION.json, validation only.
No learner identifiers, PII, question content, target/future outcomes, model predictions or graph authorized.

## 5. Prompt Freeze
System/user prompt, output schema, temperature 0, top_p 1, max output tokens
{protocol['config']['max_output_tokens']}, retry rule and timeout {protocol['timeout_seconds']}s are unchanged.
New SHA `{protocol['protocol_sha256']}` reflects split/provenance metadata, not prompt optimization.
Parent SHA `{protocol['parent_protocol_sha256']}`. Frozen before first call: {timing}.
After any call, no model/prompt/schema change or selective re-execution is permitted.

## 6. Information-Matching Controls
{FAIRNESS}

This is specialized fitted BKT versus zero-shot general-purpose Direct LLM, not all LLM strategies.
Identically transformed histories are NOT claimed. Train/population exposure is NOT matched.

## 7. Leakage Audit
Input allowlist: relative sequence_order, opaque skill_id, prior binary outcome, target_skill_id.
Only events strictly earlier than the target; same-event co-tags excluded. No history truncation.
No learner ID, question text, choices, keys, current/future label, BKT/PFA/prior output or Graph.
Every outbound request is hash-allowlisted against reconstructed validation-only payloads.
LLM_HISTORY_LEAKAGE_AUDIT.md and MODEL_INPUTS.jsonl contain offline audit evidence.

## 8. Calls Executed
Total API attempts {state['total_api_calls']}; completed targets {state['completed_targets']}.
Started {state['started_at']}; first call {state['first_call_at']}; finished {state['finished_at']}.
Pending/uncertain call: {json.dumps(state['pending_call'])}.
Old test pilot calls 0. Final test LLM exposure 0 learners / 0 interactions.

## 9. Output Validity
Initial valid {state['initial_valid_targets']}; targets retried {state['retry_targets']};
final valid {state['valid_targets']}; final invalid {state['invalid_targets']}.
Strict numeric JSON only. At most one schema-only retry, no transport retry or manual repair.
Stop when post-retry invalid fraction exceeds 10 percent. No simulated outputs.

## 10. Pilot Metrics
{metrics}

## 11. Paired Descriptive BKT vs LLM Results
Validation targets only; both metrics use the identical subset with valid LLM probabilities.
Validation BKT probabilities were not previously stored per row: they were reconstructed using
frozen parameters and the unchanged inference function, with no fitting or selection.
Reconstructed full-validation LogLoss {audit['validation_log_loss_reconstructed']:.16f},
frozen LogLoss {audit['validation_log_loss_frozen']:.16f}; tolerance 1e-12 PASS.
CSV column frozen_bkt_probability means prediction from frozen parameters, not an old saved row.
No inferential comparison, superiority conclusion, or accuracy-based prompt choice is authorized.

## 12. Token / Latency / Cost
{ops}
Estimated cost NOT_COMPUTED; no project price configured. See PILOT_COST_AND_CONTEXT_REPORT.md.

## 13. Findings
{'All selected validation targets completed within the predeclared output-validity policy. This supports technical feasibility only.' if status=='PASS' else 'Execution stopped: '+str(state['reason'])+'. Partial/invalid outcomes cannot be presented as successful pilot completion.'}
The retired held-out sample and all original RQ1 evidence remain intact.

## 14. Limitations
{limitations}

## 15. Changes From Previous State
Additive retirement records, new validation_v2 sample/protocol/artifacts and new validation-only
entry point. Original test sample files, prompts, reports and ZIP are not overwritten or deleted.
No frozen BKT training, original RQ1 test replay, graph changes or RQ2 changes.

## 16. Research Impact
API/schema/context/leakage feasibility and descriptive validation behavior only. Final held-out
Direct LLM evaluation remains unseen and requires a later explicitly authorized one-shot protocol.

## 17. Human Verify Required
HUMAN VERIFY REQUIRED: YES. Inspect retirement, membership, request fields, prompt hashes,
raw outputs, validity, API usage, latency, costs and frozen BKT inference provenance.

## 18. Human Decision Needed
{'Review the validation pilot and separately approve/refuse a frozen full test protocol with an explicit cost cap. No automatic advance.' if status=='PASS' else 'Review the break condition. If the frozen prompt/schema is technically broken, authorize a new technical protocol revision; do not tune against outcomes.'}

## 19. Break Conditions Triggered
{state['reason'] or 'NONE'}

## 20. Final Gate Status
VALIDATION_PILOT: {status}. FULL_TEST_LLM_GATE: CLOSED_PENDING_EXPLICIT_HUMAN_APPROVAL.
ORIGINAL_RQ1: CLOSED_IMMUTABLE. TEST_EXPOSURE: ZERO.

## 21. Recommended Next Step
Read NEXT_REQUEST_DRAFT.md only. Do not execute full held-out evaluation.

## 22. Files To Return For Analysis
All revised pilot artifacts under `{OUTPUT.as_posix()}`, this report, PIPELINE_PROGRESS.md,
NEXT_REQUEST_DRAFT.md, and retirement records in `{OLD.as_posix()}`. PILOT_PACKAGE.zip contains
the revised handoff, with no copied test-sample response histories. Raw model text is untrusted data.
'''
    (directory/REPORT).write_text(report,encoding='utf-8')
    if update_root:
        (root/REPORT).write_text(report,encoding='utf-8')
        title=('STEP 12M - FULL RQ1 DIRECT LLM BASELINE ON FROZEN HELD-OUT TEST PROTOCOL' if status=='PASS'
               else 'STEP 12M - REVISE AND RE-FREEZE DIRECT LLM BASELINE PROTOCOL')
        draft=f'''# {title}

Status: DRAFT ONLY - DO NOT EXECUTE

{exposure}

Human must review validation-only Step 12L before authorizing more calls. Current status
{status}; reason {state['reason'] or 'none'}. No accuracy-based prompt optimization.

{'Propose a separate one-shot 625-test-learner / 47,921-target protocol. Preserve accepted prompt/model/schema/decoding, use strictly prior-event histories including empty histories, preflight long contexts, freeze cost cap and invalid/missing-output rules. Use the original metric semantics, 1,000 paired learner bootstrap replicates and a predeclared multiple-comparison family without changing original RQ1 statistics. No target replacements or selective repeats. The validation pilot must not be counted as held-out evidence.' if status=='PASS' else 'Review only the technical break condition. If necessary, authorize a new validation-only prompt/schema version before any further call. Preserve invalid outputs and all frozen artifacts. Do not optimize using prediction accuracy. No full held-out run is authorized.'}

Fairness: {FAIRNESS}
Scope: specialized fitted BKT vs zero-shot general-purpose Direct LLM, not all LLM strategies.
All eventual full-run inputs must remain de-identified. No question content or model outputs.
STOP: no full experiment without a separate explicit human approval.
'''
        (root/'NEXT_REQUEST_DRAFT.md').write_text(draft,encoding='utf-8')
        replace_progress(root/'PIPELINE_PROGRESS.md',f'''<!-- STEP12L:START -->
## Step 12L - RQ1 supplementary Direct LLM validation-only pilot

Status: **{status}**. Reason: `{state['reason'] or 'NONE'}`.
OLD TEST PILOT SAMPLE: RETIRED_BEFORE_EXECUTION; API CALLS = 0.
NEW PILOT SOURCE: VALIDATION.
FINAL TEST LLM EXPOSURE: 0 learners / 0 interactions.
Revised artifacts: `{OUTPUT.as_posix()}`. Original RQ1 remains CLOSED_IMMUTABLE.
Full held-out Direct LLM run is NOT AUTHORIZED. HUMAN VERIFY REQUIRED: YES.
<!-- STEP12L:END -->''')
        for name in ('NEXT_REQUEST_DRAFT.md','PIPELINE_PROGRESS.md'):
            (directory/name).write_bytes((root/name).read_bytes())
    state['generated_at']=core.now()
    state['output_sha256']={p.name:core.file_sha(p) for p in directory.iterdir()
                           if p.is_file() and p.name not in ('PILOT_EXECUTION_MANIFEST.json','PILOT_PACKAGE.zip')}
    core.write_json(directory/'PILOT_EXECUTION_MANIFEST.json',state)
    with zipfile.ZipFile(directory/'PILOT_PACKAGE.zip','w',compression=zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(directory.iterdir()):
            if path.is_file() and path.name!='PILOT_PACKAGE.zip':
                archive.write(path,path.name)
        for name in ('RETIREMENT.json','RETIREMENT.md'):
            if (root/OLD/name).exists():
                archive.write(root/OLD/name,'retired_test_receipts/'+name)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('mode',choices=['prepare','execute','report'])
    args=parser.parse_args()
    root=Path(__file__).resolve().parents[2]
    core.load_env(root)
    directory=root/OUTPUT
    try:
        if args.mode=='report':
            write_reports(root,directory)
            return 0
        _,directory=prepare_validation(root)
        if args.mode=='prepare':
            sample=core.read_json(directory/'PILOT_SAMPLE_FREEZE.json')
            print(core.canonical(dict(status='PREPARED',source='VALIDATION',targets=sample['target_count'],learners=sample['learner_count'])))
            return 0
        state=execute_validation(root,directory)
        write_reports(root,directory)
        print(core.canonical(dict(status=state['status'],reason=state['reason'],api_calls=state['total_api_calls'],test_llm_exposure=0)))
        return 0 if state['status']=='PASS' else 2
    except core.PilotError as exc:
        print(core.canonical(dict(status='BLOCKED',reason=str(exc))))
        return 2


if __name__=='__main__':
    raise SystemExit(main())
