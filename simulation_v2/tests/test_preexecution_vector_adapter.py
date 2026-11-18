"""Hand-written vectors only; no study learner generation or experiment execution."""

from __future__ import annotations

import tempfile
import unittest
import hashlib
import json
from functools import lru_cache
from dataclasses import replace
from pathlib import Path

from simulation_v2.contracts import ExecutedPrefix, LatentState, LearnerParameters, ObservedResponses, PolicyView
from simulation_v2.estimation import estimate, estimated_weak
from simulation_v2.experiment import FixtureResult
from simulation_v2.gate_p_archive import GatePArchiveError
from simulation_v2.graph import DecisionGraph, EnvironmentGraph, load_decision_graph
from simulation_v2.outcomes import evaluate
from simulation_v2.preexecution_outcome_archive import FrozenOutcomeArchive, ORIGINAL_GRAPH
from simulation_v2.preexecution_vector_adapter import LearnerVector, save_learner_vectors
from simulation_v2.policies import full_path, prefix
from simulation_v2.rng import Streams, canonical_bytes
from simulation_v2.transition import event_disturbances, transition
from simulation_v2.tests.test_preexecution_outcome_archive import rows, PROVENANCE


POLICIES = ("RANDOM", "B1", "B3", "P", "G-M", "G-R", "G-PDS")
GRAPH_SHA = "baa46bb6dd54ac09a28dd5ea82d4745da86167a8433969bcc6d53b3a371b7769"
DECISION_GRAPH = load_decision_graph(ORIGINAL_GRAPH, GRAPH_SHA)


def vectors(empty: bool = False) -> tuple[LearnerVector, ...]:
    baseline = LatentState({"C01": .7 if empty else .2, "C02": .8})
    observations = ObservedResponses({"C01": (True, False), "C02": (False,)})
    final = LatentState({"C01": .7 if empty else .3, "C02": .8})
    outcome = evaluate(baseline, final, ExecutedPrefix(("C01", "C02"), 5))
    results = tuple(FixtureResult(policy, ("C01", "C02"), ("C01", "C02"), outcome)
                    for policy in POLICIES)
    finals = {policy: final for policy in POLICIES}
    return tuple(LearnerVector(i, baseline, observations, 2, results, finals) for i in range(1, 21))


@lru_cache(maxsize=8)
def production_vectors(empty: bool = False, family: str = "A0") -> tuple[LearnerVector, ...]:
    # Fixed artificial 28-concept records, never drawn by a study generator.
    nodes = sorted(DECISION_GRAPH.nodes)
    baseline = LatentState({node: (.2 if node == "C01" and not empty else .8) for node in nodes})
    observations = ObservedResponses({node: (False,) * 6 for node in nodes})
    mastery = estimate(observations)
    view = PolicyView(mastery, estimated_weak(mastery), DECISION_GRAPH)
    parameters = LearnerParameters({node: 1.0 for node in nodes}, 1.0)
    environment = None if family == "A0" else EnvironmentGraph(DECISION_GRAPH.nodes, DECISION_GRAPH.edges)
    streams = Streams(20261014)
    result = []
    for learner in range(1, 21):
        policies = []
        finals = {}
        disturbances = {}
        states = {}
        for policy in POLICIES:
            path = full_path(policy, view, streams, (1, 1, learner))
            actions = prefix(path, 5)
            state = baseline
            noise_steps = []
            state_steps = []
            for step, studied in enumerate(actions.concepts):
                noise = event_disturbances(streams, 1, 1, learner, step, studied, environment, family)
                state = transition(state, studied, environment, parameters, family, noise)
                noise_steps.append(noise)
                state_steps.append(state)
            policies.append(FixtureResult(policy, path.concepts, actions.concepts,
                                          evaluate(baseline, state, actions)))
            finals[policy] = state
            disturbances[policy] = tuple(noise_steps)
            states[policy] = tuple(state_steps)
        result.append(LearnerVector(learner, baseline, observations, 28, tuple(policies), finals,
                                    parameters, disturbances, states))
    return tuple(result)


