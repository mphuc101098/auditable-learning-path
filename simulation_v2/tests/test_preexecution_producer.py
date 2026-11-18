"""Step 03 fixed-input producer checks; no study cohort is sampled."""

from __future__ import annotations

import json
import math
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from simulation_v2.contracts import ContractError, LatentState, LearnerParameters, ObservedResponses
from simulation_v2.estimation import estimate, estimated_weak
from simulation_v2.experiment import load_manifest
from simulation_v2.gate_p_archive import GatePArchiveError
from simulation_v2.graph import EnvironmentGraph
from simulation_v2.learner import draw_baseline, draw_observations
from simulation_v2.preexecution_outcome_archive import FrozenOutcomeArchive
from simulation_v2.preexecution_producer import (
    SuppliedLearner, draw_input_for_cell, prepare_supplied_vectors, save_supplied_checkpoint,
)
from simulation_v2.rng import Streams
from simulation_v2.tests.test_preexecution_vector_adapter import DECISION_GRAPH


class ControlledStreams:
    def __init__(self) -> None:
        self.calls: list[tuple[str, tuple[object, ...]]] = []

    def normal(self, domain: str, *key: object) -> float:
        self.calls.append((domain, key))
        return 0.0

    def uniform(self, domain: str, *key: object) -> float:
        self.calls.append((domain, key))
        if domain == "response_uniform":
            return 0.49 if key[-1] % 2 == 0 else 0.51
        if key[-1] == "rate":
            return .25 if key[2] == 1 else .75
        return .5


def supplied_inputs(*, empty: bool = False) -> tuple[SuppliedLearner, ...]:
    nodes = sorted(DECISION_GRAPH.nodes)
    baseline = LatentState({node: .8 if empty or node != "C01" else .2 for node in nodes})
    observations = ObservedResponses({node: (False,) * 6 for node in nodes})
    parameters = LearnerParameters({node: 1.0 for node in nodes}, 1.0)
    return tuple(SuppliedLearner(learner, baseline, observations, parameters)
                 for learner in range(1, 21))


