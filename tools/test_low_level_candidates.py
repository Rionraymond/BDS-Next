"""Tests for experimental low-level feedback pole sweep."""
from __future__ import annotations
import math
import unittest
from measure_low_level_candidates import build_candidates, run_case
from modulator_candidate import BDS4_CANDIDATE, BDS8_CANDIDATE


class LowLevelCandidateTests(unittest.TestCase):
    def test_candidate_poles_match_requested_radius_and_angle(self):
        for base in (BDS4_CANDIDATE, BDS8_CANDIDATE):
            candidates = build_candidates(base)
            self.assertEqual(len(candidates), 1 + 4)
            for candidate in candidates[1:]:
                a = candidate.config.feedback_1
                b = candidate.config.feedback_2
                discriminant = complex(a * a + 4.0 * b, 0.0) ** 0.5
                roots = ((a + discriminant) / 2.0, (a - discriminant) / 2.0)
                self.assertAlmostEqual(abs(roots[0]), candidate.radius, places=10)
                self.assertAlmostEqual(abs(roots[1]), candidate.radius, places=10)
                self.assertLess(candidate.radius, 1.0)

    def test_low_level_case_is_finite_and_deterministic(self):
        for base in (BDS4_CANDIDATE, BDS8_CANDIDATE):
            candidate = build_candidates(base)[2]
            first = run_case(candidate.config, 8192, 0.30, 0.001)
            second = run_case(candidate.config, 8192, 0.30, 0.001)
            self.assertEqual(first, second)
            for key in ("inband_residual_rms", "upperband_residual_rms",
                        "fundamental_peak", "peak_state_1", "peak_state_2"):
                self.assertTrue(math.isfinite(first[key]), key)
            self.assertEqual(first["overload_count"], 0)
            self.assertEqual(first["clipped_input_count"], 0)


    def test_zero_output_is_classified_as_tracking_failure(self):
        # These stable-pole exploratory candidates can settle at an all-zero
        # ternary stream for low-level periodic inputs. Such a result must never
        # be ranked as an excellent (-infinity dB) residual.
        candidate = build_candidates(BDS4_CANDIDATE)[1]
        result = run_case(candidate.config, 8192, 0.30, 0.001)
        self.assertFalse(result["tracking_valid"])
        self.assertEqual(result["nonzero_symbol_fraction"], 0.0)
        self.assertIsNone(result["fundamental_gain_db"])
        self.assertIsNone(result["inband_residual_db_rel_fundamental"])
        self.assertIsNone(result["upperband_residual_db_rel_fundamental"])

    def test_invalid_measurement_inputs_are_rejected(self):
        with self.assertRaises(ValueError):
            run_case(BDS4_CANDIDATE, 4096, 0.3, 0.001)
        with self.assertRaises(ValueError):
            run_case(BDS8_CANDIDATE, 8192, 0.0, 0.001)
        with self.assertRaises(ValueError):
            run_case(BDS8_CANDIDATE, 8192, 0.3, 0.2)


if __name__ == "__main__":
    unittest.main()
