"""Offline-only Step12N tables, claim boundaries and manuscript package.

Reads immutable predictions/statistics. No provider imports, fitting, inference,
or bootstrap resampling. The socket guard blocks accidental network access.
"""
from __future__ import annotations

import csv
import hashlib
import json
import math
import socket
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from research_plan.final_experiments.rq1_methods import binary_metrics, holm_adjust

ROOT = Path(__file__).resolve().parents[2]
C = ROOT / 'final_research/rq1_llm_baseline/heldout_balanced_5000'
E = ROOT / 'final_research/rq1_llm_baseline/gemini_transport_recovery'
OUT = ROOT / 'final_research/rq1_llm_baseline/paper_ready_step12n'
REQUEST = Path('artifacts/local')
METRICS = ['auc', 'log_loss', 'brier', 'rmse', 'accuracy']
LABELS = dict(auc='AUC', log_loss='LogLoss', brier='Brier', rmse='RMSE', accuracy='Accuracy')
SUBSET_SHA = 'b7519e382cd29f453fd23d66414d053d9ba5c663b8f19e8140b8daf6a707d1fa'
FAIRNESS = ('Both methods operate on the same observable pre-target interaction stream, '
    'but use it according to their model semantics. Frozen BKT updates its target-skill '
    'state according to the existing RQ1 protocol, whereas Direct LLM receives the '
    'allowed prior multi-skill interaction sequence.')
ESTIMAND = ('The direct-LLM held-out analysis applies to the 604 held-out learners with '
    'at least one target satisfying the frozen Direct-LLM eligibility rule. Twenty-one '
    'held-out learners had no eligible target because their available TEST targets '
    'had no prior interaction history. Not all 625 held-out learners received LLM inference.')
