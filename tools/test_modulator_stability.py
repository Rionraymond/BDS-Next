"""Regression tests for deterministic modulator amplitude and idle characterization."""
from __future__ import annotations

import unittest
from modulator_candidate import BDS4_CANDIDATE, BDS8_CANDIDATE, BDS8_EF2_LEAK_099
from measure_modulator_stability import (
    AMPLITUDES, IDLE_LEVELS, _minimal_period, run_profile,
)


class ModulatorStabilityTests(unittest.TestCase):
    def test_minimal_period_detection(self):
        self.assertEqual(_minimal_period((1, 0, 1, 0, 1, 0)), 2)
        self.assertEqual(_minimal_period((1, 1, 1, 1)), 1)
        self.assertIsNone(_minimal_period((1, 0, 0, 1, 1)))

    def test_profile_matrix_is_complete_and_finite(self):
        for config in (BDS4_CANDIDATE, BDS8_CANDIDATE, BDS8_EF2_LEAK_099):
            result = run_profile(config, record_symbols=2048)
            self.assertEqual(result["record_symbols"], 2048)
            self.assertEqual(len(result["amplitude_sweep"]), len(AMPLITUDES))
            self.assertEqual(len(result["idle_dc_sweep"]), len(IDLE_LEVELS))
            for case in result["amplitude_sweep"] + result["idle_dc_sweep"]:
                for key in ("symbol_mean", "peak_state_1", "peak_state_2",
                            "dominant_spur_peak", "dominant_spur_dbfs_peak",
                            "dominant_inband_spur_dbfs_peak",
                            "dominant_out_of_band_spur_dbfs_peak"):
                    self.assertTrue(abs(case[key]) < float("inf"), (key, case))
                self.assertEqual(case["overload_count"], 0)
                if "symbol_minus_fraction" in case:
                    self.assertGreaterEqual(case["symbol_minus_fraction"], 0.0)


if __name__ == "__main__":
    unittest.main()
