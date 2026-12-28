"""Tests for the reconstructed-PCM frequency/level matrix."""
from __future__ import annotations

import math
import unittest

from measure_end_to_end_matrix import build_cases
from measure_end_to_end import run_case
from end_to_end_reference import StereoEndToEndReference
from modulator_candidate import BDS8_EF2_LEAK_099


class EndToEndMatrixTests(unittest.TestCase):
    def test_matrix_geometry_is_complete(self):
        cases = build_cases(1024, 512)
        self.assertEqual(len(cases), 60)
        self.assertEqual(sum(item["profile"] == "BDS4" for item in cases), 20)
        self.assertEqual(sum(item["profile"] == "BDS8" for item in cases), 40)
        self.assertEqual(sum(item["config_override"] == BDS8_EF2_LEAK_099 for item in cases), 20)
        self.assertEqual({item["amplitude"] for item in cases},
                         {0.001, 0.01, 0.05, 0.25})

    def test_reconstructed_measurements_are_finite_for_both_profiles(self):
        for profile, rate, candidate in (("BDS4", 44100, None),
                                         ("BDS8", 48000, None),
                                         ("BDS8", 48000, BDS8_EF2_LEAK_099)):
            result = run_case(profile, rate, 7, 0.05, 32, 64,
                              config_override=candidate)
            for channel in ("left", "right"):
                for key in ("gain_db", "thdn_db", "residual_rms",
                            "in_band_residual_db_relative_to_fundamental",
                            "above_cutoff_residual_db_relative_to_fundamental"):
                    self.assertTrue(math.isfinite(result[channel][key]),
                                    f"{profile} {channel} {key}")
            self.assertEqual(result["overload_count_left"], 0)
            self.assertEqual(result["overload_count_right"], 0)

    def test_fractional_delay_components_recombine_exactly(self):
        for profile, rate in (("BDS4", 44100), ("BDS8", 48000)):
            pipeline = StereoEndToEndReference(profile, rate)
            self.assertGreaterEqual(pipeline.fractional_delay_input_samples, 0.0)
            self.assertLess(pipeline.fractional_delay_input_samples, 1.0)
            self.assertAlmostEqual(
                pipeline.integer_delay_input_samples
                + pipeline.fractional_delay_input_samples,
                pipeline.interpolation_delay_input_samples
                + pipeline.reconstruction_delay_input_samples,
                places=12)

    def test_rejects_invalid_matrix_geometry(self):
        for frames in (128, 300):
            with self.assertRaises(ValueError):
                build_cases(frames, 128)
        with self.assertRaises(ValueError):
            build_cases(1024, -1)


if __name__ == "__main__":
    unittest.main()
