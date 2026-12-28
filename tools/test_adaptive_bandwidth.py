"""Tests for source-rate and source-cutoff adaptive FIR design."""
from __future__ import annotations
import unittest
from fir_design import design_interpolator_for_rate

class AdaptiveBandwidthTests(unittest.TestCase):
    def test_default_tracks_full_source_nyquist_not_20khz(self):
        cases=((32,44100,22050),(32,96000,48000),(64,192000,96000),
               (64,384000,192000),(64,768000,384000),(64,1536000,768000))
        for osr,rate,expected in cases:
            with self.subTest(rate=rate):
                c=design_interpolator_for_rate(osr,rate)
                self.assertEqual(c.source_cutoff_hz,expected)
                self.assertAlmostEqual(c.passband_edge_input_nyquist,1.0)
                self.assertGreater(c.stopband_edge_input_nyquist,1.0)
                self.assertAlmostEqual(c.dc_gain,osr,places=10)
                self.assertLess(c.symmetry_error,1e-12)

    def test_explicit_source_cutoff_is_respected(self):
        c=design_interpolator_for_rate(64,192000,source_cutoff_hz=30000,
                                       transition_hz=6000)
        self.assertEqual(c.source_cutoff_hz,30000)
        self.assertEqual(c.transition_hz,6000)
        self.assertAlmostEqual(c.passband_edge_input_nyquist,30000/96000)
        self.assertAlmostEqual(c.stopband_edge_input_nyquist,36000/96000)

    def test_rejects_cutoff_above_source_nyquist(self):
        with self.assertRaises(ValueError):
            design_interpolator_for_rate(32,44100,source_cutoff_hz=24000)

    def test_rejects_invalid_transition(self):
        with self.assertRaises(ValueError):
            design_interpolator_for_rate(32,44100,transition_hz=0)

if __name__=="__main__":
    unittest.main()
