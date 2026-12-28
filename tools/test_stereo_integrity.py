import math
import unittest
from measure_stereo_integrity import run_matrix

class StereoIntegrityTests(unittest.TestCase):
    def test_stereo_matrix_has_zero_crosstalk_and_chunk_symmetry(self):
        result = run_matrix(512, 512)
        self.assertEqual(result["case_count"], 2)
        for case in result["cases"]:
            self.assertTrue(case["all_finite"])
            self.assertTrue(case["left_to_right_crosstalk_exact_zero"])
            self.assertTrue(case["right_to_left_crosstalk_exact_zero"])
            self.assertEqual(case["max_channel_swap_error"], 0.0)
            self.assertEqual(case["max_chunk_continuity_error"], 0.0)
            self.assertTrue(math.isfinite(case["channel_balance_db"]))

if __name__ == "__main__":
    unittest.main()
