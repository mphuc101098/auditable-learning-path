from __future__ import annotations
from dataclasses import dataclass, asdict
from simulation_v2.contracts import ContractError, OutcomeRecord, PolicyView, validate_outcome_record
from simulation_v2.estimation import estimate, estimated_weak
from simulation_v2.graph import DecisionGraph, EnvironmentGraph
from simulation_v2.learner import draw_baseline, draw_observations
from simulation_v2.outcomes import evaluate, path_diagnostics
from simulation_v2.policies import POLICIES as FROZEN_POLICIES, full_path, prefix
from .privileged import oracle_path, gm_true
POLICIES=FROZEN_POLICIES+("ORACLE-PLAN","ORACLE-GREEDY","GM-TRUE")
from simulation_v2.rng import Streams
from simulation_v2.transition import TransitionConfig, event_disturbances, transition
@dataclass(frozen=True)
class Profile:
    profile_id: str
    eta: float = .09
    discrimination: float = 1.2
    noise_sd: float = .01
    h: float = .20
    gamma: float | None = None
@dataclass(frozen=True)
class Cell:
    source_id: str
    environment: str
    graph_mode: str
    budget: int

def gamma_config(profile, cell):
    # Frozen TransitionConfig already exposes both exponents: thin configuration wrapper.
    if profile.gamma is not None and (profile.gamma < 0 or cell.environment not in ('A0','B_WEAK','B_STRONG')):
        raise ContractError('invalid exponent wrapper')
    return TransitionConfig(eta=profile.eta, noise_sd=profile.noise_sd,
        gamma_weak=.25 if profile.gamma is None else profile.gamma,
        gamma_strong=2.5 if profile.gamma is None else profile.gamma)

def produce_checkpoint(profile: Profile, cell: Cell, graph: int, rep: int,
                       decision: DecisionGraph, environment: EnvironmentGraph | None,
                       streams: Streams, *, learners: int = 20, privileged: bool = True) -> dict[str, object]:
    """Generate a full checkpoint; tests may inject a tiny explicit learner count."""
    if not 1 <= graph <= 20 or not 1 <= rep <= 4:
        raise ContractError("checkpoint factors or coordinates differ")
    if ((cell.graph_mode == "NONE") != (environment is None)
            or environment is not None and environment.nodes != decision.nodes
            or cell.graph_mode == "EXACT" and environment is not None
            and environment.edges != decision.edges):
        raise ContractError("environment Graph mismatch")
    if not 1 <= learners <= 20:
        raise ContractError("invalid injected learner count")
    config = gamma_config(profile, cell)
    traces = []
    for learner_id in range(1, learners + 1):
        baseline = draw_baseline(decision.nodes, streams, graph, rep, learner_id, profile.h)
        observations = draw_observations(baseline.latent, streams, graph, rep,
                                         learner_id, profile.discrimination)
        mastery = estimate(observations)
        weak = estimated_weak(mastery)
        view = PolicyView(mastery, weak, decision)
        outcomes = {}
        for name in (POLICIES if privileged else FROZEN_POLICIES):
            if name.startswith("ORACLE"):
                path = oracle_path(baseline.latent, environment, baseline.parameters, cell.environment, config, cell.budget, 16 if name=="ORACLE-PLAN" else 1)
            elif name=="GM-TRUE":
                path = gm_true(baseline.latent, environment)
            else:
                path = full_path(name, view, streams, (graph, rep, learner_id))
            if name in FROZEN_POLICIES and name not in ("B1", "RANDOM"):
                diag = path_diagnostics(path, decision)
                if diag.direct_violations or diag.transitive_violations:
                    raise ContractError("Graph-aware path has prerequisite violation")
            actions = prefix(path, cell.budget)
            state = baseline.latent
            steps = []
            for step, studied in enumerate(actions.concepts):
                disturbance = event_disturbances(streams, graph, rep, learner_id,
                                                  step, studied, environment,
                                                  cell.environment, config.noise_sd)
                state = transition(state, studied, environment, baseline.parameters,
                                   cell.environment, disturbance, config)
                steps.append({"studied": studied, "disturbance": disturbance,
                              "state": dict(state.values)})
            outcome = evaluate(baseline.latent, state, actions)
            record = OutcomeRecord(cell.source_id, graph, rep, learner_id, name,
                                   cell.budget, outcome.primary, outcome.primary_reason,
                                   outcome.actual_actions, outcome.true_weak_count,
                                   len(weak.concepts) if name in FROZEN_POLICIES else len(path.concepts))
            validate_outcome_record(record)
            outcomes[name] = {"path": list(path.concepts),
                              "actions": list(actions.concepts), "record": asdict(record),
                              "steps": steps, "final_state": dict(state.values)}
        reasons = {value["record"]["primary_reason"] for value in outcomes.values()}
        if len(reasons) != 1:
            raise ContractError("asymmetric paired primary missingness")
        traces.append({"learner_id": learner_id,
                       "baseline": dict(baseline.latent.values),
                       "parameters": {"learner_rate": baseline.parameters.learner_rate,
                                      "concept_learnability": dict(baseline.parameters.concept_learnability)},
                       "observations": {k: list(v) for k, v in observations.values.items()},
                       "mastery": dict(mastery.values), "estimated_weak": sorted(weak.concepts),
                       "policies": outcomes})
    return {"schema": "pds-extension-checkpoint-v1", "experiment": "reviewer12-factorial-v1",
            "profile": asdict(profile), "cell_id": cell.source_id,
            "environment": cell.environment, "graph_mode": cell.graph_mode,
            "budget": cell.budget, "graph_draw_id": graph, "replication_id": rep,
            "decision_graph_sha256": decision.hash(),
            "environment_graph_sha256": environment.hash() if environment else None,
            "master_seed": streams.master_seed, "traces": traces}

