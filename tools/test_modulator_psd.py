"""Regression tests for raw-symbol frequency/amplitude PSD characterization."""
from __future__ import annotations

import math
import unittest

from measure_modulator_psd import AMPLITUDES, TONE_FRACTIONS, run_case
from modulator_candidate import BDS4_CANDIDATE, BDS8_CANDIDATE, BDS8_EF2_LEAK_099


class ModulatorPsdTests(unittest.TestCase):
    def test_frequency_amplitude_cases_are_finite_for_both_profiles(self):
        for config in (BDS4_CANDIDATE, BDS8_CANDIDATE, BDS8_EF2_LEAK_099):
            for fraction in (TONE_FRACTIONS[0], TONE_FRACTIONS[-1]):
                for amplitude in (AMPLITUDES[0], AMPLITUDES[-1]):
                    result = run_case(config, 8192, fraction, amplitude)
                    self.assertEqual(result["osr"], config.osr)
                    self.assertGreater(result["tone_bin"], 0)
                    self.assertLess(result["tone_bin"], result["source_nyquist_bin"])
                    for key in ("fundamental_output_peak", "inband_residual_rms",
                                "upperband_residual_rms", "peak_state_1", "peak_state_2"):
                        self.assertTrue(math.isfinite(result[key]), key)
                    self.assertEqual(result["overload_count"], 0)
                    self.assertEqual(result["clipped_input_count"], 0)

    def test_psd_residual_partitions_are_nonnegative(self):
        result = run_case(BDS4_CANDIDATE, 8192, 0.27, 0.10)
        self.assertGreaterEqual(result["inband_residual_rms"], 0.0)
        self.assertGreaterEqual(result["upperband_residual_rms"], 0.0)
        self.assertNotEqual(result["strongest_inband_nonfundamental"]["bin"],
                            result["tone_bin"])

    def test_rejects_invalid_geometry_and_parameters(self):
        with self.assertRaises(ValueError):
            run_case(BDS8_CANDIDATE, 4096)
        for fraction in (0.0, 0.5, float("nan")):
            with self.assertRaises(ValueError):
                run_case(BDS4_CANDIDATE, tone_fraction=fraction)
        for amplitude in (0.0, -0.1, 0.91, float("inf")):
            with self.assertRaises(ValueError):
                run_case(BDS4_CANDIDATE, amplitude=amplitude)


if __name__ == "__main__":
    unittest.main()
