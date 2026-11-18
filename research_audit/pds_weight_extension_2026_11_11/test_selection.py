"""Hand-built selection fixtures only; no synthetic research observations."""

import json
import unittest
from pathlib import Path

from simulation_v2.contracts import ContractError
from selection import CELL_ENVIRONMENTS, WEIGHTS, choose_weight


def fixture(value=0.0):
    return {alpha: {cell: (0.0 if alpha == 0 else value) for cell in CELL_ENVIRONMENTS}
            for alpha in WEIGHTS}


class SelectionFixtureTests(unittest.TestCase):
    def test_focused_cells_match_frozen_factor_manifest(self):
        root = Path(__file__).resolve().parents[2]
        manifest = json.loads((root / "research_audit/phase_02_frozen/EXPERIMENT_MANIFEST.json").read_text())
        focused = {cell["cellId"]: cell["environment"] for cell in manifest["cells"] if cell["focused"]}
        self.assertEqual(CELL_ENVIRONMENTS, focused)

    def test_equal_cell_mean_selects_largest_admissible_result(self):
        rows = fixture()
        rows[.175] = {cell: .1 for cell in CELL_ENVIRONMENTS}
        rows[.35] = {cell: .2 for cell in CELL_ENVIRONMENTS}
        selected, summary = choose_weight(rows)
        self.assertEqual(selected, .35)
        self.assertAlmostEqual(summary[.35]["overall"], .2)

    def test_environment_harm_disqualifies_high_overall_mean(self):
        rows = fixture()
        rows[.175] = {cell: .1 for cell in CELL_ENVIRONMENTS}
        rows[.35] = {cell: (-.1 if CELL_ENVIRONMENTS[cell] == "A0" else .5)
                     for cell in CELL_ENVIRONMENTS}
        selected, summary = choose_weight(rows)
        self.assertEqual(selected, .175)
        self.assertFalse(summary[.35]["admissible"])

    def test_tie_chooses_smaller_weight(self):
        rows = fixture()
        for alpha in (.175, .35):
            rows[alpha] = {cell: .1 for cell in CELL_ENVIRONMENTS}
        self.assertEqual(choose_weight(rows)[0], .175)

    def test_zero_control_always_available(self):
        rows = fixture(-.01)
        self.assertEqual(choose_weight(rows)[0], 0.0)

    def test_missing_extra_nonfinite_and_invalid_control_fail_closed(self):
        for change in ("missing_weight", "missing_cell", "extra_cell", "nan", "bad_control"):
            with self.subTest(change=change):
                rows = fixture()
                if change == "missing_weight":
                    del rows[.70]
                elif change == "missing_cell":
                    del rows[.35]["V2-001"]
                elif change == "extra_cell":
                    rows[.35]["V2-999"] = 0.0
                elif change == "nan":
                    rows[.35]["V2-001"] = float("nan")
                else:
                    rows[0.0]["V2-001"] = .01
                with self.assertRaises(ContractError):
                    choose_weight(rows)


if __name__ == "__main__":
    unittest.main()
