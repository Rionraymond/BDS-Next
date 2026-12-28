"""Tests for offline fractional FIR-delay compensation."""
from __future__ import annotations

import math
import unittest

from fractional_delay import advance_fractional_delay


class FractionalDelayTests(unittest.TestCase):
    def test_compensates_fractional_delay_on_coherent_tone(self):
        count = 4096
        frequency_bin = 73
        delay = 12.375
        omega = 2.0 * math.pi * frequency_bin / count
        delayed = tuple(math.sin(omega * (n - delay)) for n in range(count))
        result = advance_fractional_delay(delayed, delay, half_length=48)
        expected = tuple(math.sin(omega * n)
                         for n in range(result.first_input_index,
                                        result.first_input_index + len(result.samples)))
        error_rms = math.sqrt(sum((a - b) ** 2
                                  for a, b in zip(result.samples, expected))
                              / len(expected))
        self.assertLess(error_rms, 2e-6)

    def test_zero_delay_is_identity_over_valid_interior(self):
        source = tuple(math.sin(0.17 * n) for n in range(256))
        result = advance_fractional_delay(source, 0.0, half_length=16)
        expected = source[16:-16]
        self.assertEqual(result.samples, expected)

    def test_rejects_invalid_delay_and_short_input(self):
        with self.assertRaises(ValueError):
            advance_fractional_delay((0.0,) * 256, -0.1)
        with self.assertRaises(ValueError):
            advance_fractional_delay((0.0,) * 256, float("nan"))
        with self.assertRaises(ValueError):
            advance_fractional_delay((0.0,) * 32, 8.0, half_length=16)

    def test_rejects_non_finite_samples(self):
        with self.assertRaises(ValueError):
            advance_fractional_delay((0.0, float("inf")) * 64, 0.25)


if __name__ == "__main__":
    unittest.main()
