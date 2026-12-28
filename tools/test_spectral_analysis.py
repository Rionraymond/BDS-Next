"""Regression tests for FFT normalization and coherent-tone measurements."""
from __future__ import annotations

import math
import unittest

from spectral_analysis import analyze_spectrum, measure_coherent_tone


class SpectralAnalysisTests(unittest.TestCase):
    def test_rectangular_coherent_tone_amplitude_and_rms(self) -> None:
        n, rate, bin_number, amplitude = 4096, 48000, 37, 0.4
        samples = tuple(amplitude * math.sin(2 * math.pi * bin_number * i / n)
                        for i in range(n))
        result = analyze_spectrum(samples, rate)
        self.assertAlmostEqual(result.amplitude_peak[bin_number], amplitude, places=12)
        self.assertAlmostEqual(result.input_rms, amplitude / math.sqrt(2), places=12)
        self.assertAlmostEqual(result.coherent_gain, 1.0, places=15)
        self.assertAlmostEqual(result.enbw_bins, 1.0, places=15)
        self.assertAlmostEqual(result.frequencies_hz[bin_number],
                               bin_number * rate / n, places=12)

    def test_one_sided_psd_integrates_to_mean_square(self) -> None:
        n, rate = 2048, 44100
        samples = tuple(0.3 * math.sin(2 * math.pi * 19 * i / n)
                        + 0.1 * math.cos(2 * math.pi * 71 * i / n)
                        for i in range(n))
        for window in ("rectangular", "hann"):
            result = analyze_spectrum(samples, rate, window)
            integrated = sum(result.psd_fs2_per_hz) * rate / n
            weighted_mean_square = (
                sum((x * w) ** 2 for x, w in zip(
                    samples,
                    (1.0 for _ in samples) if window == "rectangular" else
                    (0.5 - 0.5 * math.cos(2 * math.pi * i / (n - 1))
                     for i in range(n))
                )) /
                (n if window == "rectangular" else
                 sum((0.5 - 0.5 * math.cos(2 * math.pi * i / (n - 1))) ** 2
                     for i in range(n)))
            )
            self.assertAlmostEqual(integrated, weighted_mean_square, places=12)
        hann = analyze_spectrum(samples, rate, "hann")
        self.assertGreater(hann.enbw_bins, 1.0)
        self.assertAlmostEqual(hann.coherent_gain, 0.5, places=3)

    def test_dc_and_impulse_metrics(self) -> None:
        dc = analyze_spectrum((0.25,) * 1024, 48000)
        self.assertAlmostEqual(dc.dc_offset, 0.25, places=14)
        self.assertAlmostEqual(dc.amplitude_peak[0], 0.25, places=14)
        impulse = [0.0] * 1024
        impulse[512] = 0.8
        result = analyze_spectrum(impulse, 48000)
        self.assertAlmostEqual(result.input_peak, 0.8, places=14)
        self.assertAlmostEqual(result.input_rms, 0.8 / 32, places=14)

    def test_coherent_tone_thdn_is_near_numerical_floor(self) -> None:
        n, rate, k, amplitude = 4096, 96000, 43, 0.5
        samples = tuple(amplitude * math.sin(2 * math.pi * k * i / n)
                        for i in range(n))
        result = measure_coherent_tone(samples, rate, k, harmonics=5)
        self.assertAlmostEqual(result.fundamental_peak, amplitude, places=12)
        self.assertLess(result.thdn_ratio, 1e-12)

    def test_second_harmonic_is_counted_as_distortion(self) -> None:
        n, rate, k = 4096, 48000, 31
        samples = tuple(
            0.4 * math.sin(2 * math.pi * k * i / n)
            + 0.02 * math.sin(2 * math.pi * 2 * k * i / n)
            for i in range(n)
        )
        result = measure_coherent_tone(samples, rate, k, harmonics=1)
        self.assertAlmostEqual(result.fundamental_peak, 0.4, places=12)
        self.assertAlmostEqual(result.thdn_ratio, 0.05, places=10)

    def test_invalid_inputs_are_rejected(self) -> None:
        with self.assertRaises(ValueError):
            analyze_spectrum((0.0,) * 1000, 48000)
        with self.assertRaises(ValueError):
            analyze_spectrum((0.0, 1.0), 0)
        with self.assertRaises(ValueError):
            measure_coherent_tone((0.0,) * 1024, 48000, 0)


if __name__ == "__main__":
    unittest.main()
