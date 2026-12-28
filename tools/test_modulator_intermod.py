"""Regression tests for deterministic two-tone intermodulation measurements."""
from __future__ import annotations

import unittest

from measure_modulator_intermod import run_profile
from modulator_candidate import BDS4_CANDIDATE, BDS8_CANDIDATE


class ModulatorIntermodTests(unittest.TestCase):
    def test_both_profiles_report_inband_products(self):
        for config in (BDS4_CANDIDATE, BDS8_CANDIDATE):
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

    def test_rejects_short_and_invalid_records(self):
        for record in (512, 1000):
            with self.assertRaises(ValueError):
                run_profile(BDS4_CANDIDATE, record_symbols=record)


if __name__ == "__main__":
    unittest.main()
