"""Regression tests for FFT normalization and coherent-tone measurements."""
from __future__ import annotations
import math
import unittest
from spectral_analysis import (analyze_spectrum, measure_coherent_tone,\n                               measure_coherent_band_residual)

class SpectralAnalysisTests(unittest.TestCase):
    def test_coherent_tone_amplitude_rms(self):
        n,fs,k,a=4096,48000,37,0.4
        x=tuple(a*math.sin(2*math.pi*k*i/n) for i in range(n))
        r=analyze_spectrum(x,fs)
        self.assertAlmostEqual(r.amplitude_peak[k],a,places=12)
        self.assertAlmostEqual(r.input_rms,a/math.sqrt(2),places=12)
        self.assertAlmostEqual(r.coherent_gain,1,places=15)
        self.assertAlmostEqual(r.enbw_bins,1,places=15)
    def test_psd_integrates_to_windowed_mean_square(self):
        n,fs=2048,44100
        x=tuple(.3*math.sin(2*math.pi*19*i/n)+.1*math.cos(2*math.pi*71*i/n) for i in range(n))
        for win in ("rectangular","hann"):
            r=analyze_spectrum(x,fs,win)
            integrated=sum(r.psd_fs2_per_hz)*fs/n
            w=(1.0,)*n if win=="rectangular" else tuple(.5-.5*math.cos(2*math.pi*i/(n-1)) for i in range(n))
            expected=sum((v*q)**2 for v,q in zip(x,w))/sum(q*q for q in w)
            self.assertAlmostEqual(integrated,expected,places=12)
    def test_dc_and_impulse(self):
        r=analyze_spectrum((.25,)*1024,48000)
        self.assertAlmostEqual(r.dc_offset,.25,places=14)
        impulse=[0.0]*1024; impulse[512]=.8
        r=analyze_spectrum(impulse,48000)
        self.assertAlmostEqual(r.input_peak,.8,places=14)
        self.assertAlmostEqual(r.input_rms,.8/32,places=14)
    def test_pure_tone_thdn_floor(self):
        n,fs,k,a=4096,96000,43,.5
        x=tuple(a*math.sin(2*math.pi*k*i/n) for i in range(n))
        r=measure_coherent_tone(x,fs,k)
        self.assertAlmostEqual(r.fundamental_peak,a,places=12)
        self.assertLess(r.thdn_ratio,1e-12)
    def test_second_harmonic_is_in_thdn_residual(self):
        n,fs,k=4096,48000,31
        x=tuple(.4*math.sin(2*math.pi*k*i/n)+.02*math.sin(2*math.pi*2*k*i/n) for i in range(n))
        r=measure_coherent_tone(x,fs,k)
        self.assertAlmostEqual(r.thdn_ratio,.05,places=10)
    def test_guard_bins_only_remove_fundamental_leakage(self):
        n,fs,k=2048,48000,21
        x=tuple(.4*math.sin(2*math.pi*k*i/n)+.02*math.sin(2*math.pi*2*k*i/n) for i in range(n))
        r=measure_coherent_tone(x,fs,k,guard_bins=1)
        self.assertAlmostEqual(r.thdn_ratio,.05,places=10)
    def test_band_residual_partitions_in_band_and_upper_harmonics(self):
        n, fs, fundamental = 1024, 48000, 10
        split_bin = 50
        x = tuple(.4*math.sin(2*math.pi*fundamental*i/n)
                  + .02*math.sin(2*math.pi*20*i/n)
                  + .01*math.sin(2*math.pi*100*i/n)
                  for i in range(n))
        result = measure_coherent_band_residual(
            x, fs, fundamental, split_bin*fs/n, low_hz=1.0)
        self.assertAlmostEqual(result.low_band_rms, .02/math.sqrt(2), places=12)
        self.assertAlmostEqual(result.upper_band_rms, .01/math.sqrt(2), places=12)
        self.assertAlmostEqual(result.split_hz, split_bin*fs/n, places=12)

    def test_band_residual_rejects_invalid_ranges(self):
        x = tuple(.2*math.sin(2*math.pi*13*i/1024) for i in range(1024))
        with self.assertRaises(ValueError):
            measure_coherent_band_residual(x, 48000, 13, 0)
        with self.assertRaises(ValueError):
            measure_coherent_band_residual(x, 48000, 13, 30000)

    def test_invalid_inputs(self):
        with self.assertRaises(ValueError): analyze_spectrum((0.0,)*1000,48000)
        with self.assertRaises(ValueError): analyze_spectrum((0.0,1.0),0)
        with self.assertRaises(ValueError): measure_coherent_tone((0.0,)*1024,48000,0)

if __name__=="__main__": unittest.main()
