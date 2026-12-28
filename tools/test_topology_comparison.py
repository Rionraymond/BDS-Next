"""Regression tests for alternate feedback topology plumbing and measurements."""
from __future__ import annotations
import math
import unittest
from unittest.mock import patch
import measure_topology_comparison as topology
from modulator_candidate import (BDS4_CANDIDATE,BDS8_CANDIDATE,
    BDS4_EF1_CANDIDATE,BDS8_EF1_CANDIDATE,BDS8_EF2_LEAK_099,BDS8_EF2_ADAPTIVE_LEAK,TernaryModulator)
from measure_topology_comparison import run_matrix
from stereo_pipeline_reference import StereoReferencePipeline

class TopologyComparisonTests(unittest.TestCase):
    def test_first_order_candidates_are_profile_matched(self):
        self.assertEqual((BDS4_EF1_CANDIDATE.osr,BDS4_EF1_CANDIDATE.feedback_1,
                          BDS4_EF1_CANDIDATE.feedback_2),(32,1.0,0.0))
        self.assertEqual((BDS8_EF1_CANDIDATE.osr,BDS8_EF1_CANDIDATE.feedback_1,
                          BDS8_EF1_CANDIDATE.feedback_2),(64,1.0,0.0))
        self.assertEqual((BDS8_EF2_LEAK_099.osr,BDS8_EF2_LEAK_099.feedback_1,
                          BDS8_EF2_LEAK_099.feedback_2),(64,1.99,-0.99))
        self.assertEqual(BDS8_EF2_ADAPTIVE_LEAK.adaptive_leak,(0.99,0.875,0.01,0.10))
    def test_adaptive_leak_matches_low_level_and_high_level_fixed_endpoints(self):
        low = (0.001,) * 4096
        high = (0.95,) * 4096
        adaptive = TernaryModulator(BDS8_EF2_ADAPTIVE_LEAK)
        low_result = adaptive.process(low)
        adaptive.reset()
        high_result = adaptive.process(high)
        self.assertEqual(low_result.symbols, TernaryModulator(BDS8_EF2_LEAK_099).process(low).symbols)
        self.assertEqual(high_result.symbols, TernaryModulator(BDS8_CANDIDATE).process(high).symbols)

    def test_first_order_tracks_small_dc_without_overload(self):
        for config in (BDS4_EF1_CANDIDATE,BDS8_EF1_CANDIDATE):
            result=TernaryModulator(config).process((0.001,)*32768)
            self.assertGreater(result.symbol_plus,0)
            self.assertEqual(result.overload_count,0)
            self.assertLess(abs(result.symbol_mean-0.001),0.01)
    def test_config_override_preserves_profile_and_stereo_isolation(self):
        p=StereoReferencePipeline("BDS4",44100,config_override=BDS4_EF1_CANDIDATE)
        r=p.process((0.001,)*8,(0.0,)*8)
        self.assertEqual(len(r.left.modulator.symbols),8*32)
        self.assertEqual(r.right.modulator.symbol_zero,8*32)
    def test_reconstructed_topology_matrix_geometry_and_finite_results(self):
        def fake_case(profile, rate, bin_number, amplitude, frames, warmup,
                      candidate, left_phase_rad=0.0, right_phase_rad=0.37):
            def channel(tracked):
                return {"fundamental_peak": 0.0 if not tracked else amplitude,
                        "gain_db": -6000.0 if not tracked else 0.0,
                        "thdn_db": float("-inf") if tracked else float("inf"),
                        "residual_rms": 0.0,
                        "in_band_residual_db_relative_to_fundamental": float("-inf"),
                        "above_cutoff_residual_db_relative_to_fundamental": float("-inf")}
            return {"profile": profile, "candidate": candidate.name,
                    "left_phase_rad": left_phase_rad, "right_phase_rad": right_phase_rad,
                    "input_peak": amplitude, "left": channel(left_phase_rad != 0.0),
                    "right": channel(True), "overload_count_left": 0,
                    "overload_count_right": 0}
        with patch.object(topology, "run_case", side_effect=fake_case):
            report=run_matrix(256,32)
        self.assertEqual(report["case_count"],288)
        self.assertEqual(len(report["left_phase_radians"]),4)
        self.assertEqual(len(report["group_summaries"]),6)
        for case in report["cases"]:
            self.assertTrue(case["candidate"].startswith("BDS"))
            self.assertTrue(any(math.isclose(case["left_phase_rad"], phase)
                                for phase in report["left_phase_radians"]))
            for channel_name, valid_key in (("left", "left_tracking_valid"),
                                            ("right", "right_tracking_valid")):
                channel=case[channel_name]
                self.assertGreaterEqual(channel["fundamental_peak"],0.0)
                if case[valid_key]:
                    self.assertIsNotNone(channel["gain_db"])
                    self.assertTrue(math.isfinite(channel["gain_db"]))
                    for metric in ("thdn_db",
                                   "in_band_residual_db_relative_to_fundamental",
                                   "above_cutoff_residual_db_relative_to_fundamental"):
                        if channel[metric] is not None:
                            self.assertTrue(math.isfinite(channel[metric]))
                else:
                    for metric in ("gain_db", "thdn_db",
                                   "in_band_residual_db_relative_to_fundamental",
                                   "above_cutoff_residual_db_relative_to_fundamental"):
                        self.assertIsNone(channel[metric])
            self.assertEqual(case["overload_count_left"],0)
            self.assertEqual(case["overload_count_right"],0)
        for summary in report["group_summaries"]:
            self.assertEqual(summary["case_count"],48)
            self.assertLessEqual(summary["left_tracking_valid_count"],48)
            self.assertLessEqual(summary["right_tracking_valid_count"],48)

    def test_nonfinite_relative_metrics_become_json_null(self):
        channel={"fundamental_peak":0.01,"gain_db":0.0,"thdn_db":float("-inf"),
                 "in_band_residual_db_relative_to_fundamental":float("-inf"),
                 "above_cutoff_residual_db_relative_to_fundamental":float("inf")}
        topology._normalize_channel_metrics(channel)
        self.assertEqual(channel["gain_db"],0.0)
        self.assertIsNone(channel["thdn_db"])
        self.assertIsNone(channel["in_band_residual_db_relative_to_fundamental"])
        self.assertIsNone(channel["above_cutoff_residual_db_relative_to_fundamental"])

if __name__=="__main__": unittest.main()
