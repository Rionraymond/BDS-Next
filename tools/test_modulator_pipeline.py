"""Tests for FIR-to-modulator candidate pipeline continuity."""
from __future__ import annotations

import math
import unittest

from modulator_pipeline_reference import ReferencePipeline, profile_config


def tone(frames: int, amplitude: float, bin_number: int) -> tuple[float, ...]:
    return tuple(amplitude * math.sin(2 * math.pi * bin_number * n / frames)
                 for n in range(frames))


class PipelineTests(unittest.TestCase):
    def test_both_profiles_emit_expected_ternary_symbol_count(self) -> None:
        for profile, osr in (("BDS4", 32), ("BDS8", 64)):
            pipeline = ReferencePipeline(profile_config(profile))
            result = pipeline.process(tone(512, 0.25, 9))
            self.assertEqual(result.pcm_frames_processed, 512)
            self.assertEqual(result.symbols_emitted, 512 * osr)
            self.assertEqual(len(result.modulator.symbols), 512 * osr)
            self.assertTrue(set(result.modulator.symbols) <= {-1, 0, 1})
            self.assertEqual(result.modulator.overload_count, 0)

    def test_pipeline_chunking_is_identical_to_contiguous(self) -> None:
        source = tone(1024, 0.35, 13)
        for profile in ("BDS4", "BDS8"):
            whole = ReferencePipeline(profile_config(profile))
            expected = whole.process(source).modulator.symbols
            chunked = ReferencePipeline(profile_config(profile))
            a = chunked.process(source[:127]).modulator.symbols
            b = chunked.process(source[127:640]).modulator.symbols
            c = chunked.process(source[640:]).modulator.symbols
            self.assertEqual(a + b + c, expected)

    def test_reset_reproduces_initial_pipeline(self) -> None:
        source = tone(256, 0.2, 7)
        for profile in ("BDS4", "BDS8"):
            pipeline = ReferencePipeline(profile_config(profile))
            first = pipeline.process(source).modulator.symbols
            pipeline.reset()
            second = pipeline.process(source).modulator.symbols
            self.assertEqual(first, second)


if __name__ == "__main__":
    unittest.main()
