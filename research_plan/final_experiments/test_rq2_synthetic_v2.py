"""Contract tests for the frozen RQ2 synthetic v2 cohort generator."""

from __future__ import annotations

import csv
import hashlib
import importlib.util
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
GENERATOR_PATH = (
    ROOT
    / "final_research"
    / "rq2_synthetic_v2"
    / "generator"
    / "generate_webdev_synthetic_v2.py"
)
INSTRUMENT_PATH = (
    ROOT / "final_research" / "rq2" / "adjudicated" / "historical_pack_1_adjudicated.json"
)


def _load_generator():
    spec = importlib.util.spec_from_file_location("rq2_synthetic_v2_generator", GENERATOR_PATH)
    if spec is None or spec.loader is None:
        raise RuntimeError("cannot load synthetic v2 generator")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _rows(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return [dict(row) for row in csv.DictReader(handle)]


class SyntheticV2GeneratorTests(unittest.TestCase):
    def test_generator_is_deterministic_and_has_the_frozen_shape(self) -> None:
        generator = _load_generator()
        with tempfile.TemporaryDirectory() as first_dir, tempfile.TemporaryDirectory() as second_dir:
            first = generator.generate_cohort(INSTRUMENT_PATH, Path(first_dir), seed=20260901)
            second = generator.generate_cohort(INSTRUMENT_PATH, Path(second_dir), seed=20260901)

            self.assertEqual(first["learnerCount"], 100)
            self.assertEqual(first["rawRowCount"], 15000)
            self.assertEqual(first["scoringRowCount"], 14800)
            for filename in (
                "student_response_matrix_v2.csv",
                "all_student_interactions_v2.csv",
                "scoring_interactions_v2.csv",
                "synthetic_generation_parameters_v2.csv",
            ):
                self.assertEqual(_sha256(Path(first_dir) / filename), _sha256(Path(second_dir) / filename))

    def test_administered_and_scoring_item_contracts(self) -> None:
        generator = _load_generator()
        with tempfile.TemporaryDirectory() as output_dir:
            generator.generate_cohort(INSTRUMENT_PATH, Path(output_dir), seed=20260901)
            raw = _rows(Path(output_dir) / "all_student_interactions_v2.csv")
            scoring = _rows(Path(output_dir) / "scoring_interactions_v2.csv")

            self.assertEqual(len(raw), 15000)
            self.assertEqual(len(scoring), 14800)
            self.assertEqual(len({row["learner_id"] for row in raw}), 100)
            for learner_id in sorted({row["learner_id"] for row in raw}):
                learner_raw = [row for row in raw if row["learner_id"] == learner_id]
                learner_scoring = [row for row in scoring if row["learner_id"] == learner_id]
                self.assertEqual(len({row["item_id"] for row in learner_raw}), 150)
                self.assertEqual(len(learner_scoring), 148)
                self.assertEqual(
                    {row["item_id"] for row in learner_raw} - {row["item_id"] for row in learner_scoring},
                    {"Q017", "Q026"},
                )

    def test_adjudicated_remaps_and_option_values_are_preserved(self) -> None:
        generator = _load_generator()
        with tempfile.TemporaryDirectory() as output_dir:
            generator.generate_cohort(INSTRUMENT_PATH, Path(output_dir), seed=20260901)
            raw = _rows(Path(output_dir) / "all_student_interactions_v2.csv")
            self.assertEqual({row["concept_id"] for row in raw if row["item_id"] == "Q005"}, {"C21"})
            self.assertEqual({row["concept_id"] for row in raw if row["item_id"] == "Q125"}, {"C25"})
            self.assertEqual({row["synthetic"] for row in raw}, {"true"})
            self.assertTrue(all(row["selected_option"] in {"A", "B", "C", "D"} for row in raw))

    def test_generator_has_no_graph_or_bkt_runtime_dependency(self) -> None:
        source = GENERATOR_PATH.read_text(encoding="utf-8").lower()
        forbidden = (
            "rq2_methods",
            "rq2_learner_state",
            "hardgraph",
            "prerequisite",
            "bkt",
            "root_gap",
            "proposed_path",
        )
        for token in forbidden:
            self.assertNotIn(token, source)


if __name__ == "__main__":
    unittest.main()
