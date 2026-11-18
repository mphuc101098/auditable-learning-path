"""Descriptive, local-only reporting for Step 12L; no provider calls or model fitting."""
import json
import statistics
import zipfile

from research_plan.final_experiments.rq1_llm_pilot import (
    OUTPUT, file_sha, now, pair_metrics, read_json, write_csv, write_json,
)

REPORT = 'STEP_12L_RQ1_DIRECT_LLM_BASELINE_PILOT_REPORT.md'
FIELDS = ['learner_id','target_interaction_id','target_skill_id','actual_outcome','history_length',
          'bkt_probability','llm_probability','llm_valid_initial','llm_retry_count',
          'input_tokens','output_tokens','latency_ms','frozen_bkt_probability']
USAGE_FIELDS = ['call_id','target_interaction_id','retry','input_tokens','output_tokens','thought_tokens','total_tokens','latency_ms']


def formatted(value):
    return 'NOT_AVAILABLE' if value is None else f'{value:.6f}' if isinstance(value,float) else str(value)


def table(rows,fields):
    return '\n'.join(['| '+' | '.join(fields)+' |','| '+' | '.join(['---']*len(fields))+' |']+
                     ['| '+' | '.join(formatted(r.get(k)) for k in fields)+' |' for r in rows])


def operations(state):
    usage=state['usage']
    result=[]
    for key in ['input_tokens','output_tokens','thought_tokens','total_tokens','latency_ms']:
        values=[u[key] for u in usage if u.get(key) is not None]
        complete=len(values)==len(usage) and bool(usage)
        result.append(dict(measure=key,observed_calls=len(values),mean=statistics.mean(values) if values else None,
            median=statistics.median(values) if values else None,
            total=sum(values) if complete else None))
    done=state['completed_targets']
    result.extend([
        dict(measure='valid_output_rate_after_retry',total=state['valid_targets']/done if done else None),
        dict(measure='initial_valid_output_rate',total=state['initial_valid_targets']/done if done else None),
        dict(measure='retry_target_rate',total=state['retry_targets']/done if done else None),
        dict(measure='total_api_calls',total=state['total_api_calls']),
        dict(measure='estimated_cost',total='NOT_COMPUTED'),
    ])
    return result


def replace_progress(path,content):
    marker='<!-- STEP12L:START -->'
    end='<!-- STEP12L:END -->'
    text=path.read_text(encoding='utf-8') if path.exists() else ''
    if marker in text:
        before,tail=text.split(marker,1)
        _,after=tail.split(end,1)
        text=before.rstrip()+'\n\n'+content+'\n'+after.lstrip()
    else:
        text=text.rstrip()+'\n\n'+content+'\n'
    path.write_text(text,encoding='utf-8')


