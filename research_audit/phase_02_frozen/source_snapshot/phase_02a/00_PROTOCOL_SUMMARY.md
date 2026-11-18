# Simulation V2 robustness protocol: review candidate

Status: `DESIGN_ONLY / NOT_EXECUTED / NOT_FROZEN`. No Simulation V2 learner, result, or API call has been produced. Independent methodological review and explicit human approval are required before implementation or execution.

## Claim boundary

RQ1 supports next-response prediction; RQ2 establishes reproducible structural path behavior on controlled synthetic profiles. Simulation V2 asks how ordering policies behave under *artificial* learner dynamics, including dynamics unfavorable to graph-aware policies. It cannot establish real-student learning effectiveness, validate the Web Development graph, or show that Priority is pedagogically optimal.

## Source and V1 delta

Read `research_audit/phase_01/00`-`11` and `phase_01b/00`-`06`, especially the discrepancy register. V1 is preserved at `final_research/supervisor_requirements_2026-09-30/simulation_v1/` and implemented by `scripts/run_simulated_learning_gain.py` in the same parent. V1 used 27 dependency/rate/noise scenarios, three budgets, 20 replications with 200 learners each, four policies, fixed BKT estimates, and a latent transition using the *same* graph as the decision policies. It had no zero-dependency arm or graph mismatch; it stored aggregate cells but not learner outcomes, and its normal CIs treated within-replication learner rows as independent. Phase 01B checked V1 hashes, cell arithmetic, and CI arithmetic without rerunning it. These V1 findings are historical evidence, not V2 results.

V2 adds a zero-dependency negative control; two prerequisite-dependent settings plus a structurally different transfer family; distinct decision/environment graphs with prespecified mismatch; three ablations; paired learner-level archives; replication-cluster uncertainty; and pre-execution code/config/input hashes. No tuning to make P win is allowed.

## Fixed design candidate

Decision graph: immutable source bytes SHA-256 `baa46bb6dd54ac09a28dd5ea82d4745da86167a8433969bcc6d53b3a371b7769` (28 concepts; 29 hard and 5 supports edges). Environment settings: A0, B-weak, B-strong, C-transfer. Seven policies: RANDOM, B1, B3, P, G-M, G-R, G-PDS. Budgets: five or ten distinct study actions per learner, capped by the estimated-weak-set size. Core: 38 condition cells. One-factor sensitivity: 60 additional cells. Total: 98 cells, 40 independent replications, 30 learners/replication. Counts are **planned workload, NOT_EXECUTED**, not observed results. See `09_COMPUTATIONAL_BUDGET.md`.

The primary outcome is mean change in *true latent* mastery over the baseline true-weak set. The base state, responses, estimated state, policy and post-state remain separate. All policies see the same estimated state and budget, never latent truth. The same base learner and environment are paired across policies; statistical uncertainty clusters at the replication level.

## Approval gate

This candidate is ready for independent methodological review, **not** execution. Reviewer must resolve `13_OPEN_DECISIONS.md`, approve exact parameterization, transformations, contrasts, compute/storage budget, and frozen artifact hashes. A later explicit authorization must name Simulation V2 execution. All prospective results here are `NOT_EXECUTED`.
