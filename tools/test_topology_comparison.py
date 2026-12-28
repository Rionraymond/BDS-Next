"""Regression tests for alternate feedback topology plumbing and measurements."""
from __future__ import annotations
import math
import unittest
from modulator_candidate import (BDS4_CANDIDATE,BDS8_CANDIDATE,
    BDS4_EF1_CANDIDATE,BDS8_EF1_CANDIDATE,TernaryModulator)
from measure_topology_comparison import run_matrix
from stereo_pipeline_reference import StereoReferencePipeline

class TopologyComparisonTests(unittest.TestCase):
    def test_first_order_candidates_are_profile_matched(self):
        self.assertEqual((BDS4_EF1_CANDIDATE.osr,BDS4_EF1_CANDIDATE.feedback_1,
                          BDS4_EF1_CANDIDATE.feedback_2),(32,1.0,0.0))
        self.assertEqual((BDS8_EF1_CANDIDATE.osr,BDS8_EF1_CANDIDATE.feedback_1,
                          BDS8_EF1_CANDIDATE.feedback_2),(64,1.0,0.0))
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
        report=run_matrix(256,32)
        self.assertEqual(report["case_count"],192)
        self.assertEqual(len(report["left_phase_radians"]),4)
        self.assertEqual(len(report["group_summaries"]),4)
        for case in report["cases"]:
            self.assertTrue(case["candidate"].endswith(("-A", "-B", "-X")))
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

if __name__=="__main__": unittest.main()