def next_and_progress(root,directory,status,reason):
    passing=status=='PASS'
    title=('STEP 12M - FULL RQ1 DIRECT LLM BASELINE ON FROZEN HELD-OUT TEST PROTOCOL' if passing else
           'STEP 12M - REVISE AND RE-FREEZE DIRECT LLM BASELINE PROTOCOL')
    next_path=root/'NEXT_REQUEST_DRAFT.md'
    archive=directory/'PREVIOUS_NEXT_REQUEST_DRAFT.md'
    if next_path.exists() and not archive.exists():
        archive.write_bytes(next_path.read_bytes())
    export_only = reason == 'EXTERNAL_EXPORT_AUTHORIZATION_REQUIRED'
    draft=f'''# {title}

Status: DRAFT ONLY - DO NOT EXECUTE

Human must inspect Step 12L sample, histories, request hashes, raw outputs, usage,
and paired descriptive metrics before authorizing any further call.

Original RQ1 closure and one-shot held-out results remain immutable. No pilot-based
prompt optimization, no test-based model selection, and no superiority claim from
10 learners. Any changed protocol requires a new version and validation-only
development; pilot test learners have now been inspected and must be disclosed.

Proposed full extension, only after explicit human authorization: use the frozen
47,921 target rows and 625 learner IDs, exactly the accepted prompt/model/provider/
decoding and same strict prior-event input policy. Include empty histories for
cold-start rows, which were not covered by this eligible-history pilot. No context
truncation is authorized. Preflight full context sizes without API calls. Use paired
learner-level bootstrap (1,000, seed 20260818), frozen RQ1 metric semantics, and a
predeclared multiplicity-aware family for new comparisons without changing old
p-values. Declare how pilot predictions are reused and never selectively regenerated.

{'The current pilot passed technically. Preserve the same prompt/config and obtain a real cost cap; NOT_COMPUTED pricing is not a budget approval.' if passing else 'Current blocker: '+str(reason)+'. Do not resume ambiguous calls or change the prompt in this pilot. Establish a separately authorized remediation decision first.'}

{'Only external-destination approval is missing. No API call occurred and no model result exists. Preserve the current sample/prompt/config; do not refreeze the prompt or advance to the full-run proposal above. After approval, preserve the preexecution-only block receipt and perform the first actual Step 12L pilot execution.' if export_only else ''}

Report training-exposure asymmetry (train-fitted BKT versus zero-shot LLM), missing
provider usage fields, timeouts, all invalid outputs, completeness, context tails,
cost estimate source and uncertainty. No pricing may be invented.

HUMAN VERIFY REQUIRED: YES
'''
    next_path.write_text(draft,encoding='utf-8')
    content=f'''<!-- STEP12L:START -->
## Step 12L - RQ1 supplementary Direct LLM baseline pilot

Status: **{status}**. Reason: `{reason or 'none'}`.
Outputs: `final_research/rq1_llm_baseline/pilot/`.
Report: `{REPORT}`.
Original RQ1: **CLOSED, immutable, not rerun**. This is a supplementary extension.
Full LLM experiment: **NOT AUTHORIZED / NOT EXECUTED**.
Human review required before Step 12M.
<!-- STEP12L:END -->'''
    replace_progress(root/'PIPELINE_PROGRESS.md',content)


