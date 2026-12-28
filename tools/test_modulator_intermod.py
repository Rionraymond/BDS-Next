"""Regression tests for deterministic two-tone intermodulation measurements."""
from __future__ import annotations

import unittest

from measure_modulator_intermod import AMPLITUDE_SCALES, run_profile
from modulator_candidate import BDS4_CANDIDATE, BDS8_CANDIDATE, BDS8_EF2_LEAK_099


class ModulatorIntermodTests(unittest.TestCase):
    def test_both_profiles_report_inband_products(self):
        for config in (BDS4_CANDIDATE, BDS8_CANDIDATE, BDS8_EF2_LEAK_099):
            result = run_profile(config, record_symbols=2048)
            self.assertEqual(result["osr"], config.osr)
            self.assertLess(result["input_tones"][0]["bin"],
                            result["input_tones"][1]["bin"])
            products = result["intermodulation_products"]
            for name in ("im2_difference", "im2_sum", "im3_lower", "im3_upper"):
                self.assertGreater(products[name]["bin"], 0)
                self.assertLess(products[name]["bin"], result["source_nyquist_bin"])
                self.assertTrue(abs(products[name]["peak"]) < float("inf"))
            self.assertEqual(result["overload_count"], 0)
            self.assertTrue(abs(result["worst_nonfundamental_inband_spur"]["peak"])
                            < float("inf"))

    def test_amplitude_sweep_is_bounded_and_complete(self):
        for config in (BDS4_CANDIDATE, BDS8_CANDIDATE, BDS8_EF2_LEAK_099):
            results = [run_profile(config, record_symbols=2048, amplitude_scale=s)
                       for s in AMPLITUDE_SCALES]
            self.assertEqual([r["amplitude_scale"] for r in results],
                             list(AMPLITUDE_SCALES))
            for result in results:
                self.assertLessEqual(result["input_peak_sum_bound"], 0.48 + 1e-12)
                self.assertEqual(result["overload_count"], 0)
                self.assertEqual(result["clipped_input_count"], 0)
                self.assertTrue(all(abs(item["peak"]) < float("inf")
                                    for item in result["input_tones"]))

    def test_rejects_invalid_records_and_amplitude_scales(self):
        for record in (512, 1000):
            with self.assertRaises(ValueError):
                run_profile(BDS4_CANDIDATE, record_symbols=record)
        for scale in (0.0, -1.0, float("inf"), float("nan"), 2.1):
            with self.assertRaises(ValueError):
                run_profile(BDS4_CANDIDATE, amplitude_scale=scale)


if __name__ == "__main__":
    unittest.main()
