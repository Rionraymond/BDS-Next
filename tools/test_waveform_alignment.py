"""Regression tests for delay-aligned end-to-end waveform measurements."""
from __future__ import annotations

import math
import unittest

from fractional_delay import advance_fractional_delay
from measure_waveform_alignment import _measure_aligned_channel, run_case
from modulator_candidate import BDS8_EF2_LEAK_099


class WaveformAlignmentTests(unittest.TestCase):
    def test_known_fractional_delay_is_compensated(self):
        count = 4096
        delay = 17.375
        omega = 2.0 * math.pi * 37 / count
        source = tuple(0.4 * math.sin(omega * n) +
                       0.2 * math.sin(omega * 7 * n + 0.3)
                       for n in range(count))
        delayed = tuple(0.4 * math.sin(omega * (n - delay)) +
                        0.2 * math.sin(omega * 7 * (n - delay) + 0.3)
                        for n in range(count))
        result = advance_fractional_delay(delayed, delay, half_length=48)
        reference = source[result.first_input_index:
                           result.first_input_index + len(result.samples)]
        error = math.sqrt(sum((a - b) ** 2
                              for a, b in zip(result.samples, reference)) /
                          len(reference))
        self.assertLess(error, 2e-5)

    def test_alignment_metrics_use_declared_delay_and_are_finite(self):
        source = tuple(math.sin(0.07 * n) for n in range(1024))
        delay = 8.25
        reconstructed = tuple(math.sin(0.07 * (n - delay)) for n in range(1024))
        metrics = _measure_aligned_channel(source, reconstructed, delay, 128, 700, 32)
        self.assertTrue(metrics["all_finite"])
        self.assertGreater(metrics["normalized_correlation"], 0.999)
        self.assertLess(metrics["error_db_relative_to_reference"], -65.0)

    def test_full_chain_multitone_and_chirp_smoke_matrix(self):
        cases = [
            (("BDS4", 44100, None), ("BDS8", 48000, None),
             ("BDS8", 48000, BDS8_EF2_LEAK_099))
        ]
        for group in cases:
            for profile, rate, candidate in group:
                for signal in ("multitone", "chirp"):
                    with self.subTest(profile=profile, candidate=getattr(candidate, "name", "default"), signal=signal):
                        result = run_case(profile, rate, signal, frames=512, warmup=256,
                                          config_override=candidate)
                        for channel in ("left", "right"):
                            self.assertTrue(result[channel]["all_finite"])
                            self.assertGreater(result[channel]["compared_frames"], 300)
                            self.assertGreater(result[channel]["normalized_correlation"], 0.0)
                        self.assertEqual(result["overload_count_left"], 0)
                        self.assertEqual(result["overload_count_right"], 0)


if __name__ == "__main__":
    unittest.main()
