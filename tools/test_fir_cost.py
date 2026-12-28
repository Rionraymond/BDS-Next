import unittest

from fir_cost import estimate_cost


class FirCostTests(unittest.TestCase):
    def test_candidate_geometry_and_cost_scale_with_pcm_rate(self):
        low = estimate_cost(32, 44100, 2)
        high = estimate_cost(32, 88200, 2)
        self.assertEqual(low.tap_count, 1607)
        self.assertEqual(low.tap_count, high.tap_count)
        self.assertEqual(high.macs_per_second, 2 * low.macs_per_second)
        self.assertEqual(low.macs_per_input_frame_per_channel, low.tap_count)
        self.assertEqual(low.history_samples_per_channel, 50)

    def test_osr64_is_independently_designed_and_more_expensive(self):
        bds4 = estimate_cost(32, 48000, 2)
        bds8 = estimate_cost(64, 48000, 2)
        self.assertEqual(bds8.tap_count, 3211)
        self.assertGreater(bds8.tap_count, bds4.tap_count)
        self.assertAlmostEqual(bds8.group_delay_seconds, bds4.group_delay_seconds, places=12)
        self.assertEqual(bds8.output_samples_per_second, 2 * bds4.output_samples_per_second)

    def test_rejects_invalid_geometry(self):
        for args in ((16, 48000), (32, 0), (32, 48000, 0), (32, 48000.0)):
            with self.assertRaises(ValueError):
                estimate_cost(*args)


if __name__ == "__main__":
    unittest.main()