P_NOTE = '''The frozen implementation centers each finite bootstrap difference D_b
at the observed difference d and computes
min(1, 2 * min(mean(D_b-d <= -abs(d)), mean(D_b-d >= abs(d)))).
Each metric has B_f=1,000 finite replicates. Thus the smallest positive raw
empirical value is 2/B_f=0.002. A stored zero means no exceedances in at least
one of these centered tails; it is not evidence of literally zero probability.
We display such values as <0.002* (below the empirical reporting resolution).
The conservative five-test Holm reporting bound is <0.010*, applying the
maximum multiplier 5 to that resolution. These are finite-grid reporting
bounds, not confidence bounds on a true p-value or newly estimated p-values.
No plus-one estimator, new bootstrap samples or statistical method was introduced.
The preferred generic p<0.001 notation is NOT justified by this implementation.
The numeric CSV source columns retain the frozen empirical zeros for audit;
only the reported-p columns are intended for manuscript use.
Holm was recalculated from source p-values for consistency checking only.
Primary intervals are unadjusted percentile 95% intervals; the primary p-value
family covers exactly five metrics. Gemini has no Holm correction and all its
inferences remain supplementary/post-hoc, not a new confirmatory family.
'''


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def read_json(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def write(name, text):
    (OUT / name).write_text(text.rstrip() + '\n', encoding='utf-8')


def write_json(name, data):
    write(name, json.dumps(data, indent=2, ensure_ascii=True, allow_nan=False))


def write_csv(name, rows):
    with (OUT / name).open('w', encoding='utf-8', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def p_display(p, finite, family=1):
    if not math.isfinite(p) or not 0 <= p <= 1 or finite < 1 or family < 1:
        raise ValueError('Invalid p-value or finite resolution')
    return f'<{min(1, 2 * family / finite):.3f}*' if p == 0 else f'{p:.3f}'


def p_fields(raw, adjusted, finite, *, primary):
    return dict(raw_p_source=raw, raw_p_reported=p_display(raw, finite),
        holm_p_source=adjusted if primary else None,
        holm_p_reported=p_display(adjusted, finite, family=5) if primary else 'Not applied')


def oriented(metric, llm, bkt):
    if metric in ('auc', 'accuracy'):
        return llm - bkt
    if metric in ('log_loss', 'brier', 'rmse'):
        return bkt - llm
    raise ValueError('Unknown metric')


def verify_hash_map(directory, values):
    for name, expected in values.items():
        require(sha(directory / name) == expected, 'Immutable source hash mismatch: ' + name)
    return len(values)


def source_snapshot():
    directories = [C, E, ROOT / 'final_research/rq1', ROOT / 'research_protocol',
        ROOT / 'final_research/rq1_llm_baseline/heldout_subset_5000']
    result = {}
    for directory in directories:
        if directory.exists():
            for path in sorted(directory.rglob('*')):
                if path.is_file():
                    result[path.relative_to(ROOT).as_posix()] = sha(path)
    for name in ('rq1_methods.py', 'rq1_llm_heldout_balanced.py',
                 'rq1_gemini_transport_recovery.py', 'rq1_gemini_recovery_completion.py',
                 'rq1_llm_output_normalization_v2.py'):
        path = ROOT / 'research_plan/final_experiments' / name
        result[path.relative_to(ROOT).as_posix()] = sha(path)
    return result


def predictive_rows():
    rows = []
    cp = pd.read_csv(C / 'claude-sonnet-4-6_predictions.csv')
    gp = pd.read_csv(C / 'gemini-3.7-flash_predictions.csv')
    ep = pd.read_csv(E / 'GEMINI_EVENTUAL_AVAILABLE_PREDICTIONS_FINAL.csv')
    for frame in (cp, gp, ep):
        require(len(frame) == frame.case_id.nunique() == 5000, 'Prediction membership invalid')
    require(set(cp.case_id) == set(gp.case_id) == set(ep.case_id), 'Case sets differ')
    # Recompute point metrics only; frozen bootstrap values are read, not resampled.
    frames = {'CLAUDE': cp[cp.category.eq('VALID_PROBABILITY')].copy(),
        'GEMINI': gp.drop(columns='probability_correct').merge(
            ep[['case_id', 'probability']].rename(columns={'probability': 'probability_correct'}),
            on='case_id', validate='one_to_one').dropna(subset=['probability_correct'])}
    for key, primary, source, prefix, n in [('CLAUDE', True, C, 'BKT_CLAUDE', 4990),
            ('GEMINI', False, E, 'BKT_GEMINI_RECOVERY', 4630)]:
        suffix = '' if primary else '_FINAL'
        metric_name = f'{prefix}_PAIRED_RESULTS{suffix}.csv'
        boot_name = f'{prefix}_BOOTSTRAP_RESULTS{suffix}.csv'
        metrics = pd.read_csv(source / metric_name).set_index('metric')
        boots = pd.read_csv(source / boot_name).set_index('metric')
        require(set(metrics.index) == set(boots.index) == set(METRICS), 'Metric set mismatch')
        frame = frames[key]
        require(len(frame) == n and frame.local_learner_id.nunique() == 604, 'Paired scope mismatch')
        actual = frame.actual.to_numpy(float)
        point_bkt = binary_metrics(actual, frame.frozen_bkt_probability.to_numpy(float))
        point_llm = binary_metrics(actual, frame.probability_correct.to_numpy(float))
        adjusted = holm_adjust(boots.raw_p.to_dict()) if primary else {}
        for metric in METRICS:
            m, b = metrics.loc[metric], boots.loc[metric]
            require(int(m.paired_n) == n and int(m.paired_learners) == 604, 'Table denominator differs')
            require(int(b.replicates) == int(b.finite_replicates) == 1000 and int(b.seed) == 20260818,
                    'Bootstrap contract differs')
            require(b.resampling_unit == 'learner' and int(b.holm_family_size) == (5 if primary else 0),
                    'Family/unit differs')
            require(math.isclose(float(m.bkt), point_bkt[metric], abs_tol=1e-12) and
                    math.isclose(float(m.llm), point_llm[metric], abs_tol=1e-12), 'Point metric differs')
            difference = oriented(metric, float(m.llm), float(m.bkt))
            require(math.isclose(difference, float(m.difference), abs_tol=1e-12) and
                    math.isclose(difference, float(b.difference), abs_tol=1e-12), 'Difference differs')
            require(float(b.ci_low) <= float(b.ci_high), 'Interval reversed')
            if primary:
                require(math.isclose(float(b.holm_adjusted_p), adjusted[metric], abs_tol=1e-12), 'Holm differs')
            else:
                require(pd.isna(b.holm_adjusted_p), 'Supplementary Holm must be absent')
            interpretation = ('Lower loss for BKT; primary evidence' if primary and metric in
                ('log_loss', 'brier', 'rmse') else 'No detected difference; not proof of equivalence')
            if not primary and metric == 'auc':
                interpretation = 'Higher Gemini AUC; supplementary only'
            rows.append(dict(panel='A' if primary else 'B', analysis_status='PRIMARY' if primary else
                'SUPPLEMENTARY_POST_HOC_RECOVERY', model=m.model, metric=metric, paired_n=n,
                paired_learners=604, bkt=float(m.bkt), llm=float(m.llm), paired_difference=difference,
                difference_direction='positive_favors_direct_llm', ci_low=float(b.ci_low), ci_high=float(b.ci_high),
                **p_fields(float(b.raw_p), float(b.holm_adjusted_p) if primary else None, int(b.finite_replicates), primary=primary),
                bootstrap_finite_replicates=1000, bootstrap_seed=20260818,
                interpretation=interpretation, metric_source=(source / metric_name).relative_to(ROOT).as_posix(),
                bootstrap_source=(source / boot_name).relative_to(ROOT).as_posix()))
    return rows


def usage_summary(frame):
    require(frame.case_id.is_unique, 'Duplicate usage case')
    latency = pd.to_numeric(frame.latency_ms, errors='raise')
    require(latency.notna().all() and latency.ge(0).all(), 'Latency missing/invalid')
    tokens = {}
    for field in ('input_tokens', 'output_tokens', 'total_tokens'):
        values = pd.to_numeric(frame[field], errors='raise')
        observed = values.dropna()
        require(observed.ge(0).all() and (observed % 1).eq(0).all(), 'Token count invalid')
        tokens[field] = dict(known_records=int(values.notna().sum()), missing_records=int(values.isna().sum()),
                            known_subtotal=int(values.sum()))
    return dict(cases=len(frame), latency_median_ms=float(latency.median()),
        latency_mean_ms=float(latency.mean()), latency_p95_ms=float(latency.quantile(.95)),
        latency_min_ms=float(latency.min()), latency_max_ms=float(latency.max()), tokens=tokens)


def operational_rows(cmanifest, emanifest):
    c_usage = pd.read_csv(C / 'claude-sonnet-4-6_usage.csv')
    g_usage = pd.read_csv(C / 'gemini-3.7-flash_usage.csv')
    d_usage = pd.read_csv(E / 'gemini_recovery_usage.csv')
    e_usage = pd.read_csv(E / 'gemini_recovery_continuation_usage.csv')
    recovery = pd.concat([d_usage, e_usage], ignore_index=True)
    summaries = {name: usage_summary(frame) for name, frame in
        [('claude_first_shot', c_usage), ('gemini_first_shot', g_usage), ('gemini_recovery', recovery)]}
    require(len(c_usage) == len(g_usage) == 5000 and len(recovery) == 2136, 'Usage counts differ')
    failures = dict(Counter(recovery.loc[~recovery.category.eq('VALID_PROBABILITY'), 'category']))
    require(sum(failures.values()) == 70 and recovery.category.eq('VALID_PROBABILITY').sum() == 2066,
            'Recovery category totals differ')
    rows = []
    for phase, model, status, first, recovery_valid, eventual, usage, stage_attempts in [
        ('First-shot', 'claude-sonnet-4-6', 'PRIMARY', 4990, 0, 4990, c_usage, 5000),
        ('First-shot', 'gemini-3.7-flash', 'SUPPLEMENTARY_ORIGINAL', 2564, 0, 2564, g_usage, 5000),
        ('Post-hoc recovery', 'gemini-3.7-flash', 'SUPPLEMENTARY_POST_HOC_RECOVERY', 2564, 2066, 4630, recovery, 2136)]:
        summary = usage_summary(usage)
        original = cmanifest['operational'][model]
        if phase == 'First-shot':
            for field in ('latency_median_ms', 'latency_mean_ms', 'latency_p95_ms'):
                require(math.isclose(summary[field], original[field], abs_tol=1e-8), 'Latency summary differs')
            require(int(usage.category.eq('VALID_PROBABILITY').sum()) == first, 'First-shot count differs')
        categories = dict(Counter(usage.loc[~usage.category.eq('VALID_PROBABILITY'), 'category']))
        rows.append(dict(model=model, analysis_status=status, execution_phase=phase,
            frozen_attempted_cases=5000, phase_dispatches=stage_attempts, first_shot_valid=first,
            first_shot_reliability=first / 5000, recovery_valid=recovery_valid,
            eventual_valid=eventual, eventual_coverage=eventual / 5000,
            failure_categories=json.dumps(categories, sort_keys=True),
            latency_summary=f"phase median {summary['latency_median_ms']/1000:.3f}s; mean {summary['latency_mean_ms']/1000:.3f}s; p95 {summary['latency_p95_ms']/1000:.3f}s (all attempts)",
            token_metadata_availability='; '.join(f"{k}: {v['known_records']}/{len(usage)} observed; known subtotal {v['known_subtotal']}" for k, v in summary['tokens'].items()),
            cost_availability='NOT_COMPUTED: incomplete billing metadata and no verified tariff',
            missing_scope='10 first-shot failures' if model.startswith('claude') else
                '2436 first-shot failures' if phase == 'First-shot' else '370 missing: 300 uncertain HTTP403 excluded + 70 terminal recovery failures'))
    require(emanifest['final_eventual_valid'] == 4630 and emanifest['continuation_unopened'] == 0,
            'Recovery not complete')
    return rows, summaries


def render_predictive(rows):
    text = '# Paired Predictive Results\n\nTwo distinct comparisons, not a model leaderboard.\n\n'
    for panel, name, status, n in [('A', 'Claude Sonnet 4.6', 'Primary', 4990),
                                  ('B', 'Gemini 3.7 Flash', 'Supplementary / post-hoc transport recovery', 4630)]:
        text += f'## Panel {panel}: {status}\n\nBKT vs {name}; {n:,} paired rows / 604 learners.\n\n'
        if panel == 'B':
            text += 'Eventual coverage 92.60%; immutable first-shot reliability 51.28%.\n\n'
        text += '| Metric | BKT | Direct LLM | Paired difference | 95% CI | Raw p | '+('Holm-adjusted p | Interpretation' if panel == 'A' else 'Analysis status')+' |\n'
        text += '|---|---:|---:|---:|---|---|'+('---|---|' if panel == 'A' else '---|')+'\n'
        for r in [r for r in rows if r['panel'] == panel]:
            end = f"{r['holm_p_reported']} | {r['interpretation']}" if panel == 'A' else 'Supplementary / post-hoc'
            text += f"| {LABELS[r['metric']]} | {r['bkt']:.6f} | {r['llm']:.6f} | {r['paired_difference']:+.6f} | [{r['ci_low']:+.6f}, {r['ci_high']:+.6f}] | {r['raw_p_reported']} | {end} |\n"
        text += '\n'
    return text + '## Reading the Differences\n\nPositive favors the direct LLM: LLM minus BKT for AUC/Accuracy, BKT minus LLM for loss metrics. BKT denominators differ between panels; do not rank Claude against Gemini across panels.\n\n## Statistical Footnote\n\n' + P_NOTE + '\nSources and unrounded values are retained in the companion CSV.\n'


def render_operational(rows):
    text = '# Operational Results\n\nUnder the frozen gateway execution. Phase rows are not separate model leaderboard entries.\n\n'
    text += '| Model / phase | Analysis status | Frozen attempted cases | First-shot valid | First-shot reliability | Recovery valid | Eventual valid | Eventual coverage | Failure categories | Latency summary | Token metadata | Cost availability |\n'
    text += '|---|---|---:|---:|---:|---:|---:|---:|---|---|---|---|\n'
    for r in rows:
        text += f"| {r['model']} / {r['execution_phase']} | {r['analysis_status']} | {r['frozen_attempted_cases']} | {r['first_shot_valid']} | {100*r['first_shot_reliability']:.2f}% | {r['recovery_valid']} | {r['eventual_valid']} | {100*r['eventual_coverage']:.2f}% | {r['failure_categories']} | {r['latency_summary']} | {r['token_metadata_availability']} | {r['cost_availability']} |\n"
    return text + '''
The recovery phase contains 2,136 extra authorized one-time dispatches, not
5,000 new cases; it adds to the same frozen 5,000-case universe. Gemini has
7,136 total first-shot-plus-recovery dispatches, but only 5,000 distinct targets.
The 70 failed recoveries overlap first-shot failures and must not be added as
new distinct missing targets. Final missingness is 370 = 300 uncertain HTTP403
excluded + 70 failed recoveries. Claude has no recovery phase.

Latency describes each phase's attempts, including fast errors, not comparable
successful-response latency or end-to-end learner waiting time. Lower observed
first-shot latency under many gateway errors does not establish faster inference.

Token completeness is derived from the immutable per-case usage files. The older
operational report labeled aggregate tokens NOT_AVAILABLE; populated per-case
values are retained here as partial known subtotals, not fabricated complete totals.
No billing/cost estimate is inferred. Detailed numeric summaries and source SHA
are in NUMERICAL_CONSISTENCY_AUDIT.json and SOURCE_SHA256.json.

Provider-reported model metadata is not independent upstream identity proof.
Do not attribute all Gemini failures to the upstream model or assume missing at random.
'''


def figure(rows):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(5, 2, figsize=(13.5, 10), layout='constrained')
    colors = {'A': '#824921', 'B': '#19756b'}
    for i, metric in enumerate(METRICS):
        pair = [r for r in rows if r['metric'] == metric]
        lo = min(0, *(r['ci_low'] for r in pair)); hi = max(0, *(r['ci_high'] for r in pair))
        pad = (hi-lo)*.13
        for j, panel in enumerate(('A', 'B')):
            r = next(r for r in pair if r['panel'] == panel); ax = axes[i, j]
            ax.axvline(0, color='#777777', linewidth=1, linestyle='--')
            ax.errorbar([r['paired_difference']], [0],
                xerr=[[r['paired_difference']-r['ci_low']], [r['ci_high']-r['paired_difference']]],
                fmt='o' if panel == 'A' else 's', color=colors[panel], capsize=5, linewidth=2, markersize=6)
            ax.set_xlim(lo-pad, hi+pad); ax.set_ylim(-.8,.8); ax.set_yticks([])
            ax.set_title(f"{LABELS[metric]}: {r['paired_difference']:+.4f}  [{r['ci_low']:+.4f}, {r['ci_high']:+.4f}]", fontsize=10, loc='left')
            for side in ('left','right','top'): ax.spines[side].set_visible(False)
            ax.tick_params(axis='x', labelsize=9)
            ax.grid(axis='x', alpha=.12)
            if i == 4: ax.set_xlabel('Paired difference (positive favors direct LLM)', fontsize=10)
    fig.suptitle('Paired metric differences and percentile 95% intervals\n'
        'A: Primary Claude | N=4,990               B: Supplementary recovered Gemini | N=4,630\n'
        '604 learners per panel; 1,000 learner bootstrap replicates', fontsize=13)
    fig.supxlabel('Panels use different valid rows. No cross-model ranking. Each metric row uses its own x-scale.\n'
        'Gemini is post-hoc with transport-related selection; plotted intervals are not multiplicity-adjusted.', fontsize=9)
    fig.savefig(OUT / 'RQ1_LLM_PAIRED_METRIC_DIFFERENCES.png', dpi=180, facecolor='white')
    plt.close(fig)


def main():
    def deny_network(*args, **kwargs):
        raise RuntimeError('STEP12N_NETWORK_FORBIDDEN')
    socket.socket.connect = deny_network
    socket.socket.connect_ex = deny_network
    socket.create_connection = deny_network
    OUT.mkdir(parents=True, exist_ok=True)
    require(not (OUT / 'RQ1_LLM_CLOSURE.md').exists(), 'Closure already exists; do not overwrite')
    before = source_snapshot()
    write_json('SOURCE_SHA256.json', before)
    print('Offline source verification started', flush=True)
    checked_c = verify_hash_map(C, read_json(E / 'ORIGINAL_SOURCE_SHA256.json'))
    cm = read_json(C / 'HELDOUT_EXECUTION_MANIFEST.json')
    em = read_json(E / 'GEMINI_RECOVERY_EXECUTION_MANIFEST_FINAL.json')
    require(cm['subset_sha256'] == SUBSET_SHA and cm['represented_learners'] == 604 and
            cm['zero_eligible_learners'] == 21, 'Frozen scope differs')
    require(em['status'] == 'COMPLETE_SUPPLEMENTARY_POST_HOC' and em['is_final_result'], 'E not final')
    checked_e = verify_hash_map(E, em['artifact_sha256'])
    predictions = predictive_rows()
    operations, usage = operational_rows(cm, em)
    write_csv('RQ1_LLM_FINAL_PREDICTIVE_TABLE.csv', predictions)
    write_csv('RQ1_LLM_FINAL_OPERATIONAL_TABLE.csv', operations)
    write('RQ1_LLM_FINAL_PREDICTIVE_TABLE.md', render_predictive(predictions))
    write('RQ1_LLM_FINAL_OPERATIONAL_TABLE.md', render_operational(operations))
    write('STATISTICAL_REPORTING_NOTES.md', '# Statistical Reporting Notes\n\n'+P_NOTE)
    # Manuscript prose is separately versioned and contains no executable instructions.
    templates = Path(__file__).with_name('rq1_llm_paper_text')
    for path in sorted(templates.glob('*.md')):
        write(path.name, path.read_text(encoding='utf-8').replace('{{ESTIMAND}}', ESTIMAND).replace('{{FAIRNESS}}', FAIRNESS))
    figure(predictions)
    after = source_snapshot()
    require(before == after, 'Source mutation during offline closure')
    audit = dict(status='PASS', verified_at=datetime.now(timezone.utc).isoformat(),
        source_c_verified_hashes=checked_c, source_e_verified_artifacts=checked_e,
        source_snapshot_files=len(before), all_sources_unchanged=True, request_sha256=sha(REQUEST),
        point_metrics_recomputed='PASS_from_same_saved_predictions',
        bootstrap_rerun=False, intervals_copied_from_frozen_sources=True,
        primary_holm_recalculated='PASS', p_reporting_resolution_raw=.002,
        p_reporting_resolution_holm_conservative=.010, primary_paired_n=4990,
        supplementary_paired_n=4630, represented_learners=604, zero_eligible_learners=21,
        new_llm_calls=0, socket_network_guard=True, operational_usage=usage,
        caveat='Older operational aggregate token fields say NOT_AVAILABLE; per-case usage provides partial evidence.',
        human_verify_required=True)
    write_json('NUMERICAL_CONSISTENCY_AUDIT.json', audit)
    require(len(predictions) == 10 and len(operations) == 3, 'Output shape mismatch')
    write('RQ1_LLM_CLOSURE.md', '# RQ1 Direct-LLM Closure\n\n'
        'Status: CLOSED. Held-out LLM inference: CLOSED. Original RQ1: CLOSED_IMMUTABLE, unchanged.\n\n'
        'Claude primary is final (4,990 pairs). Gemini supplementary recovery is final (4,630 pairs). '
        'Both represent 604 learners; 21 held-out learners had no eligible target. '
        'GPT/DeepSeek are validation-only operational evidence, not held-out test arms.\n\n'
        'No new inference occurred. No prompt/parser/model change, new subset, fitting, or bootstrap rerun. '
        'Source hashes verified before and after offline authoring. Paper display changes do not overwrite '
        'source statistics. The claim matrix freezes supported, unsupported and untested claims.\n\n'
        'Further inference, including context compression, needs a separate explicit approved protocol. '
        'Step13 is a draft only. HUMAN VERIFY REQUIRED: YES.\n')
    write_json('STEP12N_OUTPUT_MANIFEST.json', dict(status='CLOSED_HUMAN_VERIFY_REQUIRED',
        request_sha256=sha(REQUEST), generator_sha256=sha(Path(__file__)), new_llm_calls=0,
        artifacts={p.name:sha(p) for p in sorted(OUT.iterdir()) if p.is_file() and p.name != 'STEP12N_OUTPUT_MANIFEST.json'},
        source_snapshot_sha256=sha(OUT/'SOURCE_SHA256.json')))
    print(json.dumps({k:v for k,v in audit.items() if k != 'operational_usage'}, indent=2), flush=True)


if __name__ == '__main__':
    main()
