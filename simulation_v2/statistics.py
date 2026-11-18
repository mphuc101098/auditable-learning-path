"""Frozen replication/graph-unit estimands; fixture data only at Gate I."""

from __future__ import annotations

import math
import json
from dataclasses import asdict, dataclass
from typing import Iterable, Mapping, Sequence

import numpy as np
from scipy.stats import t as student_t

from .contracts import ContractError, OutcomeRecord, validate_outcome_record
from .rng import RNG_VERSION, Streams


@dataclass(frozen=True)
class Hypothesis:
    id: str
    environment: str
    graph_mode: str
    budget: int
    first: str
    second: str
    unit: str


HYPOTHESES = tuple(
    Hypothesis(f"H{i:02}", env, mode, budget, first, second, unit)
    for i, (env, mode, budget, first, second, unit) in enumerate(
        (
            (env, mode, budget, first, second, unit)
            for env, mode, unit in [
                ("A0", "NONE", "E80"),
                ("B_WEAK", "EXACT", "E80"),
                ("B_STRONG", "EXACT", "E80"),
                ("B_STRONG", "PARTIAL_HIGH9", "G20"),
            ]
            for budget in (5, 10)
            for first, second in (("B3", "B1"), ("P", "B3"))
        ), 1
    )
)

EXPLORATORY_CLASSES = ("X-G-S", "X-P-S", "X-G-M", "X-P-M")


@dataclass(frozen=True)
class Contrast:
    effect: float
    upper_units: tuple[float, ...]
    t_statistic: float
    df: int
    raw_p: float
    ci95: tuple[float, float]
    bonferroni_ci: tuple[float, float]
    bootstrap_plan: "BootstrapPlan"


@dataclass(frozen=True)
class ExploratoryContrast:
    effect: float
    ci95_descriptive: tuple[float, float]
    upper_units: tuple[float, ...]
    bootstrap_plan: "BootstrapPlan"


@dataclass(frozen=True)
class BootstrapDraw:
    upper_indices: tuple[int, ...]
    nested_indices: tuple[tuple[int, ...], ...]


@dataclass(frozen=True)
class BootstrapPlan:
    analysis_seed: int
    implementation_version: str
    upper_unit_ids: tuple[object, ...]
    nested_counts: tuple[int, ...]
    draws: tuple[BootstrapDraw, ...]


def serialize_bootstrap_plan(plan: BootstrapPlan) -> str:
    return json.dumps(asdict(plan), sort_keys=True, separators=(",", ":"), allow_nan=False)


def deserialize_bootstrap_plan(payload: str) -> BootstrapPlan:
    data = json.loads(payload)
    ids = tuple(tuple(item) if isinstance(item, list) else item for item in data["upper_unit_ids"])
    return BootstrapPlan(
        int(data["analysis_seed"]),
        str(data["implementation_version"]),
        ids,
        tuple(int(x) for x in data["nested_counts"]),
        tuple(BootstrapDraw(
            tuple(int(x) for x in draw["upper_indices"]),
            tuple(tuple(int(x) for x in nested) for nested in draw["nested_indices"]),
        ) for draw in data["draws"]),
    )


def pair_rows(
    records: Iterable[OutcomeRecord], first: str, second: str,
) -> dict[tuple[int, int, int], float]:
    grouped: dict[tuple[int, int, int], dict[str, OutcomeRecord]] = {}
    for row in records:
        validate_outcome_record(row)
        key = (row.graph_draw_id, row.replication_id, row.learner_id)
        if row.policy in (first, second):
            if row.policy in grouped.setdefault(key, {}):
                raise ContractError("duplicate policy outcome row")
            grouped[key][row.policy] = row
    if not grouped:
        raise ContractError("no paired rows")
    pairs: dict[tuple[int, int, int], float] = {}
    for key, by_policy in grouped.items():
        if set(by_policy) != {first, second}:
            raise ContractError("missing paired policy row")
        a, b = by_policy[first], by_policy[second]
        if a.cell_id != b.cell_id or a.budget != b.budget or a.graph_draw_id != b.graph_draw_id or a.replication_id != b.replication_id:
            raise ContractError("paired rows have different condition identifiers")
        if a.true_weak_count != b.true_weak_count or a.estimated_weak_count != b.estimated_weak_count or a.actual_actions != b.actual_actions:
            raise ContractError("paired rows have inconsistent weak sets or actions")
        if a.primary is None or b.primary is None:
            if a.primary_reason != "EMPTY_BASELINE_TRUE_WEAK_SET" or b.primary_reason != a.primary_reason:
                raise ContractError("asymmetric missing primary outcome")
            continue
        if not math.isfinite(a.primary) or not math.isfinite(b.primary) or a.actual_actions != b.actual_actions:
            raise ContractError("nonfinite outcome or unequal action count")
        pairs[key] = a.primary - b.primary
    if not pairs:
        raise ContractError("no eligible paired outcomes")
    return pairs


