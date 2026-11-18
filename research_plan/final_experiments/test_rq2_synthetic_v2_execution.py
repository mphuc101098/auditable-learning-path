"""Contract tests for controlled synthetic v2 RQ2 path execution."""

from __future__ import annotations

import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

from research_plan.final_experiments.rq2_learner_state import _bkt_mastery


ROOT = Path(__file__).resolve().parents[2]
EXECUTOR_PATH = ROOT / "research_plan" / "final_experiments" / "rq2_synthetic_v2_execution.py"


def _load_executor():
    spec = importlib.util.spec_from_file_location("rq2_synthetic_v2_execution", EXECUTOR_PATH)
    if spec is None or spec.loader is None:
        raise RuntimeError("cannot load synthetic v2 executor")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class SyntheticV2ExecutionTests(unittest.TestCase):
    def test_bkt_trace_matches_frozen_runtime(self) -> None:
        executor = _load_executor()
        observations = [True, False, True, True, False]
        trace = executor.bkt_trace(observations)
        expected = _bkt_mastery(observations, executor.BKT_PARAMETERS)
        self.assertAlmostEqual(trace["final_mastery"], expected, places=14)
        self.assertEqual(len(trace["updates"]), len(observations))

    def test_case_selection_is_deterministic_and_path_blind(self) -> None:
        executor = _load_executor()
        features = [
            {
                "learner_id": f"SYN2-{index:03d}",
                "mean_mastery": index / 100,
                "mastery_stddev": (index % 9) / 10,
                "weak_concept_count": index % 28,
                "root_gap_count": index % 6,
                "max_weak_prerequisite_depth": index % 5,
                "gap_breadth": (index % 28) / 28,
            }
            for index in range(1, 101)
        ]
        first = executor.select_detailed_cases(features)
        second = executor.select_detailed_cases(list(reversed(features)))
        self.assertEqual(first, second)
        self.assertEqual(len(first), 10)
        contaminated = [dict(row) for row in features]
        contaminated[0]["path_length"] = 7
        with self.assertRaises(ValueError):
            executor.select_detailed_cases(contaminated)

    def test_full_execution_writes_only_authorized_artifacts(self) -> None:
        executor = _load_executor()
        with tempfile.TemporaryDirectory() as temp_dir:
            summary = executor.run_execution(ROOT, Path(temp_dir))
            output = Path(temp_dir)
            self.assertEqual(summary["learner_count"], 100)
            self.assertEqual(summary["path_record_count"], 300)
            selected = json.loads((output / "SELECTED_CASES_FREEZE.json").read_text(encoding="utf-8"))
            self.assertEqual(len(selected["selected_cases"]), 10)
            events = [json.loads(line) for line in (output / "execution_log.jsonl").read_text(encoding="utf-8").splitlines()]
            names = [event["event"] for event in events]
            self.assertLess(names.index("CASES_FROZEN_BEFORE_PATH_GENERATION"), names.index("PATH_GENERATION_STARTED"))
            paths = (output / "student_paths.jsonl").read_text(encoding="utf-8").splitlines()
            self.assertEqual(len(paths), 300)
            self.assertFalse(any("expert" in path.name.lower() for path in output.rglob("*")))


if __name__ == "__main__":
    unittest.main()