class ProducerFixtureTests(unittest.TestCase):
    def test_cell_sampling_adapter_uses_frozen_factors_on_toy_input(self) -> None:
        class ThresholdStreams(ControlledStreams):
            def normal(self, domain: str, *key: object) -> float:
                self.calls.append((domain, key))
                return 1.0 if key[-1] == "ability" else 0.0

            def uniform(self, domain: str, *key: object) -> float:
                self.calls.append((domain, key))
                return .65 if domain == "response_uniform" else .25

        cells = {cell["cellId"]: cell for cell in load_manifest()["cells"]}
        toy = ThresholdStreams()
        core5 = draw_input_for_cell(cells["V2-001"], ("C01",), toy, 1, 1, 1)
        core10 = draw_input_for_cell(cells["V2-002"], ("C01",), toy, 1, 1, 1)
        low_discrimination = draw_input_for_cell(cells["V2-059"], ("C01",), toy, 1, 1, 1)
        narrow_rate = draw_input_for_cell(cells["V2-079"], ("C01",), toy, 1, 1, 1)
        self.assertEqual(core5, core10)
        self.assertAlmostEqual(core5.baseline.values["C01"], 1 / (1 + math.exp(-.7)))
        self.assertEqual(core5.observations.values["C01"], (True,) * 6)
        self.assertEqual(low_discrimination.observations.values["C01"], (False,) * 6)
        self.assertAlmostEqual(core5.parameters.learner_rate, .9)
        self.assertAlmostEqual(narrow_rate.parameters.learner_rate, .975)

    def test_nontrivial_frozen_generator_coefficients_and_replication_domains(self) -> None:
        class NumericStreams(ControlledStreams):
            def normal(self, domain: str, *key: object) -> float:
                self.calls.append((domain, key))
                if key[-1] == "ability":
                    return 1.0
                if key[-1] == "difficulty":
                    return 2.0
                if key[-1] == "deviation":
                    return -1.0
                return 0.0

            def uniform(self, domain: str, *key: object) -> float:
                self.calls.append((domain, key))
                return .75 if key[-1] == "rate" else .25

        numeric = NumericStreams()
        baseline = draw_baseline(("C01",), numeric, 2, 3, 4)
        expected = 1 / (1 + math.exp(.65))
        self.assertAlmostEqual(baseline.latent.values["C01"], expected)
        self.assertAlmostEqual(baseline.parameters.concept_learnability["C01"], .9)
        self.assertAlmostEqual(baseline.parameters.learner_rate, 1.1)
        self.assertIn(("concept_and_learner", (2, 3, "C01", "difficulty")), numeric.calls)
        self.assertIn(("concept_and_learner", (2, 3, 4, "C01", "deviation")), numeric.calls)
        streams = Streams(123456)
        pair_a = draw_baseline(("C01", "C02"), streams, 2, 3, 4)
        pair_b = draw_baseline(("C01", "C02"), streams, 2, 3, 4)
        another_learner = draw_baseline(("C01", "C02"), streams, 2, 3, 5)
        another_replication = draw_baseline(("C01", "C02"), streams, 2, 4, 4)
        self.assertEqual(pair_a, pair_b)
        self.assertEqual(pair_a.parameters.concept_learnability,
                         another_learner.parameters.concept_learnability)
        self.assertNotEqual(pair_a.parameters.concept_learnability,
                            another_replication.parameters.concept_learnability)
        self.assertNotEqual(pair_a.parameters.learner_rate, another_learner.parameters.learner_rate)
        self.assertEqual(draw_observations(pair_a.latent, streams, 2, 3, 4),
                         draw_observations(pair_a.latent, streams, 2, 3, 4))

    def test_generator_known_answers_and_rng_domain_keys(self) -> None:
        streams = ControlledStreams()
        first = draw_baseline(("C01", "C02"), streams, 1, 1, 1)
        second = draw_baseline(("C01", "C02"), streams, 1, 1, 2)
        self.assertEqual(dict(first.latent.values), {"C01": .5, "C02": .5})
        self.assertEqual(dict(first.parameters.concept_learnability), {"C01": 1.0, "C02": 1.0})
        self.assertEqual(first.parameters.concept_learnability, second.parameters.concept_learnability)
        self.assertAlmostEqual(first.parameters.learner_rate, .9)
        self.assertAlmostEqual(second.parameters.learner_rate, 1.1)
        answers = draw_observations(first.latent, streams, 1, 1, 1)
        self.assertEqual(answers.values["C01"], (True, False, True, False, True, False))
        self.assertEqual(answers.values["C02"], answers.values["C01"])
        self.assertEqual(len(answers.values["C01"]), 6)
        first_incorrect = estimate(ObservedResponses({"C01": (False,)})).values["C01"]
        self.assertAlmostEqual(first_incorrect, (.3 * .1 / .59) * .91 + .09)
        self.assertEqual(estimated_weak(estimate(ObservedResponses({"C01": (False,)}))).concepts,
                         {"C01"})
        self.assertEqual(sum(domain == "response_uniform" for domain, _ in streams.calls), 12)
        self.assertIn(("concept_and_learner", (1, 1, "C01", "learnability")), streams.calls)
        self.assertIn(("concept_and_learner", (1, 1, 1, "rate")), streams.calls)

    def test_fixed_inputs_policy_truth_separation_and_budget_pair(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            archive = FrozenOutcomeArchive(Path(directory))
            inputs = supplied_inputs()
            budget5 = prepare_supplied_vectors(archive, "V2-001", 1, 1, inputs, DECISION_GRAPH, None)
            budget10 = prepare_supplied_vectors(archive, "V2-002", 1, 1, inputs, DECISION_GRAPH, None)
            self.assertEqual(len(budget5), 20)
            self.assertEqual({result.policy for result in budget5[0].results},
                             {"RANDOM", "B1", "B3", "P", "G-M", "G-R", "G-PDS"})
            self.assertEqual(budget5[0].baseline.values, budget10[0].baseline.values)
            self.assertEqual(budget5[0].observations.values, budget10[0].observations.values)
            self.assertEqual(budget5[0].parameters, budget10[0].parameters)
            self.assertEqual([r.full_path for r in budget5[0].results],
                             [r.full_path for r in budget10[0].results])
            self.assertEqual(budget5[0].disturbances["B1"], budget10[0].disturbances["B1"][:5])
            self.assertEqual(budget5[0].results[0].outcome.true_weak_count, 1)
            alternate = tuple(replace(item, baseline=LatentState({node: .8 for node in DECISION_GRAPH.nodes}))
                              for item in inputs)
            no_true_weak = prepare_supplied_vectors(archive, "V2-001", 1, 1,
                                                     alternate, DECISION_GRAPH, None)
            self.assertEqual([r.full_path for r in budget5[0].results],
                             [r.full_path for r in no_true_weak[0].results])
            self.assertTrue(all(r.outcome.primary is None for r in no_true_weak[0].results))
            save_supplied_checkpoint(archive, "V2-001", 1, 1, inputs, DECISION_GRAPH, None)
            save_supplied_checkpoint(archive, "V2-002", 1, 1, inputs, DECISION_GRAPH, None)
            reopened = FrozenOutcomeArchive(Path(directory))
            self.assertEqual(len(reopened.inspect()), 2)
            self.assertEqual(len(reopened.load_checkpoint("V2-001", 1, 1)), 140)
            with self.assertRaises(GatePArchiveError):
                save_supplied_checkpoint(reopened, "V2-001", 1, 1, inputs, DECISION_GRAPH, None)

    def test_environment_graph_never_enters_policy_view(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            archive = FrozenOutcomeArchive(Path(directory))
            inputs = supplied_inputs()
            environment = EnvironmentGraph(DECISION_GRAPH.nodes, DECISION_GRAPH.edges)
            a0 = prepare_supplied_vectors(archive, "V2-001", 1, 1, inputs, DECISION_GRAPH, None)
            b = prepare_supplied_vectors(archive, "V2-003", 1, 1, inputs, DECISION_GRAPH, environment)
            self.assertEqual([r.full_path for r in a0[0].results], [r.full_path for r in b[0].results])
            self.assertNotEqual(a0[0].final_states["B1"].values, b[0].final_states["B1"].values)

    def test_incomplete_duplicate_corrupt_and_failed_restart(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            archive = FrozenOutcomeArchive(root)
            inputs = supplied_inputs()
            with self.assertRaisesRegex(ContractError, "20 distinct"):
                save_supplied_checkpoint(archive, "V2-001", 1, 1, inputs[:-1], DECISION_GRAPH, None)
            with self.assertRaisesRegex(ContractError, "20 distinct"):
                save_supplied_checkpoint(archive, "V2-001", 1, 1, (*inputs[:-1], inputs[0]), DECISION_GRAPH, None)
            self.assertEqual(archive.inspect(), {})
            save_supplied_checkpoint(archive, "V2-001", 1, 1, inputs, DECISION_GRAPH, None)
            archive.fail("V2-002", 1, 1, "fixed fixture interruption")
            with self.assertRaises(GatePArchiveError):
                save_supplied_checkpoint(archive, "V2-002", 1, 1, inputs, DECISION_GRAPH, None)
            self.assertIn("fixed fixture interruption", (root / "failures/V2-002--g01--r01.json").read_text())
            chunk = root / "chunks/V2-001--g01--r01.json"
            wrapper = json.loads(chunk.read_bytes())
            wrapper["payload"]["traces"][0]["baseline"]["C01"] = .9
            chunk.write_text(json.dumps(wrapper), encoding="utf-8")
            with self.assertRaisesRegex(GatePArchiveError, "checksum"):
                FrozenOutcomeArchive(root)


if __name__ == "__main__":
    unittest.main()