def upper_unit_arrays(pairs: Mapping[tuple[int, int, int], float], unit: str) -> tuple[tuple[tuple[float, ...], ...], ...]:
    """Each upper unit contains replications; each replication contains learners."""
    grouped: dict[object, dict[int, list[float]]] = {}
    for (graph, rep, _learner), value in pairs.items():
        if not math.isfinite(value):
            raise ContractError("nonfinite paired difference")
        upper = (graph, rep) if unit == "E80" else graph
        nested = 0 if unit == "E80" else rep
        grouped.setdefault(upper, {}).setdefault(nested, []).append(value)
    if unit not in ("E80", "G20"):
        raise ContractError("unknown inferential unit")
    result = tuple(
        tuple(tuple(grouped[u][r]) for r in sorted(grouped[u]))
        for u in sorted(grouped)
    )
    if not result:
        raise ContractError("empty inferential units")
    return result


def upper_unit_ids(pairs: Mapping[tuple[int, int, int], float], unit: str) -> tuple[object, ...]:
    if unit == "E80":
        return tuple(sorted({(g, r) for g, r, _ in pairs}))
    if unit == "G20":
        return tuple(sorted({g for g, _, _ in pairs}))
    raise ContractError("unknown inferential unit")


def unit_means(units: Sequence[Sequence[Sequence[float]]]) -> tuple[float, ...]:
    return tuple(
        sum(sum(rep) / len(rep) for rep in upper) / len(upper)
        for upper in units
    )


def holm(raw_p: Mapping[str, float]) -> dict[str, float]:
    if set(raw_p) != {f"H{i:02}" for i in range(1, 17)}:
        raise ContractError("incomplete 16-test confirmatory family")
    if any(not math.isfinite(p) or not 0 <= p <= 1 for p in raw_p.values()):
        raise ContractError("invalid p-value")
    ordered = sorted(raw_p, key=lambda h: (raw_p[h], h))
    adjusted: dict[str, float] = {}
    running = 0.0
    for i, hypothesis in enumerate(ordered):
        running = max(running, (16 - i) * raw_p[hypothesis])
        adjusted[hypothesis] = min(1.0, running)
    return adjusted


def make_bootstrap_plan(
    units: Sequence[Sequence[Sequence[float]]], streams: Streams,
    sample_key: tuple[object, ...], draws: int = 4000,
    ids: tuple[object, ...] | None = None,
) -> BootstrapPlan:
    n = len(units)
    if n < 2 or draws < 1 or any(not upper or any(not rep for rep in upper) for upper in units):
        raise ContractError("insufficient or incomplete upper units")
    ids = tuple(range(n)) if ids is None else ids
    if len(ids) != n or len(set(ids)) != n:
        raise ContractError("bootstrap upper-unit IDs invalid")
    rng = streams.generator("statistical_bootstrap", *sample_key)
    archived = []
    for _ in range(draws):
        selected = tuple(int(x) for x in rng.integers(n, size=n))
        nested = tuple(
            tuple(int(x) for x in rng.integers(len(units[idx]), size=len(units[idx])))
            if len(units[idx]) > 1 else (0,)
            for idx in selected
        )
        archived.append(BootstrapDraw(selected, nested))
    return BootstrapPlan(
        streams.child_seed("statistical_bootstrap", *sample_key),
        RNG_VERSION, ids, tuple(len(upper) for upper in units), tuple(archived),
    )


