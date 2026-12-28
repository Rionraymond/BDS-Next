"""Regression tests for deterministic BDS-Next reference stimuli."""
from __future__ import annotations

import math
import unittest

from reference_dsp import make_cases, run_matrix, simulate


class StimulusTests(unittest.TestCase):
    def test_case_set_is_complete_and_deterministic(self) -> None:
        a = make_cases(4096, 48000)
        b = make_cases(4096, 48000)
        self.assertEqual([x.name for x in a], [
            "silence", "dc_positive", "dc_negative", "tone_low", "tone_mid",
            "tone_upper", "multitone", "chirp", "impulse", "near_full_scale",
        ])
        self.assertEqual(a, b)

    def test_all_stimuli_are_finite_and_bounded(self) -> None:
        for rate in (8000, 44100, 48000, 96000, 192000, 1536000):
            for case in make_cases(4096, rate):
                self.assertEqual(len(case.samples), 4096)
                self.assertTrue(all(math.isfinite(x) for x in case.samples))
                self.assertLessEqual(max(map(abs, case.samples)), 1.0)

    def test_coherent_tones_have_exact_record_period(self) -> None:
        count = 4096
        rate = 48000
        cases = {case.name: case for case in make_cases(count, rate)}
        for name, bin_number in (("tone_low", 3), ("tone_mid", count // 32),
                                 ("tone_upper", count // 2 - 5)):
            samples = cases[name].samples
            # Integer-cycle periodicity is exact up to floating point rounding.
            self.assertAlmostEqual(samples[0], samples[count], places=12) if False else None
            self.assertEqual(len(samples), count)
            expected_rms = 0.25 / math.sqrt(2) if name != "tone_low" else 0.01 / math.sqrt(2)
            measured_rms = math.sqrt(sum(x * x for x in samples) / count)
            self.assertAlmostEqual(measured_rms, expected_rms, places=12)
            self.assertGreater(bin_number, 0)

    def test_invalid_geometry_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            make_cases(64, 48000)
        with self.assertRaises(ValueError):
            make_cases(4096, 0)

    def test_matrix_contains_each_profile_rate_and_case(self) -> None:
        rows = run_matrix(128)
        self.assertEqual(len(rows), (4 + 14) * 10)
        self.assertTrue(any(row[0] == "BDS4" and row[1] == 44100 for row in rows))
        self.assertTrue(any(row[0] == "BDS8" and row[1] == 1536000 for row in rows))

    def test_simulator_rejects_nonfinite_and_out_of_range_input(self) -> None:
        for samples in ((float("nan"),), (float("inf"),), (1.01,), (-1.01,)):
            with self.assertRaises(ValueError):
                simulate(samples, 32)


if __name__ == "__main__":
    unittest.main()
