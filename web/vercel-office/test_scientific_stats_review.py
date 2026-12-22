"""Regression tests from the statistics-engine review.

Reference values are derived by hand (exact arithmetic) in each test; no
third-party statistics package is imported.
"""
import json
import math
import random
import unittest
from fractions import Fraction
from itertools import combinations
from unittest.mock import patch
import scientific_stats
from scientific_runtime import EngineProblem
from scientific_stats import analyze



def _fraction_paired_fit(x, y, method):
    """Pre-optimization reference: exact Fraction operations on each pair."""
    count = len(x)
    sum_x = sum_y = sum_xx = sum_yy = sum_xy = 0
    for a, b in zip(map(Fraction, x), map(Fraction, y)):
        sum_x += a
        sum_y += b
        sum_xx += a * a
        sum_yy += b * b
        sum_xy += a * b
    xx = count * sum_xx - sum_x * sum_x
    yy = count * sum_yy - sum_y * sum_y
    xy = count * sum_xy - sum_x * sum_y
    ratio = xy * xy / (xx * yy)
    r_squared = float(ratio)
    if ratio and r_squared < math.ldexp(1.0, -1022):
        exponent = (ratio.numerator.bit_length() - ratio.denominator.bit_length()) // 2
        r = math.ldexp(math.sqrt(float(ratio * (1 << (-2 * exponent)))), exponent)
    else:
        r = math.sqrt(r_squared)
    result = {"pearson_r": -r if xy < 0 else r}
    if method == "linear_regression":
        slope = xy / xx
        result.update(slope=float(slope), intercept=float((sum_y - slope * sum_x) / count),
                      r_squared=r_squared)
    return result


class ExactRankPermutationParity(unittest.TestCase):
    def test_bounded_distribution_matches_enumeration_with_ties(self):
        rng=random.Random(321)
        for total,n_x in [(8,4),(12,5),(16,8),(18,6),(24,4)]:
            for _ in range(4):
                values=[rng.choice([-1,0,0.0,math.ulp(0.0),10**90,10**90+1,3]) for _ in range(total)]
                ranks=[int(2*r) for r in scientific_stats.average_ranks(values)]
                observed=sum(ranks[:n_x])
                scores=[sum(group) for group in combinations(ranks,n_x)]
                lower=sum(v<=observed for v in scores)
                upper=sum(v>=observed for v in scores)
                result=scientific_stats.mann_whitney_u(values[:n_x],values[n_x:])
                self.assertEqual(result["permutations"],len(scores))
                self.assertEqual(result["p_value"],min(len(scores),2*min(lower,upper))/len(scores))
                self.assertEqual(result["u_statistic"],(observed-n_x*(n_x+1))/2)


class ExactPairedFitParityTests(unittest.TestCase):
    @staticmethod
    def outcome(function, *args):
        try:
            return json.dumps(function(*args), allow_nan=False)
        except (ArithmeticError, EngineProblem) as error:
            return type(error), str(error)

    def test_exact_fit_matches_fraction_reference(self):
        tiny = math.ulp(0.0)
        large = 1e90
        cases = [
            ([0, -0.0, tiny, -tiny], [tiny, 0, -tiny, 0.0]),
            ([-1, 1, 0, 0], [0, tiny, -1, 1]),
            ([-1, 1, 0, 0], [0, -tiny, -1, 1]),
            ([-1e100, 1e100, 0, 0], [0, -tiny, -tiny, tiny]),
            ([0, tiny, 2*tiny], [0, 1e100, 5e99]),
            ([large, math.nextafter(large, math.inf), math.nextafter(large, -math.inf)],
             [large, math.nextafter(large, math.inf), math.nextafter(large, -math.inf)]),
            ([10**90, 10**90 + 1, 10**90 + 2], [0, 1, 2]),
            ([-1, 1, 0, 0], [0, 0, -1, 1]),
            ([large + i*1e80 for i in range(10000)], [large - i*2e80 for i in range(10000)]),
        ]
        rng = random.Random(83112)

        def axis(n):
            return [rng.randint(-10**90, 10**90) if rng.randrange(4) == 0
                    else math.ldexp(rng.uniform(-1, 1), rng.randint(-1074, 330))
                    for _ in range(n)]

        for _ in range(160):
            size = rng.randrange(3, 64)
            cases.append((axis(size), axis(size)))

        for index, (x, y) in enumerate(cases):
            for method in ("pearson", "linear_regression"):
                with self.subTest(case=index, method=method):
                    # Compare direct exact kernel, including signed-zero JSON.
                    self.assertEqual(self.outcome(_fraction_paired_fit, x, y, method),
                                     self.outcome(scientific_stats._exact_paired_fit, x, y, method))
                    data = {"method": method, "values": x, "paired_values": y}
                    with patch.object(scientific_stats, "_exact_paired_fit", _fraction_paired_fit):
                        expected = self.outcome(analyze, data)
                    self.assertEqual(expected, self.outcome(analyze, data))

    def test_public_validation_is_unchanged(self):
        for x, y in (([True, 1, 2], [1, 2, 3]), ([math.inf, 1, 2], [1, 2, 3]),
                     ([math.nan, 1, 2], [1, 2, 3]), ([1e101, 2, 3], [1, 2, 3]),
                     ([1, 2, 3], [1, 2]), ([1, 1, 1], [1, 2, 3])):
            data = {"method": "linear_regression", "values": x, "paired_values": y}
            with self.subTest(x=x, y=y), self.assertRaises(EngineProblem):
                analyze(data)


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
