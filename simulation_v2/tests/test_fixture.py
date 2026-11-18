"""Hand-constructed toy fixtures only: never draw frozen study cohorts."""

from __future__ import annotations

import math
import json
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from simulation_v2.archive import ArchiveError, verify_hash, write_fixture_atomic
from simulation_v2.contracts import (
    ContractError, EstimatedMastery, EstimatedWeakSet, ExecutedPrefix, LatentState,
    LearnerParameters, ObservedResponses, OutcomeRecord, PolicyView,
)
from simulation_v2.estimation import bkt_trace, estimate, estimated_weak
from simulation_v2.experiment import FROZEN_ROOT, build_schedule, evaluate_toy_fixture, execute_study, load_manifest, validate_manifest, verify_frozen_snapshot
from simulation_v2.graph import (
    DecisionGraph, EnvironmentGraph, GraphError, TransformationRecord,
    retain_duplicate_draws, transform,
)
from simulation_v2.learner import draw_baseline, draw_observations, logistic, logit
from simulation_v2.outcomes import evaluate, path_diagnostics
from simulation_v2.policies import POLICIES, full_path, pds, prefix, priority
from simulation_v2.rng import DOMAINS, Streams, canonical_bytes
from simulation_v2.statistics import (
    HYPOTHESES, analyze, confirmatory_results, difference_of_differences, exploratory_results,
    deserialize_bootstrap_plan, holm, make_bootstrap_plan, pair_rows, replay_bootstrap_ci,
    serialize_bootstrap_plan, upper_unit_arrays, validate_study_units,
)
from simulation_v2.transition import (
    TransitionConfig, event_disturbances, learning_coefficient, readiness, transition,
)


def graph() -> DecisionGraph:
    return DecisionGraph(frozenset(("A", "B", "C", "D")), frozenset((("A", "C"), ("B", "C"), ("C", "D"))))


def core_cell(env: str, mode: str, budget: int) -> tuple[str, tuple[str, str, str, int, None, None, None]]:
    cell = next(
        item for item in load_manifest()["cells"]
        if item["block"] == "core" and item["environment"] == env
        and item["graphMode"] == mode and item["budget"] == budget
    )
    return cell["cellId"], ("core", env, mode, budget, None, None, None)


def confirmatory_fixture() -> dict[tuple[str, str, int], list[OutcomeRecord]]:
    conditions = {}
    for env, mode in (("A0", "NONE"), ("B_WEAK", "EXACT"), ("B_STRONG", "EXACT"), ("B_STRONG", "PARTIAL_HIGH9")):
        for budget in (5, 10):
            cell_id, factors = core_cell(env, mode, budget)
            rows = []
            for g in (1, 2):
                for rep in (1, 2):
                    for policy, base in (("B1", .1), ("B3", .2), ("P", .3)):
                        rows.append(OutcomeRecord(cell_id, g, rep, 1, policy, budget, base + g * .01 + rep * .005, None, 2, 1, 2, factors))
            conditions[(env, mode, budget)] = rows
    return conditions


