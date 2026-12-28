"""Regression tests for experimental ternary FIR reconstruction."""
from __future__ import annotations
import unittest
from reconstruction_reference import TernaryReconstructor

class ReconstructionTests(unittest.TestCase):
    def test_default_transition_ends_at_source_nyquist(self):
        for osr in (32, 64):
            recon = TernaryReconstructor(osr, 48000)
            self.assertAlmostEqual(recon.source_cutoff_hz, 21600.0)
            self.assertAlmostEqual(recon.stopband_edge_hz, 24000.0)
            self.assertAlmostEqual(recon.dc_gain, 1.0, places=10)
            self.assertLess(recon.passband_ripple_db, 0.01)
            self.assertGreaterEqual(recon.stopband_attenuation_db, 79.5)
            self.assertGreaterEqual(recon.source_cutoff_hz, 20000.0)
            self.assertGreaterEqual(recon.group_delay_input_samples, 0.0)

    def test_sub_44100_rate_uses_relative_transition(self):
        recon = TernaryReconstructor(64, 40000)
        self.assertAlmostEqual(recon.source_cutoff_hz, 18000.0)
        self.assertAlmostEqual(recon.stopband_edge_hz, 20000.0)

    def test_44100_hz_keeps_20khz_passband(self):
        recon = TernaryReconstructor(32, 44100)
        self.assertAlmostEqual(recon.source_cutoff_hz, 20000.0)
        self.assertAlmostEqual(recon.stopband_edge_hz, 22050.0)

    def test_explicit_source_cutoff_and_transition(self):
        recon = TernaryReconstructor(64, 96000, 40000, 8000)
        self.assertEqual(recon.source_cutoff_hz, 40000)
        self.assertEqual(recon.stopband_edge_hz, 48000)

    def test_rejects_transition_that_crosses_nyquist(self):
        with self.assertRaises(ValueError):
            TernaryReconstructor(32, 44100, 21000, 2000)

    def test_rejects_cutoff_at_nyquist(self):
        with self.assertRaises(ValueError):
            TernaryReconstructor(32, 44100, 22050, 1)

    def test_dc_converges_to_unity_gain_and_counts_outputs(self):
        recon = TernaryReconstructor(32, 48000)
        result = recon.process((1,) * 32_000)
        self.assertEqual(len(result.samples), 1000)
        self.assertAlmostEqual(result.samples[-1], 1.0, delta=0.002)

    def test_chunked_processing_matches_contiguous(self):
        source = tuple(1 if (i // 37) % 2 else -1 for i in range(12_345))
        whole = TernaryReconstructor(32, 48000).process(source).samples
        stream = TernaryReconstructor(32, 48000)
        pieces = (stream.process(source[:13]).samples
                  + stream.process(source[13:4097]).samples
                  + stream.process(source[4097:]).samples)
        self.assertEqual(pieces, whole)

    def test_reset_reproduces_initial_output(self):
        source = (0, 1, -1, 0) * 2048
        recon = TernaryReconstructor(64, 96000)
        first = recon.process(source).samples
        recon.reset()
        self.assertEqual(first, recon.process(source).samples)


    def test_flush_emits_complete_fir_tail_and_is_idempotent(self):
        recon = TernaryReconstructor(32, 48000)
        first = recon.process((1,) + (0,) * 31)
        tail = recon.flush()
        self.assertGreater(len(first.samples) + len(tail.samples), len(first.samples))
        flush_symbols = len(recon.taps) - 1
        def emitted_frames(symbol_count):
            if symbol_count <= recon.decimation_phase:
                return 0
            return ((symbol_count - 1 - recon.decimation_phase) // 32) + 1
        expected_tail_frames = emitted_frames(32 + flush_symbols) - emitted_frames(32)
        self.assertEqual(len(tail.samples), expected_tail_frames)
        self.assertLess(abs(tail.samples[-1]), 1e-12)
        again = recon.flush()
        self.assertEqual(again.samples, ())
        with self.assertRaises(RuntimeError):
            recon.process((0,))
        recon.reset()
        self.assertEqual(recon.process((0,) * 32).output_frames_emitted, 1)

    def test_rejects_non_ternary_or_non_finite_input(self):
        recon = TernaryReconstructor(32, 48000)
        with self.assertRaises(ValueError):
            recon.process((0, 0.25))
        with self.assertRaises(ValueError):
            recon.process((float("nan"),))

if __name__ == "__main__":
    unittest.main()