def rewrite_payload(path: Path, mutate: object) -> None:
    wrapper = json.loads(path.read_bytes())
    mutate(wrapper["payload"])
    wrapper["payload_sha256"] = hashlib.sha256(canonical_bytes(wrapper["payload"])).hexdigest()
    path.write_bytes(canonical_bytes(wrapper))


def parameter_vectors(*, budget: int = 5, changed_learner: int | None = None,
                      rate: float = 1.0, learnability: float = 1.0) -> tuple[LearnerVector, ...]:
    """Recompute fixed fixture traces under a deliberate parameter perturbation."""
    result = []
    streams = Streams(20261014)
    for original in production_vectors():
        values = {node: 1.0 for node in DECISION_GRAPH.nodes}
        if changed_learner == 0 or original.learner_id == changed_learner:
            values["C01"] = learnability
        parameters = LearnerParameters(values, rate if changed_learner == 0 or original.learner_id == changed_learner else 1.0)
        policies, finals, disturbances, states = [], {}, {}, {}
        for item in original.results:
            actions = tuple(item.full_path[:budget])
            state = original.baseline
            noise_steps, state_steps = [], []
            for step, studied in enumerate(actions):
                noise = event_disturbances(streams, 1, 1, original.learner_id, step, studied, None, "A0")
                state = transition(state, studied, None, parameters, "A0", noise)
                noise_steps.append(noise)
                state_steps.append(state)
            policies.append(FixtureResult(item.policy, item.full_path, actions,
                                          evaluate(original.baseline, state, ExecutedPrefix(actions, budget))))
            finals[item.policy] = state
            disturbances[item.policy] = tuple(noise_steps)
            states[item.policy] = tuple(state_steps)
        result.append(replace(original, results=tuple(policies), final_states=finals,
                              parameters=parameters, disturbances=disturbances, intermediate_states=states))
    return tuple(result)