def replay_bootstrap_ci(
    units: Sequence[Sequence[Sequence[float]]], plan: BootstrapPlan,
) -> tuple[float, float]:
    n = len(units)
    if plan.implementation_version != RNG_VERSION or plan.analysis_seed < 0:
        raise ContractError("bootstrap plan runtime binding differs")
    if n != len(plan.upper_unit_ids) or tuple(len(upper) for upper in units) != plan.nested_counts or not plan.draws:
        raise ContractError("bootstrap plan does not match upper units")
    bootstrap: list[float] = []
    for draw in plan.draws:
        if len(draw.upper_indices) != n or len(draw.nested_indices) != n:
            raise ContractError("incomplete bootstrap draw")
        sampled = []
        for idx, nested in zip(draw.upper_indices, draw.nested_indices):
            if not 0 <= idx < n or len(nested) != len(units[idx]) or any(not 0 <= j < len(units[idx]) for j in nested):
                raise ContractError("invalid nested bootstrap index")
            upper = units[idx]
            sampled.append(sum(sum(upper[j]) / len(upper[j]) for j in nested) / len(nested))
        bootstrap.append(sum(sampled) / n)
    low, high = np.quantile(bootstrap, [.025, .975])
    return float(low), float(high)


def analyze(
    units: Sequence[Sequence[Sequence[float]]], streams: Streams,
    analysis_key: tuple[object, ...], draws: int = 4000,
    plan: BootstrapPlan | None = None, ids: tuple[object, ...] | None = None,
) -> Contrast:
    n = len(units)
    if n < 2 or draws < 1 or any(not upper or any(not rep for rep in upper) for upper in units):
        raise ContractError("insufficient or incomplete upper units")
    ids = tuple(range(n)) if ids is None else ids
    plan = plan or make_bootstrap_plan(units, streams, analysis_key, draws, ids)
    if plan.upper_unit_ids != ids or len(plan.draws) != draws:
        raise ContractError("bootstrap plan upper-unit alignment changed")
    means = unit_means(units)
    effect = float(np.mean(means))
    sd = float(np.std(means, ddof=1))
    se = sd / math.sqrt(n)
    t_stat = effect / se if se else (math.copysign(math.inf, effect) if effect else 0.0)
    p = float(2 * student_t.sf(abs(t_stat), df=n - 1)) if math.isfinite(t_stat) else 0.0
    critical = float(student_t.ppf(1 - .05 / (2 * 16), df=n - 1))
    bonf = (effect - critical * se, effect + critical * se)
    ci = replay_bootstrap_ci(units, plan)
    return Contrast(effect, means, t_stat, n - 1, p, ci, bonf, plan)


def validate_study_units(units: Sequence[Sequence[Sequence[float]]], kind: str) -> None:
    expected_upper = 80 if kind == "E80" else 20 if kind == "G20" else None
    expected_nested = 1 if kind == "E80" else 4
    if expected_upper is None or len(units) != expected_upper:
        raise ContractError("wrong upper-unit count for frozen study")
    if any(len(upper) != expected_nested or any(not 1 <= len(rep) <= 20 for rep in upper) for upper in units):
        raise ContractError("incomplete or empty eligible learner replication")


