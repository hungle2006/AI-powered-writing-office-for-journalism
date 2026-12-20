"""Regression tests from the statistics-engine review.

Reference values are derived by hand (exact arithmetic) in each test; no
third-party statistics package is imported.
"""
import unittest
from scientific_runtime import EngineProblem
from scientific_stats import analyze


class StatisticsReviewRegressionTests(unittest.TestCase):
    def test_pearson_and_regression_stay_in_mathematical_range(self):
        # Typed decimals with y = 0.3 x exactly, so the true |r| is 1.
        # Binary rounding in the correlation sums previously produced
        # pearson_r 1.0000000000000002 and r_squared 1.0000000000000004.
        x = [0.8, -0.7, -0.1, 0.1, -0.2, 0.7]
        y = [0.24, -0.21, -0.03, 0.03, -0.06, 0.21]
        for sign in (1, -1):
            for method in ("pearson", "linear_regression"):
                with self.subTest(method=method, sign=sign):
                    result = analyze({"method": method, "values": x, "paired_values": [sign * v for v in y]})
                    self.assertLessEqual(abs(result["pearson_r"]), 1.0)
                    self.assertAlmostEqual(result["pearson_r"], sign * 1.0, places=15)
                    if method == "linear_regression":
                        self.assertLessEqual(result["r_squared"], 1.0)
                        self.assertGreaterEqual(result["r_squared"], 0.0)

    def test_levene_refuses_decimal_groups_with_constant_median_deviations(self):
        # Each group holds two values in equal numbers, so every absolute
        # deviation from the median is exactly half their gap (also in
        # exact binary arithmetic): zero within-group variation. The scaled
        # integer tables are refused; float rounding of the midpoint made the
        # decimal tables report F = 9.16e30 (p = 8.8e-92) and F = 3.0.
        for groups in ([[1, 1, 3, 3], [5, 5, 9, 9]],
                       [[0.1, 0.1, 0.3, 0.3], [0.5, 0.5, 0.9, 0.9]],
                       [[0.1, 0.1, 0.3, 0.3], [0.5, 0.5, 0.7, 0.7]],
                       [[0.1, 0.3, 0.1, 0.3, 0.1, 0.3], [1.1, 1.1, 1.1], [2.2, 2.6, 2.6, 2.2]]):
            with self.subTest(groups=groups):
                with self.assertRaisesRegex(EngineProblem, "Zero within-group variation"):
                    analyze({"method": "levene_median", "groups": groups})
        # Ordinary variation is unaffected: one group with genuine spread of
        # its deviations. Deviations {0.1,0.1,0.1,0.1} and {0.3,0.1,0.1,0.3};
        # means 0.1 and 0.2, SSB = 0.02, SSW = 0.04, F = 0.02 / (0.04 / 6).
        result = analyze({"method": "levene_median", "groups": [[0.1, 0.1, 0.3, 0.3], [0.5, 0.7, 0.9, 1.1]]})
        self.assertAlmostEqual(result["f"], 3.0, places=12)

    def test_paired_t_refuses_typed_decimal_differences_that_are_all_equal(self):
        # Every pair rises by exactly 1.50 (or 0.1) as typed, so the sample SD
        # of the differences is zero and t is undefined, as for the integer
        # case. Binary subtraction made them differ by ~1e-16 and the test
        # reported t = 3.4e15, p = 5.7e-47. The signed-rank test already
        # treats the same differences as exact ties.
        cases = (([1, 2, 3], [2, 3, 4]),
                 ([0.1, 0.2, 0.3], [0.2, 0.3, 0.4]),
                 ([19.99, 24.99, 9.99, 14.99], [21.49, 26.49, 11.49, 16.49]))
        for x, y in cases:
            with self.subTest(x=x, y=y):
                with self.assertRaisesRegex(EngineProblem, "Zero or invalid standard error"):
                    analyze({"method": "paired_t", "values": x, "paired_values": y})
        # A genuine spread keeps the ordinary result: differences 0.1, 0.1, 0.4
        # have mean 0.2, SD sqrt(0.03), t = 0.2 / (sqrt(0.03) / sqrt(3)) = 2.
        result = analyze({"method": "paired_t", "values": [0.1, 0.2, 0.3], "paired_values": [0.2, 0.3, 0.7]})
        self.assertAlmostEqual(result["t"], 2.0, places=12)
        self.assertEqual(result["df"], 2)
        # Two-sided t(2) tail at 2: 1 - 2 / sqrt(6).
        self.assertAlmostEqual(result["p_value"], 1 - 2 / 6 ** 0.5, places=12)


if __name__ == "__main__":
    unittest.main()
