import unittest
from measure_leak_step_sweep import run_matrix


class LeakStepSweepTests(unittest.TestCase):
    def test_all_candidates_have_finite_step_diagnostics(self):
        result = run_matrix(256, 128)
        self.assertEqual(result["case_count"], 8)
        self.assertEqual(len(result["cases"]), 8)
        for case in result["cases"]:
            self.assertTrue(case["left"]["all_finite"])
            self.assertTrue(case["right"]["all_finite"])
            self.assertGreaterEqual(case["overload_count_left"], 0)
            self.assertGreaterEqual(case["overload_count_right"], 0)
            self.assertTrue(case["left"]["peak_4x_estimate"] >= 0)
            self.assertTrue(case["right"]["peak_4x_estimate"] >= 0)


if __name__ == "__main__":
    unittest.main()