def validate_condition_rows(rows: Sequence[OutcomeRecord], hypothesis: Hypothesis) -> None:
    """Validate all 20 raw learners before empty-true-weak exclusions."""
    from .policies import POLICIES
    grouped: dict[tuple[int, int, int], dict[str, OutcomeRecord]] = {}
    cell_ids = set()
    for row in rows:
        if row.budget != hypothesis.budget:
            raise ContractError("condition contains another budget")
        cell_ids.add(row.cell_id)
        by_policy = grouped.setdefault((row.graph_draw_id, row.replication_id, row.learner_id), {})
        if row.policy in by_policy:
            raise ContractError("duplicate policy outcome")
        by_policy[row.policy] = row
    if len(cell_ids) != 1:
        raise ContractError("condition mixes cell IDs")
    rep_learners: dict[tuple[int, int], set[int]] = {}
    for (graph, rep, learner), policies in grouped.items():
        if set(policies) != set(POLICIES):
            raise ContractError("incomplete seven-policy vector")
        action_counts = {row.actual_actions for row in policies.values()}
        weak_counts = {row.estimated_weak_count for row in policies.values()}
        true_counts = {row.true_weak_count for row in policies.values()}
        if len(action_counts) != 1 or len(weak_counts) != 1 or len(true_counts) != 1:
            raise ContractError("paired policy data differ")
        if next(iter(action_counts)) != min(hypothesis.budget, next(iter(weak_counts))):
            raise ContractError("unequal or incorrect policy action count")
        rep_learners.setdefault((graph, rep), set()).add(learner)
    if any(len(learners) != 20 for learners in rep_learners.values()):
        raise ContractError("raw replication must retain 20 learners")
    if hypothesis.unit == "E80" and len(rep_learners) != 80:
        raise ContractError("E80 requires 80 raw replications")
    if hypothesis.unit == "G20":
        graphs = {g for g, _ in rep_learners}
        if len(graphs) != 20 or any(sum(g == graph for g, _ in rep_learners) != 4 for graph in graphs):
            raise ContractError("G20 requires 20 graph draws with four replications each")


def frozen_core_cell(hypothesis: Hypothesis) -> tuple[str, tuple[str, str, str, int, None, None, None]]:
    from .experiment import load_manifest
    matches = [
        cell for cell in load_manifest()["cells"]
        if cell["block"] == "core"
        and cell["environment"] == hypothesis.environment
        and cell["graphMode"] == hypothesis.graph_mode
        and cell["budget"] == hypothesis.budget
        and cell["sensitivity"] is None
    ]
    if len(matches) != 1:
        raise ContractError(f"{hypothesis.id}: frozen core cell is not unique")
    factors = ("core", hypothesis.environment, hypothesis.graph_mode, hypothesis.budget, None, None, None)
    return matches[0]["cellId"], factors


def validate_cell_binding(rows: Sequence[OutcomeRecord], hypothesis: Hypothesis) -> None:
    expected_id, expected_factors = frozen_core_cell(hypothesis)
    if not rows:
        raise ContractError(f"{hypothesis.id}: missing cell rows")
    learner_vectors: dict[tuple[int, int, int], dict[str, OutcomeRecord]] = {}
    for row in rows:
        validate_outcome_record(row)
        vector = learner_vectors.setdefault((row.graph_draw_id, row.replication_id, row.learner_id), {})
        if row.policy in vector:
            raise ContractError(f"{hypothesis.id}: duplicate policy outcome")
        vector[row.policy] = row
    for vector in learner_vectors.values():
        if len({(row.true_weak_count, row.estimated_weak_count, row.actual_actions) for row in vector.values()}) != 1:
            raise ContractError(f"{hypothesis.id}: inconsistent learner policy outcomes")
    if any(row.cell_id != expected_id or row.condition_factors != expected_factors or row.budget != hypothesis.budget for row in rows):
        raise ContractError(f"{hypothesis.id}: cell ID or frozen factor mismatch")


def paired_interaction(
    first: Mapping[tuple[int, int, int], float],
    second: Mapping[tuple[int, int, int], float],
) -> dict[tuple[int, int, int], float]:
    if first.keys() != second.keys():
        raise ContractError("interaction conditions are not learner-paired")
    return {key: first[key] - second[key] for key in first}


def difference_of_differences(
    strong_mismatch: Mapping[tuple[int, int, int], float],
    strong_exact: Mapping[tuple[int, int, int], float],
    weak_mismatch: Mapping[tuple[int, int, int], float],
    weak_exact: Mapping[tuple[int, int, int], float],
) -> dict[tuple[int, int, int], float]:
    return paired_interaction(
        paired_interaction(strong_mismatch, strong_exact),
        paired_interaction(weak_mismatch, weak_exact),
    )


