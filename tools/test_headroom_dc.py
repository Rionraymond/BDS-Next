import math
import unittest

from measure_headroom_dc import _peak_4x, run_matrix


class HeadroomDcTests(unittest.TestCase):
    def test_four_x_peak_estimator_includes_sample_peak(self):
        signal = tuple(0.7 * math.sin(2 * math.pi * 7 * i / 256 + 0.23)
                       for i in range(256))
        self.assertGreaterEqual(_peak_4x(signal), max(abs(v) for v in signal))

    def test_headroom_dc_matrix_is_finite_and_complete(self):
        result = run_matrix(256, 128)
        self.assertEqual(result["case_count"], 16)
        self.assertEqual(
            {case["stimulus"] for case in result["cases"]},
            {"silence", "dc", "near_full_scale_sine", "near_full_scale_step"},
        )
        for case in result["cases"]:
            self.assertGreaterEqual(case["overload_count_left"], 0)
            self.assertGreaterEqual(case["overload_count_right"], 0)
            for channel in ("left", "right"):
                metrics = case[channel]
                self.assertTrue(metrics["all_finite"])
                self.assertGreaterEqual(metrics["peak_4x_estimate"], metrics["sample_peak"] - 1e-12)
                self.assertTrue(math.isfinite(metrics["output_mean"]))
                self.assertTrue(math.isfinite(metrics["output_ripple_rms"]))


if __name__ == "__main__":
    unittest.main()
