"""Coherent-tone smoke measurements for the experimental full-chain reference."""
from __future__ import annotations
import math
import unittest
from end_to_end_reference import StereoEndToEndReference
from spectral_analysis import measure_coherent_tone

class EndToEndSpectralTests(unittest.TestCase):
    def test_coherent_tone_measurement_is_finite_for_both_profiles(self):
        frames = 512
        warmup = 256
        amplitude = 0.2
        for profile, rate in (("BDS4", 44100), ("BDS8", 48000)):
            with self.subTest(profile=profile):
                bin_number = 91
                total = warmup + frames
                source = tuple(amplitude * math.sin(
                    2 * math.pi * bin_number * n / frames) for n in range(total))
                pipeline = StereoEndToEndReference(profile, rate)
                result = pipeline.process(source, source)
                measured = result.left_pcm[warmup:]
                tone = measure_coherent_tone(measured, rate, bin_number)
                self.assertTrue(math.isfinite(tone.fundamental_peak))
                self.assertTrue(math.isfinite(tone.residual_rms))
                self.assertTrue(math.isfinite(tone.thdn_ratio))
                self.assertGreater(tone.fundamental_peak, 0.0)
                self.assertEqual(result.encoded.left.modulator.overload_count, 0)
                self.assertEqual(result.encoded.right.modulator.overload_count, 0)

if __name__ == "__main__":
    unittest.main()