class MathFixtureTests(unittest.TestCase):
    def test_logistic_logit_and_extremes(self) -> None:
        self.assertAlmostEqual(logit(logistic(.7)), .7)
        self.assertGreater(logistic(800), .999)
        self.assertLess(logistic(-800), .001)
        with self.assertRaises(ValueError):
            logit(1)

    def test_bkt_known_answers_and_timing(self) -> None:
        predictions, final = bkt_trace((True,))
        self.assertAlmostEqual(predictions[0], .41)
        posterior = .3 * .9 / .41
        self.assertAlmostEqual(final, posterior + (1 - posterior) * .09)
        predictions_false, final_false = bkt_trace((False,))
        self.assertAlmostEqual(predictions_false[0], .41)
        posterior_false = .3 * .1 / .59
        self.assertAlmostEqual(final_false, posterior_false + (1 - posterior_false) * .09)

    def test_estimation_independent_concepts(self) -> None:
        result = estimate(ObservedResponses({"A": (True,), "B": (False,)}))
        self.assertGreater(result.values["A"], result.values["B"])
        self.assertEqual(estimated_weak(result), EstimatedWeakSet(frozenset(("B",))))
        with self.assertRaises(ContractError):
            ObservedResponses({"A": ()})

    def test_fixture_generation_reproducible_and_domain_isolated(self) -> None:
        streams = Streams(7)
        one = draw_baseline(("A", "B"), streams, 1, 2, 3)
        streams.generator("graph_transform", "toy", 1).random(100)
        two = draw_baseline(("B", "A"), streams, 1, 2, 3)
        self.assertEqual(one, two)
        self.assertEqual(draw_observations(one.latent, streams, 1, 2, 3), draw_observations(two.latent, streams, 1, 2, 3))
        self.assertNotEqual(streams.child_seed("graph_transform", 1), streams.child_seed("transition", 1))
        self.assertEqual(canonical_bytes({"b": 2, "a": 1}), b'{"a":1,"b":2}')

    def test_rng_domains_match_frozen_manifest_and_vectors(self) -> None:
        frozen = json.loads((FROZEN_ROOT / "PARAMETER_AND_SEED_MANIFEST.json").read_text(encoding="utf-8"))
        self.assertEqual(DOMAINS, set(frozen["randomization"]["domains"]))
        streams = Streams(7)
        self.assertEqual(streams.child_seed("response_uniform", 1, 2, 3, "A", 0), 194099301508336960049282611287518509150)
        self.assertEqual(streams.child_seed("statistical_bootstrap", "paired", "E80"), 26031764558494321846930563650647997680)
        with self.assertRaises(ValueError):
            streams.child_seed("response", 1)
        with self.assertRaises(ValueError):
            streams.child_seed("analysis_bootstrap", 1)

    def test_transition_equations(self) -> None:
        state = LatentState({"A": .5, "B": .2, "C": .3, "D": .4})
        params = LearnerParameters({c: 1.0 for c in state.values}, 1.0)
        env = EnvironmentGraph(graph().nodes, graph().edges)
        self.assertEqual(readiness(state, env, "A"), 1)
        self.assertAlmostEqual(readiness(state, env, "C"), .35)
        self.assertAlmostEqual(learning_coefficient(TransitionConfig(), params, "A"), .09)
        a0 = transition(state, "C", None, params, "A0", {"C": 0.0})
        self.assertAlmostEqual(a0.values["C"], .3 + .09 * .7)
        weak = transition(state, "C", env, params, "B_WEAK", {"C": 0.0})
        strong = transition(state, "C", env, params, "B_STRONG", {"C": 0.0})
        self.assertGreater(weak.values["C"], strong.values["C"])
        c = transition(state, "C", env, params, "C_TRANSFER", {"C": 0.0, "D": 0.0})
        expected_c = .3 + .09 * .7**2 * (.25 + .75 * .35)
        self.assertAlmostEqual(c.values["C"], expected_c)
        self.assertAlmostEqual(c.values["D"], .4 + .15 * .09 * expected_c * .6)
        harmed = transition(state, "A", None, params, "A0", {"A": -.2})
        self.assertLess(harmed.values["A"], state.values["A"])
        clipped = transition(state, "A", None, params, "A0", {"A": 2.0})
        self.assertEqual(clipped.values["A"], 1.0)
        with self.assertRaises(ContractError):
            transition(state, "A", None, params, "A0", {"A": math.nan})

    def test_transition_noise_event_pairing(self) -> None:
        streams = Streams(9)
        a = event_disturbances(streams, 1, 1, 1, 0, "C", None, "A0")
        b = event_disturbances(streams, 1, 1, 1, 0, "C", None, "A0")
        self.assertEqual(a, b)
        self.assertNotEqual(a, event_disturbances(streams, 1, 1, 1, 1, "C", None, "A0"))

    def test_outcome_empty_sets_and_diagnostics(self) -> None:
        before = LatentState({"A": .2, "B": .8})
        after = LatentState({"A": .3, "B": .8})
        value = evaluate(before, after, ExecutedPrefix(("A",), 5))
        self.assertAlmostEqual(value.primary, .1)
        self.assertAlmostEqual(value.all_concept_gain, .05)
        self.assertIsNone(evaluate(LatentState({"A": .8}), LatentState({"A": .8}), ExecutedPrefix((), 5)).primary)
        self.assertEqual(evaluate(before, before, ExecutedPrefix((), 5)).primary, 0)
        d = path_diagnostics(ExecutedPrefix(("C", "A"), 5), graph())
        self.assertEqual(d.direct_violations, 1)
        self.assertGreater(d.missing_prerequisite_pairs, 0)