def confirmatory_results(
    by_condition: Mapping[tuple[str, str, int], Sequence[OutcomeRecord]],
    streams: Streams, draws: int = 4000, require_study_size: bool = True,
) -> tuple[dict[str, Contrast], dict[str, float]]:
    results = {}
    shared_plans: dict[str, BootstrapPlan] = {}
    paired_keys: set[tuple[int, int, int]] | None = None
    for h in HYPOTHESES:
        rows = by_condition.get((h.environment, h.graph_mode, h.budget))
        if rows is None:
            raise ContractError(f"{h.id} NOT_ESTIMABLE: missing condition")
        validate_cell_binding(rows, h)
        if require_study_size:
            validate_condition_rows(rows, h)
        paired = pair_rows(rows, h.first, h.second)
        if paired_keys is None:
            paired_keys = set(paired)
        elif set(paired) != paired_keys:
            raise ContractError("confirmatory learner identities differ across conditions or budgets")
        units = upper_unit_arrays(paired, h.unit)
        ids = upper_unit_ids(paired, h.unit)
        if require_study_size:
            validate_study_units(units, h.unit)
        if h.unit not in shared_plans:
            shared_plans[h.unit] = make_bootstrap_plan(units, streams, ("paired", h.unit), draws, ids)
        results[h.id] = analyze(units, streams, ("paired", h.unit), draws, shared_plans[h.unit], ids)
    return results, holm({h: result.raw_p for h, result in results.items()})


def exploratory_results(
    by_condition: Mapping[tuple[str, str, int], Sequence[OutcomeRecord]],
    streams: Streams, draws: int = 4000, require_study_size: bool = True,
) -> dict[str, ExploratoryContrast]:
    """Four prespecified classes at each budget, plus two central interactions."""
    result: dict[str, ExploratoryContrast] = {}
    shared_plans: dict[str, BootstrapPlan] = {}
    paired_keys: set[tuple[int, int, int]] | None = None
    for budget in (5, 10):
        for label, first, second in (("G", "B3", "B1"), ("P", "P", "B3")):
            def get(env: str, mode: str) -> dict[tuple[int, int, int], float]:
                nonlocal paired_keys
                key = (env, mode, budget)
                if key not in by_condition:
                    raise ContractError(f"missing exploratory condition: {key}")
                hypothesis = Hypothesis(
                    "EXPLORATORY", env, mode, budget, first, second,
                    "E80" if mode == "EXACT" else "G20",
                )
                validate_cell_binding(by_condition[key], hypothesis)
                if require_study_size:
                    validate_condition_rows(by_condition[key], hypothesis)
                paired = pair_rows(by_condition[key], first, second)
                if paired_keys is None:
                    paired_keys = set(paired)
                elif set(paired) != paired_keys:
                    raise ContractError("exploratory learner identities differ across conditions or budgets")
                return paired

            strong_exact = get("B_STRONG", "EXACT")
            weak_exact = get("B_WEAK", "EXACT")
            strong_high = get("B_STRONG", "PARTIAL_HIGH9")
            weak_high = get("B_WEAK", "PARTIAL_HIGH9")
            groups = (
                (f"X-{label}-S-b{budget}", paired_interaction(strong_exact, weak_exact), "E80"),
                (f"X-{label}-M-b{budget}", paired_interaction(strong_high, strong_exact), "G20"),
                (f"I-{label}-b{budget}", difference_of_differences(strong_high, strong_exact, weak_high, weak_exact), "G20"),
            )
            for name, values, unit in groups:
                units = upper_unit_arrays(values, unit)
                ids = upper_unit_ids(values, unit)
                if unit not in shared_plans:
                    shared_plans[unit] = make_bootstrap_plan(units, streams, ("paired", unit), draws, ids)
                summary = analyze(units, streams, ("paired", unit), draws, shared_plans[unit], ids)
                result[name] = ExploratoryContrast(
                    summary.effect, summary.ci95, summary.upper_units, summary.bootstrap_plan
                )
    return result
