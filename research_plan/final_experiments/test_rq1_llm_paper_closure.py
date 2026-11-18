"""Offline tests for Step12N reporting, not a new statistical experiment."""
import unittest

from research_plan.final_experiments import rq1_llm_paper_closure as closure


class PaperClosureTests(unittest.TestCase):
    def test_zero_raw_uses_actual_two_tail_resolution(self):
        self.assertEqual(closure.p_display(0, 1000), '<0.002*')

    def test_zero_holm_uses_conservative_five_test_bound(self):
        self.assertEqual(closure.p_display(0, 1000, family=5), '<0.010*')

    def test_nonzero_not_overwritten(self):
        self.assertEqual(closure.p_display(.54, 1000), '0.540')
        self.assertEqual(closure.p_display(.02, 1000), '0.020')

    def test_finite_replicates_control_resolution(self):
        self.assertEqual(closure.p_display(0, 500), '<0.004*')

    def test_invalid_p_fails_closed(self):
        for p, n in [(float('nan'), 1000), (-.1, 1000), (1.1, 1000), (0, 0)]:
            with self.assertRaises(ValueError):
                closure.p_display(p, n)

    def test_difference_orientations(self):
        self.assertAlmostEqual(closure.oriented('auc', .8, .7), .1)
        self.assertAlmostEqual(closure.oriented('log_loss', .6, .5), -.1)
        with self.assertRaises(ValueError):
            closure.oriented('unsupported', .2, .1)

    def test_source_zero_remains_numeric_audit_evidence(self):
        row = closure.p_fields(0, 0, 1000, primary=True)
        self.assertEqual(row['raw_p_source'], 0)
        self.assertEqual(row['raw_p_reported'], '<0.002*')

    def test_supplementary_never_gets_holm_family(self):
        row = closure.p_fields(.02, None, 1000, primary=False)
        self.assertEqual(row['holm_p_reported'], 'Not applied')
        self.assertIsNone(row['holm_p_source'])


if __name__ == '__main__':
    unittest.main()
