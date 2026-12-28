import unittest
from measure_integrator_pole_sweep import candidates, run_matrix
from modulator_candidate import BDS4_CANDIDATE, BDS8_CANDIDATE

class IntegratorPoleSweepTests(unittest.TestCase):
    def test_candidate_coefficients_keep_one_integrator_pole(self):
        for base in (BDS4_CANDIDATE, BDS8_CANDIDATE):
            for config in candidates(base):
                pole = -config.feedback_2
                self.assertAlmostEqual(config.feedback_1, 1.0 + pole)
                self.assertAlmostEqual(config.feedback_2, -pole)
                self.assertGreaterEqual(pole, 0.0)
                self.assertLessEqual(pole, 1.0)

    def test_matrix_dimensions_and_finite_state(self):
        result = run_matrix()
        self.assertEqual(result["case_count"], 10 * 4 * 3 * 4 + 6 * 4 * 3 * 4)
        for row in result["cases"]:
            self.assertTrue(0.0 <= row["nonzero_symbol_fraction"] <= 1.0)
            self.assertTrue(row["peak_state_1"] >= 0.0)
            self.assertTrue(row["peak_state_2"] >= 0.0)

if __name__ == "__main__":
    unittest.main()
