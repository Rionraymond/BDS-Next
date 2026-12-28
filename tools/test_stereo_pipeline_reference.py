"""Tests for stereo state isolation, BDS ordering, and chunk continuity."""
from __future__ import annotations
import math
import unittest
from stereo_pipeline_reference import StereoReferencePipeline

def tone(frames: int, amplitude: float, bin_number: int) -> tuple[float, ...]:
    return tuple(amplitude * math.sin(2 * math.pi * bin_number * n / frames)
                 for n in range(frames))

class StereoPipelineTests(unittest.TestCase):
    def test_frame_channel_phase_order(self) -> None:
        frames = 24
        left = tuple(0.2 if n % 2 == 0 else -0.2 for n in range(frames))
        right = (0.0,) * frames
        for profile, osr in (("BDS4", 32), ("BDS8", 64)):
            result = StereoReferencePipeline(profile).process(left, right)
            self.assertEqual(len(result.interleaved_symbols), frames * 2 * osr)
            for frame in range(frames):
                base = frame * 2 * osr
                self.assertEqual(result.interleaved_symbols[base:base + osr],
                    result.left.modulator.symbols[frame * osr:(frame + 1) * osr])
                self.assertEqual(result.interleaved_symbols[base + osr:base + 2 * osr],
                    result.right.modulator.symbols[frame * osr:(frame + 1) * osr])

    def test_channel_states_are_independent(self) -> None:
        frames = 64
        result = StereoReferencePipeline("BDS4").process(tone(frames, .35, 7), (0.0,) * frames)
        self.assertNotEqual(result.left.modulator.symbols, result.right.modulator.symbols)
        self.assertEqual(result.right.modulator.symbol_zero, frames * 32)
        self.assertEqual(result.right.modulator.symbol_minus, 0)
        self.assertEqual(result.right.modulator.symbol_plus, 0)

    def test_stereo_chunked_matches_contiguous(self) -> None:
        left, right = tone(96, .2, 9), tone(96, .13, 5)
        for profile in ("BDS4", "BDS8"):
            whole = StereoReferencePipeline(profile).process(left, right)
            stream = StereoReferencePipeline(profile)
            a = stream.process(left[:1], right[:1])
            b = stream.process(left[1:37], right[1:37])
            c = stream.process(left[37:], right[37:])
            self.assertEqual(a.interleaved_symbols + b.interleaved_symbols + c.interleaved_symbols,
                             whole.interleaved_symbols)
            self.assertEqual(stream.frames_processed, len(left))
            self.assertEqual(stream.left.modulator.peak1, whole.left.modulator.peak_state_1)
            self.assertEqual(stream.right.modulator.peak1, whole.right.modulator.peak_state_1)

    def test_reset_reproduces_output(self) -> None:
        left, right = tone(32, .2, 3), tone(32, .1, 5)
        pipeline = StereoReferencePipeline("BDS8")
        first = pipeline.process(left, right).interleaved_symbols
        pipeline.reset()
        self.assertEqual(first, pipeline.process(left, right).interleaved_symbols)

    def test_mismatched_channel_lengths_rejected(self) -> None:
        with self.assertRaises(ValueError):
            StereoReferencePipeline("BDS4").process((0.0, .1), (0.0,))

if __name__ == "__main__":
    unittest.main()
