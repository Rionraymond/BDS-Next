import math
import unittest

from measure_fir_response import run_matrix


class FirResponseMatrixTests(unittest.TestCase):
    def test_all_supported_rates_have_finite_flat_passband_and_stopband(self):
        result = run_matrix()
        self.assertEqual(result["case_count"], 11)
        self.assertEqual(
            {case["sample_rate_hz"] for case in result["cases"]},
            {32_000, 44_100, 48_000, 96_000, 192_000, 384_000, 768_000, 1_536_000},
        )
        for case in result["cases"]:
            self.assertTrue(case["finite"])
            self.assertLess(case["passband_ripple_db"], 0.1)
            self.assertGreaterEqual(case["stopband_attenuation_db"], 78.0)
            self.assertLess(abs(case["dc_gain_error_db"]), 1e-8)
            self.assertLess(case["symmetry_error"], 1e-12)


if __name__ == "__main__":
    unittest.main()
