import unittest
from unittest.mock import patch

from measure_adaptive_transition import run_matrix


class AdaptiveTransitionTests(unittest.TestCase):
    def test_zero_fundamental_is_reported_as_invalid_not_a_finite_thdn(self):
        def fake_run_case(profile, rate, bin_number, amplitude, analysis_frames,
                          warmup_frames, config_override=None, **kwargs):
            return {
                "profile": profile,
                "frequency_hz": bin_number * rate / analysis_frames,
                "left": {"fundamental_peak": 0.0, "gain_db": -300.0, "thdn_db": -300.0,
                         "in_band_residual_db_relative_to_fundamental": -300.0,
                         "above_cutoff_residual_db_relative_to_fundamental": -300.0},
                "right": {"fundamental_peak": 0.1, "gain_db": -20.0, "thdn_db": -21.0},
                "overload_count_left": 0,
                "overload_count_right": 0,
            }

        with patch("measure_adaptive_transition.run_case", side_effect=fake_run_case):
            result = run_matrix(256, 256)
        self.assertTrue(all(case["left_tracking_valid"] is False for case in result["cases"]))
        self.assertTrue(all(case["left"]["thdn_db"] is None for case in result["cases"]))
        self.assertTrue(all(case["right_tracking_valid"] is True for case in result["cases"]))
        self.assertEqual(result["summaries"][0]["left_tracking_valid_count"], 0)

    def test_matrix_covers_all_candidates_and_amplitude_regions(self):
        def fake_run_case(profile, rate, bin_number, amplitude, analysis_frames,
                          warmup_frames, config_override=None, **kwargs):
            return {
                "profile": profile,
                "frequency_hz": bin_number * rate / analysis_frames,
                "left": {"fundamental_peak": 0.1, "thdn_db": -20.0},
                "right": {"fundamental_peak": 0.1, "thdn_db": -21.0},
                "overload_count_left": 0,
                "overload_count_right": 0,
            }

        with patch("measure_adaptive_transition.run_case", side_effect=fake_run_case):
            result = run_matrix(256, 256)
        self.assertEqual(result["case_count"], 24)
        self.assertEqual(len(result["summaries"]), 24)
        self.assertEqual(result["frequency_hz"], 7_125.0)
        self.assertEqual(
            {item["input_peak"] for item in result["summaries"]},
            {0.01, 0.02, 0.03, 0.05, 0.075, 0.10, 0.20, 0.50},
        )
        self.assertEqual(
            {item["candidate"] for item in result["summaries"]},
            {"BDS8-EF2-B", "BDS8-EF2-B-I1-L0.990",
             "BDS8-EF2-ADAPT-L0.990-H0.875-A0.010-0.100"},
        )


if __name__ == "__main__":
    unittest.main()