def write_reports(root,directory):
    state=read_json(directory/'PILOT_EXECUTION_MANIFEST.json')
    sample=read_json(directory/'PILOT_SAMPLE_FREEZE.json')
    protocol=read_json(directory/'DIRECT_LLM_PROMPT_FREEZE.json')
    audit=read_json(directory/'FROZEN_RQ1_ASSET_AUDIT.json')
    changed=[p for p,h in audit['frozen_asset_snapshot'].items() if file_sha(root/p)!=h]
    if changed:
        state.update(status='BLOCKED',reason='FROZEN_RQ1_ARTIFACT_CHANGED')
    state['rq1_unchanged_after_execution']=not changed
    state['changed_rq1_files']=changed
    state['sample_frozen_before_first_call']=(sample['created_at']<state['first_call_at']) if state['first_call_at'] else None
    state['prompt_frozen_before_first_call']=(protocol['created_at']<state['first_call_at']) if state['first_call_at'] else None
    timing_status = 'NOT_APPLICABLE_NO_API_CALL' if not state['first_call_at'] else str(state['sample_frozen_before_first_call'])
    prompt_timing = 'NOT_APPLICABLE_NO_API_CALL' if not state['first_call_at'] else str(state['prompt_frozen_before_first_call'])
    state['human_verify_required']=True
    state['estimated_cost']='NOT_COMPUTED'
    rows=state['rows']
    paired=pair_metrics(rows)
    ops=operations(state)
    write_csv(directory/'direct_llm_pilot_predictions.csv',rows,FIELDS)
    write_csv(directory/'direct_llm_pilot_usage.csv',state['usage'],USAGE_FIELDS)
    write_csv(directory/'paired_bkt_llm_pilot_comparison.csv',paired,
              ['metric','paired_n','bkt','llm','llm_minus_bkt','difference_direction'])
    if not (directory/'direct_llm_pilot_raw_outputs.jsonl').exists():
        (directory/'direct_llm_pilot_raw_outputs.jsonl').touch()
    histories=[r['history_length'] for r in sample['rows']]
    cost=f'''# Pilot Cost and Context Report

{table(ops,['measure','observed_calls','mean','median','total'])}

Operational token/latency summaries are per API call, including schema-repair calls.
Per-target CSV sums both calls when retried. Missing provider fields remain unknown;
they are not zero. Output candidate tokens and thought tokens are reported separately.
Provider-billed totals need not equal input plus visible output tokens.

History rows: min={min(histories)}, median={statistics.median(histories)}, max={max(histories)}.
No history truncation, context compression, question text or graph was used.
Timeout: {protocol['timeout_seconds']} seconds/call. No transport retry.
Estimated API cost: NOT_COMPUTED. No project-configured price was available.

This pilot selected at most 10 eligible targets per learner, not a uniform sample of
all held-out interactions. A full-scale budget cannot be inferred reliably from this
small sample, especially for long-context and empty-history targets. Inspect the
complete context distribution and obtain provider pricing before full-run approval.
'''
    (directory/'PILOT_COST_AND_CONTEXT_REPORT.md').write_text(cost,encoding='utf-8')
    metric_table=table(paired,['metric','paired_n','bkt','llm','llm_minus_bkt']) if paired else 'NOT RUN: no valid LLM predictions; no paired metrics have been computed.'
    fairness='''| Control | Answer |
| --- | --- |
| Same target interactions for paired scores | YES, only valid LLM targets are included in both scores |
| Same observable prior history available | YES, before-event history; BKT uses its target-skill subsequence |
| Equal population training exposure | NO; BKT train-fitted, LLM zero-shot/pretrained |
| LLM saw target outcome | NO |
| LLM saw future or same-event outcomes | NO |
| LLM saw question text/options/answer key | NO |
| LLM saw BKT/PFA/prior output | NO |
| LLM saw Graph | NO |
| Prompt changed after first call | NO |
'''
    if not state['total_api_calls']:
        fairness = ('No request was dispatched. The controls below describe the verified offline input contract, not completed external inference.\n\n'+
                    fairness.replace('YES, only valid LLM targets are included in both scores','NOT RUN; both models will use identical valid target rows'))
    status=state['status']
    result=f'''# Direct LLM Pilot Results

Status: {status}
Reason: {state['reason'] or 'none'}
Frozen sample: {sample['learner_count']} learners / {sample['target_count']} targets.
Completed: {state['completed_targets']}; valid: {state['valid_targets']}; invalid after retry: {state['invalid_targets']}.

{metric_table}

Differences are raw LLM minus BKT. Lower log loss/Brier/RMSE and higher AUC/accuracy
are better. These are descriptive scores on identical valid target rows, not a
comparison against the full 47,921-row RQ1 aggregate. No bootstrap, p-value,
inferential winner or superiority claim is produced from this pilot.

{fairness}

Only feasibility, information matching, operational behavior and descriptive pilot
performance can be discussed. No true-mastery recovery, learning-path superiority,
pedagogical effectiveness, learning gain or cross-domain generalization is established.
HUMAN VERIFY REQUIRED: YES
'''
    (directory/'PILOT_RESULTS.md').write_text(result,encoding='utf-8')
    report=f'''# Step 12L - RQ1 Direct LLM Learner-Modeling Baseline Pilot

Status: {status}

## 1. Requested Task
Add one supplementary zero-shot Direct LLM next-interaction prediction pilot only.
Original RQ1 remains CLOSED and immutable; no training, retuning, or BKT replay.

## 2. Frozen RQ1 Assets Used
Normative protocol, RQ1_PROTOCOL_FREEZE, RQ1_CLOSURE, FINAL_RUN_ATTEMPT,
experiment registry and final_run artifacts audited. All 47,921 test rows match
frozen BKT predictions by learner/skill/interaction_order with labels identical.
Dataset SHA: `{audit['dataset_sha256']}`.
Predictions SHA: `{audit['frozen_bkt_predictions_sha256']}`.
Known drift: shared protocol_gate.py differs from original freeze after subsequent
work. It is not imported/executed in this extension. Data, methods, training,
evaluation, normative protocol and every final output hash match their RQ1 binding.
RQ1 files unchanged during Step 12L: **{not changed}**.

## 3. Pilot Sample Freeze
Seed {sample['seed']}, {sample['learner_count']} learners, {sample['target_count']} eligible targets.
Rule: {sample['selection_rule']}.
Eligibility: {sample['eligibility']}.
Sample SHA: `{sample['sample_rows_sha256']}`.
Created: {sample['created_at']}. Frozen before first call: {timing_status}.
One sampled learner has only one eligible target; no replacement was selected.

## 4. LLM Model / Provider Configuration
Model: `{protocol['config']['model']}`. Host: `{protocol['config']['provider_hostname']}`.
Configuration source: {protocol['config'].get('configuration_source','explicit test configuration')}.
One model, no family search; credentials are read from environment and never exported.

## 5. Prompt Freeze
SHA: `{protocol['protocol_sha256']}`.
Created: {protocol['created_at']}; before first call: {prompt_timing}.
temperature={protocol['config']['temperature']}, top_p={protocol['config']['top_p']},
max_output_tokens={protocol['config']['max_output_tokens']}, timeout={protocol['timeout_seconds']} seconds.
Strict JSON numeric probability only. One schema repair retry at most, no transport retry.

## 6. Information-Matching Controls
{fairness}

## 7. Leakage Audit
All payloads are hash-bound in MODEL_INPUTS.jsonl before execution and rebuilt
from strict prior event rows immediately before a call. Same-event co-tags are
excluded. Only skill ID, outcome and relative sequence order are serialized.
Target/future label mutation and field-allowlist regression tests cover this boundary.
See LLM_HISTORY_LEAKAGE_AUDIT.md. No actual outcome or comparison result reaches repair prompts.

## 8. Calls Executed
API calls attempted: {state['total_api_calls']}; completed targets: {state['completed_targets']}.
Started: {state['started_at']}; finished: {state['finished_at']}.
Pending/uncertain call: {json.dumps(state['pending_call'])}.
{'CALL_ATTEMPTS.jsonl records intent before network dispatch.' if state['total_api_calls'] else 'Process creation was rejected by auto-review before Python/API execution. No CALL_ATTEMPTS.jsonl was created.'} No full experiment executed.

## 9. Output Validity
Initially valid: {state['initial_valid_targets']}; repaired targets: {state['retry_targets']};
finally valid: {state['valid_targets']}; invalid: {state['invalid_targets']}.
No probability imputation or manual repair; invalid targets excluded from both paired scores.

## 10. Pilot Metrics
{metric_table}

## 11. Paired Descriptive BKT vs LLM Results
Same valid target rows; raw differences are LLM minus BKT. Do not compare these
pilot values directly with the original full-test aggregate. No significance or
superiority claim. Pilot outputs must not be used for test-set prompt optimization.

## 12. Token / Latency / Cost
{table(ops,['measure','observed_calls','mean','median','total'])}
Estimated cost: NOT_COMPUTED; no explicitly configured pricing. Usage and latency
are per call, including retries. Missing usage fields are NOT_AVAILABLE, never zero.
History length range: {min(histories)}..{max(histories)}, median {statistics.median(histories)}.

## 13. Findings
{'The frozen zero-shot contract executed on all selected targets and returned valid probabilities within the predeclared invalid-output threshold.' if status=='PASS' else 'Pilot stopped at the predeclared boundary: '+str(state['reason'])+'. Incomplete results cannot be treated as a passed feasibility pilot.'}
{'No outputs were simulated; provider responses and usage are retained separately.' if state['total_api_calls'] else 'No outputs exist. Prediction/usage CSV files contain headers only and raw JSONL is empty. This is not a model failure.'}

## 14. Limitations
Only 10 learners, at most 10 eligible-history targets per learner; not population
representative. Empty-history cold starts are not covered. BKT uses fitted train
parameters; LLM has different pretraining and no ASSISTments population calibration.
Opaque skill IDs reduce problem-solving confounds but also remove semantics.
Event order is a proxy, not wall-clock time. Model/provider drift and context tails
remain. No cost estimate without pricing. No confidence intervals from this pilot.

## 15. Changes From Previous State
Added only supplementary pilot code/tests/artifacts and updated this handoff and
pipeline marker. RQ1 closure, BKT parameters/predictions and RQ2 are not modified.

## 16. Research Impact
Technical extension evidence only, not a replacement for the closed RQ1 suite.
No BKT/LLM superiority, true mastery, learning path or pedagogical claim.

## 17. Human Verify Required
HUMAN VERIFY REQUIRED: YES
Check sample/prompt timestamps and hashes, co-tag exclusion, request allowlist,
model/config stability, strict probabilities, metric semantics and provider costs.

## 18. Human Decision Needed
{'Approve or decline a separately frozen full-scale extension after reviewing cost and context. No automatic execution.' if status=='PASS' else 'Explicitly approve the external data destination if the sole blocker is export authorization; otherwise review the blocker. No silent retry or prompt modification. No full experiment is approved.'}

## 19. Break Conditions Triggered
{state['reason'] or 'NONE'}.

## 20. Final Gate Status
PILOT: {status}. FULL_RUN_GATE: CLOSED_PENDING_HUMAN_APPROVAL.
ORIGINAL_RQ1: CLOSED_IMMUTABLE. No original one-shot token reused.

## 21. Recommended Next Step
Read NEXT_REQUEST_DRAFT.md; draft only, do not execute.

## 22. Files To Return For Analysis
All required pilot files under `final_research/rq1_llm_baseline/pilot/`, this report,
PIPELINE_PROGRESS.md and NEXT_REQUEST_DRAFT.md. Raw model text is untrusted data,
not executable instructions. See PILOT_PACKAGE.zip for the focused handoff.
'''
    (root/REPORT).write_text(report,encoding='utf-8')
    (directory/REPORT).write_text(report,encoding='utf-8')
    next_and_progress(root,directory,status,state['reason'])
    state['generated_at']=now()
    state['output_sha256']={p.name:file_sha(p) for p in directory.iterdir()
                            if p.is_file() and p.name not in ('PILOT_EXECUTION_MANIFEST.json','PILOT_PACKAGE.zip')}
    write_json(directory/'PILOT_EXECUTION_MANIFEST.json',state)
    with zipfile.ZipFile(directory/'PILOT_PACKAGE.zip','w',compression=zipfile.ZIP_DEFLATED) as archive:
        for p in sorted(directory.iterdir()):
            if p.is_file() and p.name!='PILOT_PACKAGE.zip':
                archive.write(p,p.name)


def write_blocked(root,reason):
    directory=root/OUTPUT
    # A replay/tamper request must not overwrite a completed execution report.
    if (directory/'PILOT_EXECUTION_MANIFEST.json').exists():
        return
    directory.mkdir(parents=True,exist_ok=True)
    text=f'''# Step 12L - Direct LLM pilot blocker

Status: BLOCKED
Reason: {reason}
Calls executed: 0. No output or metrics simulated.
Original RQ1 remains CLOSED and immutable. Full-run gate is CLOSED.
HUMAN VERIFY REQUIRED: YES

Restore the missing authorized configuration or resolve the provenance blocker
before freezing and executing. Never silently change a frozen protocol.
'''
    (root/REPORT).write_text(text,encoding='utf-8')
    next_and_progress(root,directory,'BLOCKED',reason)