class GraphPolicyFixtureTests(unittest.TestCase):
    def test_graph_chain_diamond_disconnected_and_cycle(self) -> None:
        g = graph()
        self.assertEqual(g.ancestors("D"), frozenset(("A", "B", "C")))
        self.assertEqual(g.topological_order(), ("A", "B", "C", "D"))
        with self.assertRaises(GraphError):
            DecisionGraph(frozenset(("A", "B")), frozenset((("A", "B"), ("B", "A"))))
        with self.assertRaises(GraphError):
            DecisionGraph(frozenset(("A",)), frozenset((("A", "A"),)))
        disconnected = DecisionGraph(frozenset(("A", "B")), frozenset())
        self.assertEqual(disconnected.reachability(), frozenset())

    def test_toy_transform_and_duplicate_retention(self) -> None:
        g = graph()
        env, record = transform(g, "TOY", 1, Streams(7), ("delete", "add"))
        self.assertEqual(len([x for x in record.operations if x.accepted]), 2)
        self.assertEqual(env.nodes, g.nodes)
        self.assertNotEqual(env.hash(), "")
        self.assertEqual(transform(g, "TOY", 1, Streams(7), ("delete", "add"))[1], record)
        duplicate = retain_duplicate_draws((record, TransformationRecord("TOY", 2, record.source_hash, record.derived_hash, 3, ())))
        self.assertEqual(len(duplicate), 2)
        self.assertEqual(duplicate[1].duplicate_of, 1)
        with self.assertRaises(GraphError):
            transform(DecisionGraph(frozenset(("A",)), frozenset()), "TOY", 1, Streams(7), ("delete",))

    def test_six_edit_counts_on_five_node_fixtures(self) -> None:
        nodes = frozenset("ABCDE")
        dense = DecisionGraph(nodes, frozenset((a, b) for a in nodes for b in nodes if a < b))
        missing, record = transform(dense, "MISSING6", 1, Streams(17))
        self.assertEqual(len(dense.edges) - len(missing.edges), 6)
        self.assertEqual(sum(x.accepted for x in record.operations), 6)
        empty = DecisionGraph(nodes, frozenset())
        extra, record = transform(empty, "EXTRA6", 1, Streams(17))
        self.assertEqual(len(extra.edges), 6)
        self.assertEqual(sum(x.accepted for x in record.operations), 6)

    def test_reverse_undo_rejected(self) -> None:
        from simulation_v2.graph import EditLog, _attempt
        source = EnvironmentGraph(frozenset(("A", "B")), frozenset((("B", "A"),)))
        replacement, reason = _attempt(source, "reverse", ("B", "A"), (EditLog("reverse", ("A", "B"), True, "accepted"),))
        self.assertIsNone(replacement)
        self.assertEqual(reason, "undo_previous_edit")

    def test_policies_scores_membership_ties_and_budget(self) -> None:
        g = graph()
        mastery = EstimatedMastery({"A": .1, "B": .2, "C": .3, "D": .9})
        view = PolicyView(mastery, EstimatedWeakSet(frozenset(("A", "B", "C"))), g)
        self.assertAlmostEqual(pds("C", view), (.9 + .8) / 2)
        self.assertAlmostEqual(priority("C", view), .7 + .35 * .85)
        for name in POLICIES:
            path = full_path(name, view, Streams(8), (1, 2, 3))
            self.assertEqual(set(path.concepts), view.weak.concepts)
            self.assertEqual(len(path.concepts), 3)
            self.assertEqual(prefix(path, 5).concepts, path.concepts)
            if name not in ("B1", "RANDOM"):
                self.assertEqual(path.concepts[-1], "C")
        self.assertEqual(full_path("B3", view).concepts, ("A", "B", "C"))
        empty = PolicyView(mastery, EstimatedWeakSet(frozenset()), g)
        self.assertEqual(full_path("P", empty).concepts, ())
        with self.assertRaises(ContractError):
            PolicyView(mastery, EstimatedWeakSet(frozenset(("X",))), g)

    def test_graph_policies_respect_transitive_weak_ancestors(self) -> None:
        chain = DecisionGraph(frozenset(("Z", "M", "A")), frozenset((("Z", "M"), ("M", "A"))))
        view = PolicyView(
            EstimatedMastery({"Z": .4, "M": .8, "A": .1}),
            EstimatedWeakSet(frozenset(("Z", "A"))),
            chain,
        )
        for policy in ("B3", "P", "G-M", "G-R", "G-PDS"):
            path = full_path(policy, view, Streams(7), ("transitive",))
            self.assertEqual(path.concepts, ("Z", "A"), policy)
            violations = path_diagnostics(path, chain)
            self.assertEqual(violations.direct_violations, 0, policy)
            self.assertEqual(violations.transitive_violations, 0, policy)

    def test_graph_policy_invariant_for_all_toy_weak_subsets(self) -> None:
        toy = graph()
        nodes = sorted(toy.nodes)
        mastery = EstimatedMastery({"A": .1, "B": .2, "C": .3, "D": .4})
        for mask in range(1 << len(nodes)):
            weak = frozenset(node for i, node in enumerate(nodes) if mask & (1 << i))
            view = PolicyView(mastery, EstimatedWeakSet(weak), toy)
            for policy in ("B3", "P", "G-M", "G-R", "G-PDS"):
                path = full_path(policy, view, Streams(13), (mask,))
                diagnostic = path_diagnostics(path, toy)
                self.assertEqual((diagnostic.direct_violations, diagnostic.transitive_violations), (0, 0))

    def test_toy_orchestration_and_execution_guard(self) -> None:
        g = graph()
        baseline = LatentState({c: .2 for c in g.nodes})
        params = LearnerParameters({c: 1.0 for c in g.nodes}, 1.0)
        responses = ObservedResponses({c: (False, False) for c in g.nodes})
        results = evaluate_toy_fixture(baseline, params, responses, g, EnvironmentGraph(g.nodes, g.edges), "B_WEAK", 5, Streams(7))
        self.assertEqual(len(results), 7)
        self.assertEqual({x.policy for x in results}, set(POLICIES))
        with self.assertRaises(PermissionError):
            execute_study()
        with self.assertRaises(ContractError):
            evaluate_toy_fixture(baseline, params, responses, g, None, "A0", 5, Streams(20261014))


