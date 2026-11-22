"""Freeze the validated fixed-order design, then launch a detached Windows process."""
import datetime,hashlib,json,subprocess,sys
from dataclasses import asdict
from pathlib import Path
from research_audit.reviewer12_ext2_2026_11_13 import runner as x

def main():
    validation=json.loads((x.ROOT/'VALIDATION.json').read_bytes()); choice=validation['chosen_reduction']
    if choice is None: raise RuntimeError('Even both prescribed reductions exceed four hours; no production launch permitted')
    half=choice>=1; drop=choice>=2; items=x.design(half,drop)
    conf=dict(schema='reviewer12-ext2-design-v1',half=half,drop_partial=drop,seed=x.SEED,bootstrap_seed=x.BOOT_SEED,bootstrap_draws=4000,cells=[dict(id=z['id'],part=z['part'],profile=asdict(z['profile']),cell=asdict(z['cell'])) for z in items],estimated_seconds=validation['estimated_seconds'][choice])
    conf['run_id']=hashlib.sha256(x.canonical_bytes(conf)).hexdigest()
    x.save(x.ROOT/'DESIGN.json',conf)
    protocol=f'''# Extension 2 prospective protocol

Frozen after validation, before any production cell. Authorization: OWNER_AUTHORIZATION.md (verbatim brief). Scope is exactly Parts A/B; no manuscript edits, frozen-run amendments, new policies, alpha tuning, ability/deviation changes, CSEAL, hypothesis tests or confirmatory family.

## Runtime decision and resources
Timed new-seed smoke: {validation['smoke_seconds']:.6f} seconds / 2 learners at one checkpoint, budget 10, seven policies. Extrapolation: smoke / 2 x 20 learners x 80 checkpoints x 1.25 overhead per cell. A second conservative floor uses approximately 94 minutes for 90 prior four-policy cells (prior source-freeze/completion timestamps and RUN_EVIDENCE.md), scales by 7/4 policies and 1.25 overhead; this is an estimate, not a measured prior duration transcript. Take the larger estimate.
Full / half B / half B plus exact-only A estimates (hours): {', '.join(f'{s/3600:.6f}' for s in validation['estimated_seconds'])}.
Selected fixed-order reduction: {choice}; half B={half}; drop Part A PARTIAL_HIGH9={drop}. Expected runtime {conf['estimated_seconds']/3600:.6f} hours including conservative margin. If neither prescribed reduction fitted four hours, stop; no other reduction. Free disk bytes before sampling: {validation['free_bytes']}; production requires >=24 GiB free on .. Estimated raw size from old factorial ~3.9 GiB / 90 x selected cells x 7/4 plus overhead, conservatively <24 GiB; no . raw backups (not requested, and outside allowed scope).

## Frozen design
{len(items)} total cells; Part A {sum(z['part']=='A' for z in items)}, Part B {sum(z['part']=='B' for z in items)}. Full exact enumeration and values are DESIGN.json. Each has 80 replications x 20 learners, all seven frozen policies RANDOM, B1, B3, P, G-M, G-R, G-PDS; P alpha .35. Budget 5 or 10. Default eta .09, discrimination 1.2, noise SD .01, h .20. Baseline ability SD .7 and deviation SD .35 unchanged; frozen weak threshold, estimator, missing rule and primary outcome unchanged.
Part A: A0 NONE gamma=0 anchors x budgets; B gamma .25, .5, 1, 1.5, 2.5 x selected graph modes x budgets. Thin gamma_config wrapper supplies gamma_weak and gamma_strong to existing frozen TransitionConfig (the API already exposes them). B_WEAK is the common family tag; both B families share the equation and keyed transition streams; replay verifies endpoints.
Part B: same ten focused templates as prior factorial; h .05/.40 x eta .04/.16 x D .7/1.8 x sigma .005/.02. Selected half-fraction, if applicable, retains sign product +1, defining relation I=h*eta*D*sigma, resolution IV. Aliases: h=eta*D*sigma; eta=h*D*sigma; D=h*eta*sigma; sigma=h*eta*D; h*eta=D*sigma; h*D=eta*sigma; h*sigma=eta*D. Full factorial effects, if selected, are unaliased. For half-fraction, every reported effect must be interpreted with its listed alias, never as an independently identified component.
Simulation master seed 20261116; bootstrap 20261117. Frozen domain-separated keyed Streams; same coordinates across cells/profiles/budgets and policies. NONE/EXACT use E80 keys (g=1..20,r=1..4 flattened); mismatch uses G20 graph draws x 4 nested reps. Decision graph and simulation_v2 read-only. Environment graph transform regenerated on new seed.

## Validation gates
Three unit test groups: gamma wrapper including endpoint equality; full and half profile grids/counts; joint E80/G20 index arithmetic. Required full-cell replay: two original-seed exact cells at gamma .25 and 2.5, all 7 policies, all 80 checkpoints x 20 learners; one full prior factorial CENTER cell at seed 20261114, all 4 archived policies. Require max abs difference <=1e-12, exact missingness matching; VALIDATION.json records numbers and archived file hashes. New-seed smoke is nonproduction validation only and never included in results.

## Prespecified descriptive analysis
Retain all cells, adverse/null/zero/missing results; a failed cell is reported, no redesign. Learner-paired contrasts P-G-M, P-B3, B3-B1, G-M-B1 with joint missing excluded; require empty true-weak set iff primary missing and identical pairing across policies. Available/missing denominators out of 1600, learner-weighted mean and equal-upper-unit means; E80 averages 80 replication means, G20 averages 4 reps then 20 graphs. Preserve per-checkpoint full traces.
Joint paired hierarchical bootstrap replicates the prior procedure: PCG64 seed 20261117; draw E80 indices (4000,80), graph indices (4000,20), nested reps (4000,20,4), in that order using int16; reuse corresponding index plans across all cells, policies, profiles and budgets. Means of replication contrast means; no extra within-learner resampling, exactly as prior procedure. Archive full plans, upper-unit cube and draw cube. Percentile 2.5/97.5 intervals are descriptive, unadjusted and not simultaneous.
Part A CELL_RESULTS.csv reports signs and sizes by gamma, graph, budget, including gamma0 anchors. DESCRIPTIVE_SUMMARY.json brackets adjacent positive gamma levels where B3-B1 or G-M-B1 changes sign (zero is explicitly a sign category); no interpolation or numeric threshold claim. Reports whether P-G-M is negative at every swept positive gamma for each mode/budget. Gamma0 NONE anchors stay separately identified.
Part B PROFILE_RESULTS.csv gives equal-ten-template means/intervals; sign counts use actual selected number of B cells, not 160 when reduced. FACTORIAL_EFFECTS.csv gives all four main effects and h*eta,h*D,h*sigma for P-G-M/P-B3 with joint bootstrap intervals. Main effects use high-minus-low means (weights signs*2/N); two-factor effects use difference-of-differences (weights sign products*4/N), preserving the prior factorial interaction convention. Prior h=.20 factorial sign comparison uses its complete 90-cell table and separately seeded-run caveat; it cannot isolate an h effect across runs.

## Execution, integrity and restart
Only write inside this repo folder and artifacts/SimulationV2/reviewer12-ext2/<run-id>/. Python -B prevents bytecode writes elsewhere. SOURCE_FREEZE.json binds this protocol, every local script, design/authorization/validation, decision graph, all simulation_v2 .py files, requirements, manifest and reference runner/bootstrap/evidence files before production. Verify before launch and each cell; frozen scientific checks and pinned runtime required. No design or source change after first production cell.
Detached Windows subprocess, independent of parent session; run.log captures stdout/stderr. Checkpoints are write-once canonical JSON plus SHA256 receipts. Resume skips only receipt-verified checkpoints on identical design/source binding, never overwrites; incomplete/pending or failed evidence is preserved and stops. CELL_COMPLETE.json contains 80 checkpoint hashes. RUN_COMPLETE.json binds every cell marker after last cell; automatic analysis follows, ending ANALYSIS_COMPLETE.json with artifact hashes. Any exception writes RUN_FAILED.json with traceback. Missing outputs remain missing and must not be described as complete. No git commit. Local validation is not independent cross-machine validation.
'''
    (x.ROOT/'PROTOCOL.md').write_text(protocol,encoding='utf-8')
    paths=list(x.ROOT.glob('*.py'))+[x.ROOT/n for n in ('PROTOCOL.md','DESIGN.json','OWNER_AUTHORIZATION.md','EXT2_EXPERIMENT_BRIEF.md','VALIDATION.json','SMOKE_OUTPUT.json','UNIT_TESTS.log')]+list((x.PROJECT/'simulation_v2').glob('*.py'))+list((x.PROJECT/'simulation_v2').glob('requirements*'))+[x.GRAPH_FILE,x.MANIFEST]
    old=x.PROJECT/'research_audit/reviewer12_robustness_2026_11_12'
    paths += [old/n for n in ('FACTORIAL_EXTENSION_PROTOCOL.md','factorial_extension.py','hierarchical_bootstrap.py','RUN_EVIDENCE.md','SOURCE_FREEZE.json','REPRODUCE_AND_AUDIT.md')]
    x.save(x.ROOT/'SOURCE_FREEZE.json',dict(schema='reviewer12-ext2-source-freeze-v1',created_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),files={str(p.resolve()):x.sha(p) for p in paths}))
    x.freeze_verify()
    run=x.BASE/conf['run_id']; run.mkdir(parents=True,exist_ok=True)
    with (run/'run.log').open('xb') as log:
        process=subprocess.Popen([sys.executable,'-B','-u','-m','research_audit.reviewer12_ext2_2026_11_13.runner'],cwd=x.PROJECT,stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,creationflags=subprocess.DETACHED_PROCESS|subprocess.CREATE_NEW_PROCESS_GROUP)
    now=datetime.datetime.now(datetime.timezone.utc)
    record=dict(pid=process.pid,python=sys.executable,run_id=conf['run_id'],run_path=str(run),launched_utc=now.isoformat(),estimated_completion_utc=(now+datetime.timedelta(seconds=conf['estimated_seconds'])).isoformat(),source_freeze_sha256=x.sha(x.ROOT/'SOURCE_FREEZE.json'),protocol_sha256=x.sha(x.ROOT/'PROTOCOL.md'),cells=len(items),estimated_hours=conf['estimated_seconds']/3600)
    x.save(x.ROOT/'LAUNCH.json',record); print(json.dumps(record,indent=2))
if __name__=='__main__': main()