class VectorAdapterFixtureTests(unittest.TestCase):
    def test_parameter_scope_valid_pair_and_distinct_learner_rates(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            archive = FrozenOutcomeArchive(root)
            save_learner_vectors(archive, "V2-001", 1, 1,
                                 parameter_vectors(changed_learner=1, rate=1.1), DECISION_GRAPH, None)
            save_learner_vectors(archive, "V2-002", 1, 1,
                                 parameter_vectors(budget=10, changed_learner=1, rate=1.1), DECISION_GRAPH, None)
            self.assertEqual(len(FrozenOutcomeArchive(root).inspect()), 2)

    def test_s01_06_cross_budget_learnability_identity(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            archive = FrozenOutcomeArchive(root)
            save_learner_vectors(archive, "V2-001", 1, 1, parameter_vectors(), DECISION_GRAPH, None)
            with self.assertRaisesRegex(GatePArchiveError, "cross-budget.*parameters"):
                save_learner_vectors(archive, "V2-002", 1, 1,
                                     parameter_vectors(budget=10, changed_learner=0, learnability=1.1),
                                     DECISION_GRAPH, None)

    def test_s01_06_rehashed_partner_rejected_after_restart(self) -> None:
        with tempfile.TemporaryDirectory() as directory, tempfile.TemporaryDirectory() as alternate:
            root = Path(directory)
            archive = FrozenOutcomeArchive(root)
            save_learner_vectors(archive, "V2-001", 1, 1, parameter_vectors(), DECISION_GRAPH, None)
            save_learner_vectors(archive, "V2-002", 1, 1, parameter_vectors(budget=10), DECISION_GRAPH, None)
            other = FrozenOutcomeArchive(Path(alternate))
            save_learner_vectors(other, "V2-002", 1, 1,
                                 parameter_vectors(budget=10, changed_learner=1, rate=1.1), DECISION_GRAPH, None)
            replacement = json.loads((Path(alternate) / "chunks/V2-002--g01--r01.json").read_bytes())["payload"]
            path = root / "chunks/V2-002--g01--r01.json"
            rewrite_payload(path, lambda payload: payload.update({"rows": replacement["rows"],
                                                                    "traces": replacement["traces"]}))
            with self.assertRaisesRegex(GatePArchiveError, "cross-budget.*parameters"):
                FrozenOutcomeArchive(root)

    def test_s01_07_rehashed_replication_tamper_rejected_after_restart(self) -> None:
        with tempfile.TemporaryDirectory() as directory, tempfile.TemporaryDirectory() as alternate:
            root = Path(directory)
            archive = FrozenOutcomeArchive(root)
            save_learner_vectors(archive, "V2-001", 1, 1, parameter_vectors(), DECISION_GRAPH, None)
            other = FrozenOutcomeArchive(Path(alternate))
            save_learner_vectors(other, "V2-001", 1, 1,
                                 parameter_vectors(changed_learner=0, learnability=1.1), DECISION_GRAPH, None)
            replacement = json.loads((Path(alternate) / "chunks/V2-001--g01--r01.json").read_bytes())["payload"]
            path = root / "chunks/V2-001--g01--r01.json"
            def change_first_learner(payload: dict) -> None:
                for field in ("rows", "traces"):
                    payload[field] = [row for row in replacement[field] if row["learner_id"] == 1] + [
                        row for row in payload[field] if row["learner_id"] != 1]
            rewrite_payload(path, change_first_learner)
            with self.assertRaisesRegex(GatePArchiveError, "replication.*learnability"):
                FrozenOutcomeArchive(root)

    def test_s01_06_cross_budget_parameter_identity(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            archive = FrozenOutcomeArchive(root)
            save_learner_vectors(archive, "V2-001", 1, 1, parameter_vectors(), DECISION_GRAPH, None)
            with self.assertRaisesRegex(GatePArchiveError, "cross-budget.*parameters"):
                save_learner_vectors(archive, "V2-002", 1, 1,
                                     parameter_vectors(budget=10, changed_learner=1, rate=1.1), DECISION_GRAPH, None)

    def test_s01_07_replication_shared_learnability(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            archive = FrozenOutcomeArchive(Path(directory))
            with self.assertRaisesRegex(GatePArchiveError, "replication.*learnability"):
                save_learner_vectors(archive, "V2-001", 1, 1,
                                     parameter_vectors(changed_learner=1, learnability=1.1), DECISION_GRAPH, None)

    def test_original_outside_and_extra_path_counterexamples_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            archive = FrozenOutcomeArchive(Path(directory), fixture_only=True)
            original = vectors()
            outside = replace(original[0].results[0], full_path=("C01", "C99"),
                              executed_prefix=("C01", "C99"))
            extra = replace(original[0].results[0], full_path=("C01", "C02", "C03"))
            for bad in (outside, extra):
                changed = replace(original[0], results=(bad, *original[0].results[1:]))
                with self.subTest(path=bad.full_path), self.assertRaisesRegex(GatePArchiveError, "outcome/path"):
                    save_learner_vectors(archive, "V2-001", 1, 1, (changed, *original[1:]), DECISION_GRAPH, None)
            self.assertEqual(archive.inspect(), {})

    def test_graph_aware_transitive_order_and_estimator_count_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            archive = FrozenOutcomeArchive(Path(directory), fixture_only=True)
            original = vectors()
            with self.assertRaisesRegex(GatePArchiveError, "estimated weak count"):
                changed = replace(original[0], estimated_weak_count=1)
                save_learner_vectors(archive, "V2-001", 1, 1, (changed, *original[1:]), DECISION_GRAPH, None)
            reverse = replace(original[0].results[2], full_path=("C02", "C01"),
                              executed_prefix=("C02", "C01"))
            changed = replace(original[0], results=(*original[0].results[:2], reverse, *original[0].results[3:]))
            with self.assertRaisesRegex(GatePArchiveError, "outcome/path"):
                save_learner_vectors(archive, "V2-001", 1, 1, (changed, *original[1:]), DECISION_GRAPH, None)

    def test_production_requires_full_domain_and_atomic_detailed_trace(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            archive = FrozenOutcomeArchive(root)
            with self.assertRaisesRegex(GatePArchiveError, "detailed trace"):
                archive.save("V2-001", 1, 1, rows(), PROVENANCE)
            with self.assertRaisesRegex(GatePArchiveError, "baseline"):
                save_learner_vectors(archive, "V2-001", 1, 1, vectors(), DECISION_GRAPH, None)
            save_learner_vectors(archive, "V2-001", 1, 1, production_vectors(), DECISION_GRAPH, None)
            self.assertEqual(len(FrozenOutcomeArchive(root).load_checkpoint("V2-001", 1, 1)), 140)
            payload = json.loads((root / "chunks/V2-001--g01--r01.json").read_bytes())["payload"]
            self.assertEqual(len(payload["traces"]), 140)
            self.assertEqual(len(payload["traces"][0]["baseline"]), 28)
            with self.assertRaises(GatePArchiveError):
                save_learner_vectors(archive, "V2-001", 1, 1, production_vectors(), DECISION_GRAPH, None)
            with self.assertRaisesRegex(GatePArchiveError, "incomplete"):
                archive.complete()

    def test_s01_03_six_observations_required_on_save_and_readback(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            archive = FrozenOutcomeArchive(Path(directory))
            original = production_vectors()
            short = ObservedResponses({key: (False,) for key in DECISION_GRAPH.nodes})
            changed = replace(original[0], observations=short)
            with self.assertRaisesRegex(GatePArchiveError, "six observations"):
                save_learner_vectors(archive, "V2-001", 1, 1, (changed, *original[1:]), DECISION_GRAPH, None)
            save_learner_vectors(archive, "V2-001", 1, 1, original, DECISION_GRAPH, None)
            path = Path(directory) / "chunks/V2-001--g01--r01.json"
            rewrite_payload(path, lambda p: p["traces"][0]["observations"]["C01"].__setitem__(slice(1, None), []))
            with self.assertRaisesRegex(GatePArchiveError, "path/mastery/domain"):
                FrozenOutcomeArchive(Path(directory))

    def test_s01_04_named_policy_order_and_seeded_random_replay(self) -> None:
        original = production_vectors()
        self.assertNotEqual(original[0].results[2].full_path, original[0].results[3].full_path)
        cases = {
            "B1": ("C01", "C03", "C02", *original[0].results[1].full_path[3:]),
            "B3": original[0].results[3].full_path,
            "P": original[0].results[2].full_path,
            "RANDOM": original[0].results[5].full_path,
            "G-R": original[0].results[2].full_path,
        }
        for policy, path in cases.items():
            with self.subTest(policy=policy), tempfile.TemporaryDirectory() as directory:
                archive = FrozenOutcomeArchive(Path(directory))
                results = list(original[0].results)
                index = POLICIES.index(policy)
                results[index] = replace(results[index], full_path=path, executed_prefix=path[:5])
                changed = replace(original[0], results=tuple(results))
                with self.assertRaisesRegex(GatePArchiveError, "named-policy ordering"):
                    save_learner_vectors(archive, "V2-001", 1, 1, (changed, *original[1:]), DECISION_GRAPH, None)
        with tempfile.TemporaryDirectory() as directory:
            archive = FrozenOutcomeArchive(Path(directory))
            save_learner_vectors(archive, "V2-001", 1, 1, original, DECISION_GRAPH, None)
            traces = json.loads((Path(directory) / "chunks/V2-001--g01--r01.json").read_bytes())["payload"]["traces"]
            self.assertTrue(any(t["policy"] == "RANDOM" for t in traces))
            self.assertTrue(any(t["policy"] == "G-R" for t in traces))
            self.assertEqual(len(FrozenOutcomeArchive(Path(directory)).inspect()), 1)

    def test_s01_05_a0_unstudied_change_rejected_and_valid_change_accepted(self) -> None:
        original = production_vectors()
        with tempfile.TemporaryDirectory() as directory:
            archive = FrozenOutcomeArchive(Path(directory))
            results = list(original[0].results)
            old = results[1]
            unstudied = next(node for node in sorted(DECISION_GRAPH.nodes) if node not in old.executed_prefix)
            final_values = dict(original[0].final_states["B1"].values)
            final_values[unstudied] = .9
            final = LatentState(final_values)
            results[1] = replace(old, outcome=evaluate(original[0].baseline, final,
                                                       ExecutedPrefix(old.executed_prefix, 5)))
            finals = {**original[0].final_states, "B1": final}
            changed = replace(original[0], results=tuple(results), final_states=finals)
            with self.assertRaisesRegex(GatePArchiveError, "transition final"):
                save_learner_vectors(archive, "V2-001", 1, 1, (changed, *original[1:]), DECISION_GRAPH, None)
            save_learner_vectors(archive, "V2-001", 1, 1, original, DECISION_GRAPH, None)
            self.assertEqual(len(archive.load_checkpoint("V2-001", 1, 1)), 140)

    def test_s01_05_b_c_frozen_transition_replay_and_rehashed_tamper(self) -> None:
        environment = EnvironmentGraph(DECISION_GRAPH.nodes, DECISION_GRAPH.edges)
        for cell_id, family in (("V2-003", "B_WEAK"), ("V2-015", "B_STRONG"), ("V2-027", "C_TRANSFER")):
            with self.subTest(family=family), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                archive = FrozenOutcomeArchive(root)
                save_learner_vectors(archive, cell_id, 1, 1, production_vectors(family=family),
                                     DECISION_GRAPH, environment)
                self.assertEqual(len(FrozenOutcomeArchive(root).load_checkpoint(cell_id, 1, 1)), 140)
                path = root / f"chunks/{cell_id}--g01--r01.json"
                rewrite_payload(path, lambda p: p["traces"][0]["transition"]["states"][0].__setitem__("C01", .9))
                with self.assertRaisesRegex(GatePArchiveError, "transition intermediate"):
                    FrozenOutcomeArchive(root)

    def test_production_empty_baseline_and_failed_checkpoint_retained(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            archive = FrozenOutcomeArchive(Path(directory))
            save_learner_vectors(archive, "V2-001", 1, 1, production_vectors(empty=True), DECISION_GRAPH, None)
            loaded = archive.load_checkpoint("V2-001", 1, 1)
            self.assertTrue(all(row.primary is None and row.primary_reason == "EMPTY_BASELINE_TRUE_WEAK_SET"
                                for row in loaded))
            archive.fail("V2-002", 1, 1, "fixed fixture interruption")
            with self.assertRaises(GatePArchiveError):
                save_learner_vectors(archive, "V2-002", 1, 1, production_vectors(empty=True), DECISION_GRAPH, None)
            self.assertIn("fixed fixture interruption", (Path(directory) / "failures/V2-002--g01--r01.json").read_text())

    def test_detailed_trace_adversarial_readback(self) -> None:
        cases = (
            ("missing", lambda p: p.update(traces=None), "detailed trace"),
            ("short", lambda p: p["traces"].pop(), "detailed trace"),
            ("scalar", lambda p: p["rows"][0].update(primary=.25), "scalar/detailed"),
            ("path", lambda p: p["traces"][0]["full_path"].__setitem__(0, "C99"), "path/mastery"),
            ("dimensions", lambda p: p["traces"][0]["final_state"].pop("C01"), "dimensions"),
            ("recomputed", lambda p: p["traces"][0]["final_state"].__setitem__("C01", .35), "transition final"),
            ("primary", lambda p: p["traces"][0]["outcome"].update(primary=.5), "scalar/detailed"),
            ("duplicate", lambda p: p["traces"].__setitem__(-1, p["traces"][0]), "duplicate"),
        )
        for label, mutate, error in cases:
            with self.subTest(label=label), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                archive = FrozenOutcomeArchive(root)
                save_learner_vectors(archive, "V2-001", 1, 1, production_vectors(), DECISION_GRAPH, None)
                path = root / "chunks/V2-001--g01--r01.json"
                rewrite_payload(path, mutate)
                with self.assertRaisesRegex(GatePArchiveError, error):
                    FrozenOutcomeArchive(root)

    def test_corrupt_trace_checksum_and_interrupted_write(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            archive = FrozenOutcomeArchive(root)
            (root / "chunks/.interrupted.tmp").write_text("incomplete", encoding="utf-8")
            self.assertEqual(archive.inspect(), {})
            save_learner_vectors(archive, "V2-001", 1, 1, production_vectors(), DECISION_GRAPH, None)
            path = root / "chunks/V2-001--g01--r01.json"
            wrapper = json.loads(path.read_bytes())
            wrapper["payload"]["traces"][0]["baseline"]["C01"] = .1
            path.write_bytes(canonical_bytes(wrapper))
            with self.assertRaisesRegex(GatePArchiveError, "checksum"):
                FrozenOutcomeArchive(root)
    def test_complete_vectors_two_budgets_restart_and_empty_baseline(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            archive = FrozenOutcomeArchive(root, fixture_only=True)
            save_learner_vectors(archive, "V2-001", 1, 1, vectors(), DECISION_GRAPH, None)
            save_learner_vectors(archive, "V2-002", 1, 1, vectors(), DECISION_GRAPH, None)
            self.assertEqual(len(FrozenOutcomeArchive(root, fixture_only=True).inspect()), 2)
            with self.assertRaises(GatePArchiveError):
                save_learner_vectors(archive, "V2-001", 1, 1, vectors(), DECISION_GRAPH, None)
        with tempfile.TemporaryDirectory() as directory:
            archive = FrozenOutcomeArchive(Path(directory), fixture_only=True)
            save_learner_vectors(archive, "V2-001", 1, 1, vectors(empty=True), DECISION_GRAPH, None)
            self.assertIsNone(archive.load_checkpoint("V2-001", 1, 1)[0].primary)

    def test_rejects_mismatched_policy_baseline_and_prefix(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            archive = FrozenOutcomeArchive(Path(directory), fixture_only=True)
            original = vectors()
            cases = (
                (replace(original[0], results=original[0].results[:-1]), "policy"),
                (replace(original[0], baseline=LatentState({"C01": .8, "C02": .8})), "baseline"),
                (replace(original[0], results=(replace(original[0].results[0], executed_prefix=("C02",)),
                                              *original[0].results[1:])), "outcome/path"),
            )
            for changed, message in cases:
                with self.subTest(message=message), self.assertRaisesRegex(GatePArchiveError, message):
                    save_learner_vectors(archive, "V2-001", 1, 1, (changed, *original[1:]), DECISION_GRAPH, None)

    def test_rejects_cross_budget_different_observations(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            archive = FrozenOutcomeArchive(Path(directory), fixture_only=True)
            original = vectors()
            save_learner_vectors(archive, "V2-001", 1, 1, original, DECISION_GRAPH, None)
            changed = replace(original[0], observations=ObservedResponses({"C01": (False,), "C02": (False,)}))
            with self.assertRaisesRegex(GatePArchiveError, "cross-budget"):
                save_learner_vectors(archive, "V2-002", 1, 1, (changed, *original[1:]), DECISION_GRAPH, None)

    def test_rejects_wrong_graph_type_or_identity(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            archive = FrozenOutcomeArchive(Path(directory), fixture_only=True)
            with self.assertRaisesRegex(GatePArchiveError, "A0"):
                save_learner_vectors(archive, "V2-001", 1, 1, vectors(), DECISION_GRAPH,
                                     EnvironmentGraph(DECISION_GRAPH.nodes, DECISION_GRAPH.edges))
            with self.assertRaisesRegex(GatePArchiveError, "decision Graph"):
                save_learner_vectors(archive, "V2-001", 1, 1, vectors(),
                                     DecisionGraph(DECISION_GRAPH.nodes, frozenset()), None)


if __name__ == "__main__":
    unittest.main()