class StatisticsFixtureTests(unittest.TestCase):
    def test_manifest_and_hypothesis_ledger(self) -> None:
        self.assertEqual(verify_frozen_snapshot(), 39)
        manifest = load_manifest()
        self.assertEqual(len(manifest["cells"]), 98)
        schedule = build_schedule(manifest)
        self.assertEqual(len(schedule), 1124)
        self.assertTrue(all(row.status == "PLANNED_NOT_EXECUTED" for row in schedule))
        self.assertEqual(len(schedule[0].replication_keys), 80)
        self.assertEqual(schedule[0].replication_keys[0], (1, 1))
        self.assertEqual(len(HYPOTHESES), 16)
        self.assertEqual((HYPOTHESES[12].environment, HYPOTHESES[12].unit), ("B_STRONG", "G20"))

    def test_manifest_rejects_wrong_frozen_cell_even_with_same_counts(self) -> None:
        import copy
        original = load_manifest()
        changed = copy.deepcopy(original)
        changed["cells"][0]["environment"] = "B_WEAK"
        with self.assertRaises(ContractError):
            validate_manifest(changed)

    def test_paired_aggregation_no_pseudoreplication(self) -> None:
        rows = [
            OutcomeRecord("TOY", 1, 1, i, policy, 5, value, None, 2, 1, 2)
            for i, values in enumerate(((.8, .2), (.6, .2)), 1)
            for policy, value in zip(("P", "B3"), values)
        ]
        pairs = pair_rows(rows, "P", "B3")
        self.assertAlmostEqual(sum(pairs.values()) / 2, .5)
        units = upper_unit_arrays(pairs, "G20")
        self.assertEqual(len(units), 1)
        self.assertEqual(len(units[0][0]), 2)
        with self.assertRaises(ContractError):
            pair_rows(rows[:-1], "P", "B3")
        with self.assertRaises(ContractError):
            validate_study_units(units, "G20")
        self.assertEqual(len(upper_unit_arrays({(1, 1, 1): .1, (2, 1, 1): .2}, "E80")), 2)

    def test_gv07_positive_true_weak_missing_is_condition_failure(self) -> None:
        row = OutcomeRecord("TOY", 1, 1, 1, "P", 5, .2, None, 2, 1, 2)
        partner = replace(row, policy="B3", primary=.1)
        bad_p = replace(row, learner_id=2, primary=None, primary_reason="EMPTY_BASELINE_TRUE_WEAK_SET")
        bad_b3 = replace(partner, learner_id=2, primary=None, primary_reason="EMPTY_BASELINE_TRUE_WEAK_SET")
        with self.assertRaises(ContractError):
            pair_rows((row, partner, bad_p, bad_b3), "P", "B3")

        conditions = confirmatory_fixture()
        key = ("A0", "NONE", 5)
        conditions[key][0] = replace(conditions[key][0], primary=None, primary_reason="EMPTY_BASELINE_TRUE_WEAK_SET")
        with self.assertRaises(ContractError):
            confirmatory_results(conditions, Streams(11), draws=2, require_study_size=False)

    def test_gv07_valid_empty_baseline_and_asymmetric_missingness(self) -> None:
        empty = OutcomeRecord("TOY", 1, 1, 1, "P", 5, None, "EMPTY_BASELINE_TRUE_WEAK_SET", 2, 0, 2)
        empty_pair = replace(empty, policy="B3")
        valid = replace(empty, learner_id=2, primary=.25, primary_reason=None, true_weak_count=1)
        valid_pair = replace(valid, policy="B3", primary=.1)
        self.assertEqual(pair_rows((empty, empty_pair, valid, valid_pair), "P", "B3"), {(1, 1, 2): .15})
        with self.assertRaises(ContractError):
            pair_rows((empty, replace(empty_pair, primary=0, primary_reason=None), valid, valid_pair), "P", "B3")
        with self.assertRaises(ContractError):
            pair_rows((replace(empty, primary_reason=None), empty_pair, valid, valid_pair), "P", "B3")

    def test_gv08_outcome_range_counters_and_boundaries(self) -> None:
        row = OutcomeRecord("TOY", 1, 1, 1, "P", 5, -1.0, None, 2, 1, 2)
        partner = replace(row, policy="B3", primary=1.0)
        self.assertEqual(pair_rows((row, partner), "P", "B3"), {(1, 1, 1): -2.0})
        invalid = (
            replace(row, primary=1.2), replace(row, primary=-1.01),
            replace(row, primary=float("nan")), replace(row, primary=float("inf")),
            replace(row, primary_reason="EMPTY_BASELINE_TRUE_WEAK_SET"),
            replace(row, true_weak_count=-1), replace(row, actual_actions=-1),
            replace(row, actual_actions=6), replace(row, actual_actions=1),
            replace(row, true_weak_count=29), replace(row, estimated_weak_count=-1),
            replace(row, estimated_weak_count=29), replace(row, budget=0),
            replace(row, graph_draw_id=0), replace(row, replication_id=0), replace(row, learner_id=0),
            replace(row, primary=None), replace(row, primary="0.2"),
        )
        for bad in invalid:
            with self.subTest(bad=bad), self.assertRaises(ContractError):
                pair_rows((bad, partner), "P", "B3")
        no_action = replace(row, actual_actions=0, estimated_weak_count=0, primary=0.0)
        self.assertEqual(pair_rows((no_action, replace(no_action, policy="B3")), "P", "B3"), {(1, 1, 1): 0.0})
        with self.assertRaises(ContractError):
            pair_rows((replace(no_action, primary=.1), replace(no_action, policy="B3")), "P", "B3")

    def test_gv08_nonpaired_policy_row_fails_entire_condition(self) -> None:
        conditions = confirmatory_fixture()
        key = ("A0", "NONE", 5)
        original = conditions[key]
        for bad in (
            replace(original[0], primary=1.2),
            replace(original[0], primary=None, primary_reason="EMPTY_BASELINE_TRUE_WEAK_SET"),
            replace(original[0], true_weak_count=0, primary=None,
                    primary_reason="EMPTY_BASELINE_TRUE_WEAK_SET"),
        ):
            changed = dict(conditions)
            changed[key] = [bad, *original[1:]]
            with self.subTest(bad=bad), self.assertRaises(ContractError):
                confirmatory_results(changed, Streams(11), draws=2, require_study_size=False)

    def test_t_ci_bootstrap_and_holm(self) -> None:
        units = (((1.0, 1.0),), ((2.0, 2.0),), ((3.0, 3.0),))
        result = analyze(units, Streams(5), ("toy",), 20)
        self.assertAlmostEqual(result.effect, 2.0)
        self.assertEqual(result.df, 2)
        self.assertEqual(len(result.bootstrap_plan.draws), 20)
        restored = deserialize_bootstrap_plan(serialize_bootstrap_plan(result.bootstrap_plan))
        self.assertEqual(restored, result.bootstrap_plan)
        self.assertEqual(replay_bootstrap_ci(units, restored), result.ci95)
        self.assertEqual(analyze(units, Streams(5), ("toy",), 20), result)
        p = {f"H{i:02}": .01 for i in range(1, 17)}
        q = holm(p)
        self.assertAlmostEqual(q["H01"], .16)
        with self.assertRaises(ContractError):
            holm({"H01": .01})
        with self.assertRaises(ContractError):
            confirmatory_results({}, Streams(5), 2, False)

    def test_four_replications_per_selected_graph_are_archived(self) -> None:
        units = (
            ((.1,), (.2,), (.3,), (.4,)),
            ((.5,), (.6,), (.7,), (.8,)),
        )
        plan = make_bootstrap_plan(units, Streams(7), ("paired", "G20"), draws=12, ids=(1, 2))
        self.assertEqual(plan.nested_counts, (4, 4))
        self.assertTrue(all(len(draw.upper_indices) == 2 for draw in plan.draws))
        self.assertTrue(all(len(nested) == 4 for draw in plan.draws for nested in draw.nested_indices))
        self.assertEqual(
            replay_bootstrap_ci(units, deserialize_bootstrap_plan(serialize_bootstrap_plan(plan))),
            replay_bootstrap_ci(units, plan),
        )

    def test_complete_h01_h16_fixture_family(self) -> None:
        conditions = confirmatory_fixture()
        results, adjusted = confirmatory_results(conditions, Streams(11), draws=5, require_study_size=False)
        self.assertEqual(len(results), 16)
        self.assertEqual(len(adjusted), 16)
        self.assertEqual(results["H13"].df, 1)
        self.assertIs(results["H01"].bootstrap_plan, results["H03"].bootstrap_plan)
        self.assertIs(results["H13"].bootstrap_plan, results["H15"].bootstrap_plan)
        self.assertEqual(results["H01"].bootstrap_plan.upper_unit_ids, ((1, 1), (1, 2), (2, 1), (2, 2)))
        graph_plan = results["H13"].bootstrap_plan
        self.assertEqual(graph_plan.upper_unit_ids, (1, 2))
        self.assertTrue(all(len(draw.nested_indices) == 2 for draw in graph_plan.draws))
        self.assertTrue(all(len(nested) == 2 for draw in graph_plan.draws for nested in draw.nested_indices))

    def test_confirmatory_rejects_wrong_cell_identity_and_factors(self) -> None:
        conditions = confirmatory_fixture()
        key = ("A0", "NONE", 5)
        original = conditions[key]
        sensitivity_id = next(
            c["cellId"] for c in load_manifest()["cells"]
            if c["block"] == "sensitivity" and c["environment"] == "A0" and c["budget"] == 5
        )
        for bad in (
            replace(original[0], cell_id="UNKNOWN"),
            replace(original[0], cell_id=sensitivity_id),
            replace(original[0], condition_factors=("core", "B_WEAK", "NONE", 5, None, None, None)),
            replace(original[0], condition_factors=("core", "A0", "NONE", 10, None, None, None)),
            replace(original[0], condition_factors=("sensitivity", "A0", "NONE", 5, "eta", "low", .04)),
        ):
            changed = dict(conditions)
            changed[key] = [bad, *original[1:]]
            with self.assertRaises(ContractError):
                confirmatory_results(changed, Streams(11), draws=2, require_study_size=False)
        duplicated = dict(conditions)
        duplicated[key] = [*original, original[0]]
        with self.assertRaises(ContractError):
            confirmatory_results(duplicated, Streams(11), draws=2, require_study_size=False)

    def test_confirmatory_rejects_cross_budget_learner_misalignment(self) -> None:
        conditions = confirmatory_fixture()
        key = ("A0", "NONE", 10)
        rows = conditions[key]
        conditions[key] = [
            replace(row, learner_id=2) if index < 3 else row
            for index, row in enumerate(rows)
        ]
        with self.assertRaisesRegex(ContractError, "learner identities"):
            confirmatory_results(conditions, Streams(11), draws=2, require_study_size=False)

    def test_exploratory_difference_pairing(self) -> None:
        key = (1, 1, 1)
        result = difference_of_differences({key: .7}, {key: .3}, {key: .5}, {key: .4})
        self.assertAlmostEqual(result[key], .3)
        with self.assertRaises(ContractError):
            difference_of_differences({key: .7}, {}, {key: .5}, {key: .4})

    def test_all_exploratory_classes_on_toy_rows(self) -> None:
        conditions = {}
        for budget in (5, 10):
            for env, mode, offset in (
                ("B_WEAK", "EXACT", 0.0),
                ("B_STRONG", "EXACT", .01),
                ("B_WEAK", "PARTIAL_HIGH9", .02),
                ("B_STRONG", "PARTIAL_HIGH9", .04),
            ):
                cell_id, factors = core_cell(env, mode, budget)
                rows = []
                for g in (1, 2):
                    for rep in (1, 2):
                        for policy, value in (("B1", .1), ("B3", .2 + offset), ("P", .3 + 2 * offset)):
                            rows.append(OutcomeRecord(cell_id, g, rep, 1, policy, budget, value, None, 2, 1, 2, factors))
                conditions[(env, mode, budget)] = rows
        results = exploratory_results(conditions, Streams(9), draws=10, require_study_size=False)
        self.assertEqual(len(results), 12)
        self.assertAlmostEqual(results["I-G-b5"].effect, .01)
        self.assertFalse(hasattr(results["I-G-b5"], "raw_p"))
        self.assertIs(results["X-G-S-b5"].bootstrap_plan, results["X-G-S-b10"].bootstrap_plan)
        self.assertIs(results["X-G-M-b5"].bootstrap_plan, results["I-P-b10"].bootstrap_plan)

    def test_confirmatory_and_exploratory_reuse_same_fixture_resampling(self) -> None:
        conditions = confirmatory_fixture()
        for budget in (5, 10):
            cell_id, factors = core_cell("B_WEAK", "PARTIAL_HIGH9", budget)
            conditions[("B_WEAK", "PARTIAL_HIGH9", budget)] = [
                replace(row, cell_id=cell_id, condition_factors=factors)
                for row in conditions[("B_STRONG", "PARTIAL_HIGH9", budget)]
            ]
        confirmatory, _ = confirmatory_results(conditions, Streams(19), draws=8, require_study_size=False)
        exploratory = exploratory_results(conditions, Streams(19), draws=8, require_study_size=False)
        self.assertEqual(confirmatory["H01"].bootstrap_plan, exploratory["X-G-S-b5"].bootstrap_plan)
        self.assertEqual(confirmatory["H13"].bootstrap_plan, exploratory["X-G-M-b5"].bootstrap_plan)

    def test_atomic_archive_and_checksum(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "fixture.json"
            digest = write_fixture_atomic(path, {"a": 1})
            verify_hash(path, digest)
            with self.assertRaises(ArchiveError):
                verify_hash(path, "0" * 64)


if __name__ == "__main__":
    unittest.main()
