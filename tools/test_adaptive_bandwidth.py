"""Tests for source-rate and source-cutoff adaptive FIR design."""
from __future__ import annotations
import unittest
from fir_design import design_interpolator_for_rate

class AdaptiveBandwidthTests(unittest.TestCase):
    def test_default_adapts_passband_and_finishes_transition_at_nyquist(self):
        cases=((32,44100,20000),(32,96000,43200),(64,192000,86400),
               (64,384000,172800),(64,768000,345600),(64,1536000,691200))
        for osr,rate,expected in cases:
            with self.subTest(rate=rate):
                c=design_interpolator_for_rate(osr,rate)
                self.assertEqual(c.source_cutoff_hz,expected)
                self.assertLess(c.passband_edge_input_nyquist,1.0)
                self.assertAlmostEqual(c.stopband_edge_input_nyquist,1.0)
                self.assertAlmostEqual(c.dc_gain,osr,places=10)
                self.assertLess(c.symmetry_error,1e-12)
                self.assertLess(c.passband_ripple_db,0.01)
                self.assertGreaterEqual(c.stopband_attenuation_db,79.5)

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

    def test_sub_44100_rates_use_reasonable_relative_transition(self):
        c=design_interpolator_for_rate(64,40000)
        self.assertAlmostEqual(c.source_cutoff_hz,18000.0)
        self.assertAlmostEqual(c.transition_hz,2000.0)

    def test_44100_hz_retains_20khz_passband(self):
        c=design_interpolator_for_rate(32,44100)
        self.assertAlmostEqual(c.source_cutoff_hz,20000.0)
        self.assertAlmostEqual(c.stopband_edge_input_nyquist,1.0)

    def test_rejects_transition_past_source_nyquist(self):
        with self.assertRaises(ValueError):
            design_interpolator_for_rate(32,44100,source_cutoff_hz=21000,
                                         transition_hz=2000)

    def test_rejects_invalid_transition(self):
        with self.assertRaises(ValueError):
            design_interpolator_for_rate(32,44100,transition_hz=0)

if __name__=="__main__":
    unittest.main()
