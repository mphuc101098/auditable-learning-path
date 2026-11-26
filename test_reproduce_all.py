"""Checks for the audit driver's comparison contract, not scientific fixtures."""
import math
import unittest
from reproduce_all import Comparison


class ComparisonContract(unittest.TestCase):
    def test_simulation_difference_is_not_rounded_away(self):
        c = Comparison()
        c.walk({'value': 1.0 + 1e-12}, {'value': 1.0}, 'simulation')
        self.assertEqual((c.n, c.mismatch_count), (1, 1))

    def test_refit_absolute_tolerance(self):
        c = Comparison()
        c.walk([0.50005, 0.5002], [0.5, 0.5], 'refit', 1e-4)
        self.assertEqual((c.n, c.mismatch_count), (2, 1))

    def test_missing_numeric_column_is_failure(self):
        c = Comparison()
        c.walk({'auc': .7}, {'auc': .7, 'brier': .2}, 'output')
        self.assertEqual(c.mismatch_count, 1)

    def test_extra_rows_are_failure(self):
        c = Comparison()
        c.walk([1, 2], [1], 'output')
        self.assertEqual(c.mismatch_count, 1)

    def test_nonfinite_mismatch_is_failure(self):
        c = Comparison()
        c.walk(math.nan, .7, 'auc')
        self.assertEqual(c.mismatch_count, 1)

    def test_only_first_ten_mismatches_are_retained(self):
        c = Comparison()
        c.walk([2]*15, [1]*15, 'values')
        self.assertEqual(c.mismatch_count, 15)
        self.assertEqual(len(c.mismatches), 10)


if __name__ == '__main__':
    unittest.main()
