"""Regression and spectral sanity tests for experimental ternary modulators."""
from __future__ import annotations

import math
import unittest

from modulator_candidate import (
    BDS4_CANDIDATE, BDS8_CANDIDATE, TernaryModulator, process, repeat_pcm,
)


def _tone(frames: int, amplitude: float, bin_number: int) -> tuple[float, ...]:
    return tuple(amplitude * math.sin(2 * math.pi * bin_number * n / frames)
                 for n in range(frames))


class ModulatorCandidateTests(unittest.TestCase):
    def test_profiles_are_independent_and_match_osr(self) -> None:
        self.assertEqual(BDS4_CANDIDATE.osr, 32)
        self.assertEqual(BDS8_CANDIDATE.osr, 64)
        self.assertNotEqual(BDS4_CANDIDATE.feedback_1,
                            BDS8_CANDIDATE.feedback_1)
        self.assertNotEqual(BDS4_CANDIDATE.feedback_2,
                            BDS8_CANDIDATE.feedback_2)

    def test_ternary_alphabet_and_determinism(self) -> None:
        source = repeat_pcm(_tone(256, 0.25, 7), 32)
        a = process(source, BDS4_CANDIDATE)
        b = process(source, BDS4_CANDIDATE)
        self.assertEqual(a, b)
        self.assertEqual(set(a.symbols), {-1, 0, 1})
        self.assertEqual(len(a.symbols), len(source))
        self.assertEqual(a.overload_count, 0)

    def test_dc_tracking_and_bounded_state(self) -> None:
        for config in (BDS4_CANDIDATE, BDS8_CANDIDATE):
            for level in (-0.25, 0.0, 0.25, 0.95):
                result = process((level,) * (4096 * config.osr), config)
                self.assertEqual(result.overload_count, 0)
                self.assertLessEqual(result.peak_state_1, config.state_limit)
                self.assertAlmostEqual(result.symbol_mean, level, delta=0.002)

    def test_tones_multitone_and_impulse_do_not_overload(self) -> None:
        for config in (BDS4_CANDIDATE, BDS8_CANDIDATE):
            n = 1024
            cases = [
                _tone(n, 0.01, 3),
                _tone(n, 0.25, 17),
                _tone(n, 0.80, 31),
                tuple(0.12 * math.sin(2 * math.pi * 7 * i / n)
                      + 0.10 * math.sin(2 * math.pi * 19 * i / n)
                      + 0.08 * math.sin(2 * math.pi * 37 * i / n)
                      for i in range(n)),
                tuple(0.8 if i == n // 2 else 0.0 for i in range(n)),
            ]
            for pcm in cases:
                result = process(repeat_pcm(pcm, config.osr), config)
                self.assertEqual(result.overload_count, 0)

    def test_chunked_processing_matches_contiguous(self) -> None:
        source = repeat_pcm(_tone(512, 0.4, 11), 64)
        for config in (BDS4_CANDIDATE, BDS8_CANDIDATE):
            whole = process(source, config)
            stream = TernaryModulator(config)
            cut1, cut2 = len(source) // 3, 2 * len(source) // 3
            pieces = (source[:cut1], source[cut1:cut2], source[cut2:])
            chunk_results = [stream.process(piece) for piece in pieces]
            joined = tuple(symbol for result in chunk_results for symbol in result.symbols)
            self.assertEqual(joined, whole.symbols)
            self.assertEqual(stream.peak1, whole.peak_state_1)
            self.assertEqual(stream.peak2, whole.peak_state_2)
            self.assertEqual(stream.overloads, whole.overload_count)

    def test_invalid_samples_and_configuration_are_rejected(self) -> None:
        for bad in (float("nan"), float("inf"), 2.01, -2.01):
            with self.assertRaises(ValueError):
                process((bad,), BDS4_CANDIDATE)
        with self.assertRaises(ValueError):
            process((0.0,), BDS4_CANDIDATE.__class__(
                "bad", 16, 2.0, -1.0))

    def test_finite_interpolator_overshoot_is_accepted(self) -> None:
        result = process((1.05, -1.05, 0.1), BDS4_CANDIDATE)
        self.assertEqual(len(result.symbols), 3)
        self.assertEqual(result.clipped_input_count, 2)

    def test_invalid_block_does_not_partially_advance_state(self) -> None:
        stream = TernaryModulator(BDS4_CANDIDATE)
        stream.process((0.1, -0.2))
        before = (stream.s1, stream.s2, stream.peak1, stream.peak2,
                  stream.overloads, stream.clipped)
        with self.assertRaises(ValueError):
            stream.process((0.3, float("nan")))
        after = (stream.s1, stream.s2, stream.peak1, stream.peak2,
                 stream.overloads, stream.clipped)
        self.assertEqual(after, before)

    def test_overload_is_reported_not_hidden_by_a_clamp(self) -> None:
        result = process((0.999,) * 8192, BDS4_CANDIDATE)
        self.assertGreater(result.overload_count, 0)
        self.assertGreater(result.peak_state_1, BDS4_CANDIDATE.state_limit)
        # This stress case also demonstrates that overload margin differs by profile.
        bds8 = process((0.999,) * 8192, BDS8_CANDIDATE)
        self.assertEqual(bds8.overload_count, 0)


if __name__ == "__main__":
    unittest.main()
