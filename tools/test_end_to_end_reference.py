"""Tests for the complete experimental stereo reference chain."""
from __future__ import annotations
import math
import unittest
from end_to_end_reference import StereoEndToEndReference

def tone(frames: int, amplitude: float, bin_number: int) -> tuple[float, ...]:
    return tuple(amplitude * math.sin(2 * math.pi * bin_number * n / frames)
                 for n in range(frames))

class EndToEndTests(unittest.TestCase):
    def test_both_profiles_return_stereo_pcm_frame_count(self):
        for profile, rate in (("BDS4", 44100), ("BDS8", 48000)):
            with self.subTest(profile=profile):
                pipeline = StereoEndToEndReference(profile, rate)
                frames = 128
                result = pipeline.process(tone(frames, .2, 7),
                                          tone(frames, .13, 5))
                self.assertEqual(len(result.left_pcm), frames)
                self.assertEqual(len(result.right_pcm), frames)
                self.assertEqual(result.input_frames_processed, frames)
                self.assertGreater(pipeline.filter_delay_input_samples, 0.0)
                self.assertEqual(len(result.encoded.interleaved_symbols),
                                 frames * 2 * pipeline.encoder.osr)
                self.assertTrue(all(math.isfinite(x)
                                    for x in result.left_pcm + result.right_pcm))
                self.assertEqual(result.encoded.left.modulator.overload_count, 0)
                self.assertEqual(result.encoded.right.modulator.overload_count, 0)

    def test_chunked_chain_matches_contiguous(self):
        left, right = tone(192, .2, 9), tone(192, .12, 7)
        for profile in ("BDS4", "BDS8"):
            whole = StereoEndToEndReference(profile).process(left, right)
            stream = StereoEndToEndReference(profile)
            a = stream.process(left[:17], right[:17])
            b = stream.process(left[17:101], right[17:101])
            c = stream.process(left[101:], right[101:])
            self.assertEqual(a.left_pcm + b.left_pcm + c.left_pcm,
                             whole.left_pcm)
            self.assertEqual(a.right_pcm + b.right_pcm + c.right_pcm,
                             whole.right_pcm)
            self.assertEqual(c.input_frames_processed, 192)

    def test_mismatched_stereo_input_lengths_rejected(self):
        pipeline = StereoEndToEndReference("BDS4")
        with self.assertRaises(ValueError):
            pipeline.process((0.0, 0.1), (0.0,))

    def test_reset_reproduces_initial_chain_output(self):
        left, right = tone(64, .15, 3), tone(64, .1, 5)
        pipeline = StereoEndToEndReference("BDS8")
        first = pipeline.process(left, right)
        pipeline.reset()
        second = pipeline.process(left, right)
        self.assertEqual(first.left_pcm, second.left_pcm)
        self.assertEqual(first.right_pcm, second.right_pcm)

if __name__ == "__main__":
    unittest.main()
