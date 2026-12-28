"""Regression tests for decimation alias-image response analysis."""
from __future__ import annotations
import math
import unittest
from measure_alias_rejection import (
    alias_image_frequencies, measure_profile, response_magnitude,
)

class AliasRejectionTests(unittest.TestCase):
    def test_impulse_response_is_flat(self):
        self.assertAlmostEqual(response_magnitude((1.0,), 0.0), 1.0)
        self.assertAlmostEqual(response_magnitude((1.0,), 0.25), 1.0)
        self.assertAlmostEqual(response_magnitude((1.0,), 0.5), 1.0)

    def test_symmetric_two_tap_response_matches_cosine(self):
        self.assertAlmostEqual(response_magnitude((0.5, 0.5), 0.25),
                               math.sqrt(0.5), places=12)

    def test_alias_image_set_is_in_high_rate_nyquist(self):
        for osr in (32, 64):
            images = alias_image_frequencies(osr, 0.25)
            self.assertTrue(images)
            self.assertEqual(len(images), len(set(images)))
            self.assertTrue(all(0 < value <= 0.5 for value in images))
            self.assertIn(1.0 / osr - 0.25 / osr, images)

    def test_invalid_frequency_inputs_are_rejected(self):
        with self.assertRaises(ValueError):
            response_magnitude((), 0.1)
        with self.assertRaises(ValueError):
            response_magnitude((1.0,), 0.6)
        with self.assertRaises(ValueError):
            alias_image_frequencies(16, 0.2)
        with self.assertRaises(ValueError):
            alias_image_frequencies(32, 0.5)

    def test_both_profiles_have_finite_alias_measurements(self):
        for profile, rate in (("BDS4", 44100), ("BDS8", 48000)):
            cases = measure_profile(profile, rate)
            self.assertEqual(len(cases), 5)
            for case in cases:
                self.assertGreater(case.image_count, 0)
                self.assertTrue(math.isfinite(case.first_image_rejection_db))
                self.assertTrue(math.isfinite(case.worst_image_rejection_db))
                self.assertTrue(math.isfinite(case.worst_image_frequency_hz))
                self.assertLessEqual(case.worst_image_rejection_db, 0.1)

if __name__ == "__main__":
    unittest.main()
