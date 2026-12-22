"""Bounded scientific statistics; mpmath for distribution tails, no LLM."""
import math,statistics
from fractions import Fraction
from itertools import combinations
from scientific_runtime import require
def sample(values):
    require(isinstance(values,list) and 2<=len(values)<=10000 and all(type(v) in (int,float) and abs(v)<=1e100 and math.isfinite(v) for v in values),"Invalid sample")
    return values
# Explicit method selection. No automatic significance-test selection.
ADDITIONAL_METHODS = ("spearman", "fisher_exact", "cohen_d", "holm", "benjamini_hochberg", "mann_whitney_u", "wilcoxon_signed_rank")

def average_ranks(values):
    """One-based average ranks, with tied values sharing their rank."""
    ordered = sorted(range(len(values)), key=values.__getitem__)
    ranks = [0.0] * len(values)
    lo = 0
    while lo < len(ordered):
        hi = lo + 1
        while hi < len(ordered) and values[ordered[hi]] == values[ordered[lo]]:
            hi += 1
        rank = (lo + 1 + hi) / 2
        for i in ordered[lo:hi]:
            ranks[i] = rank
        lo = hi
    return ranks

def fisher_exact(groups):
    """Two-sided probability ordering, using exact integer hypergeometric weights."""
    require(isinstance(groups, list) and len(groups) == 2 and all(
        isinstance(row, list) and len(row) == 2 and
        all(type(v) is int and 0 <= v <= 1000 for v in row) for row in groups),
        "Fisher exact requires a 2 by 2 integer count table")
    (a, b), (c, d) = groups
    row1, row2, col1, col2 = a+b, c+d, a+c, b+d
    total = row1 + row2
    require(min(row1, row2, col1, col2) > 0 and total <= 1000,
            "Fisher exact requires positive margins and at most 1000 observations")
    denominator = math.comb(total, row1)
    observed = math.comb(col1, a) * math.comb(col2, row1-a)
    lo, hi = max(0, row1-col2), min(row1, col1)
    weight = math.comb(col1, lo) * math.comb(col2, row1-lo)
    numerator = 0
    for k in range(lo, hi+1):
        if weight <= observed:
            numerator += weight
        if k < hi:
            # Adjacent hypergeometric weights have this exact integer ratio.
            weight = weight * (col1-k) * (row1-k) // ((k+1) * (col2-row1+k+1))
    return {"method":"fisher_exact_two_sided", "n":total, "p_value":numerator/denominator,
            "limitation":"Two-sided probability ordering, conditional on fixed margins. Requires independent observations and prespecified categories; not evidence of causality."}

def adjust_p_values(values, method):
    require(isinstance(values, list) and 1 <= len(values) <= 1000 and all(
        type(v) in (int, float) and 0 <= v <= 1 for v in values),
        "Provide 1 to 1000 finite p-values in [0, 1]")
    n = len(values)
    order = sorted(range(n), key=values.__getitem__)
    adjusted = [0.0] * n
    if method == "holm":
        previous = 0.0
        for rank, i in enumerate(order):
            previous = max(previous, min(1.0, (n-rank)*values[i]))
            adjusted[i] = previous
        limitation = "Holm step-down family-wise error correction. Provide the entire prespecified testing family; adjusted p-values do not establish scientific validity."
    else:
        previous = 1.0
        for rank in range(n-1, -1, -1):
            i = order[rank]
            previous = min(previous, n*values[i]/(rank+1))
            adjusted[i] = previous
        limitation = "Benjamini-Hochberg false discovery rate correction under independence or appropriate positive dependence. Provide the entire prespecified testing family."
    return {"method":method, "n":n, "adjusted_p_values":adjusted, "limitation":limitation}

def mann_whitney_u(x, y):
    """Exact two-sided rank permutation test for bounded independent samples."""
    n_x, n_y = len(x), len(y)
    total = n_x + n_y
    require(total <= 24, "Exact Mann–Whitney U allows at most 24 observations across both groups")
    partitions = math.comb(total, n_x)
    require(partitions <= 20000, "Exact Mann–Whitney U allows at most 20,000 group allocations")
    # Midranks are integer or half-integer. Use doubled ranks for inclusive
    # tail comparisons and keep each tied observation's index distinct.
    ranks = [int(2 * rank) for rank in average_ranks(x + y)]
    observed = sum(ranks[:n_x])
    lower = upper = 0
    if partitions < 1000:
        for group in combinations(ranks, n_x):
            score = sum(group)
            lower += score <= observed
            upper += score >= observed
    else:
        # Count by cardinality and doubled-rank sum, retaining tied observations
        # as distinct allocations. The exact inclusive tails are unchanged.
        counts = [{0: 1}] + [{} for _ in range(n_x)]
        for i, rank in enumerate(ranks):
            for size in range(min(i + 1, n_x), 0, -1):
                current = counts[size]
                for score, count in counts[size - 1].items():
                    key = score + rank
                    current[key] = current.get(key, 0) + count
        lower = sum(count for score, count in counts[n_x].items() if score <= observed)
        upper = sum(count for score, count in counts[n_x].items() if score >= observed)
    return {
        "method": "mann_whitney_u_permutation_exact_two_sided",
        "n": total, "n_x": n_x, "n_y": n_y,
        "u_statistic": (observed - n_x * (n_x + 1)) / 2,
        "p_value": min(partitions, 2 * min(lower, upper)) / partitions,
        "permutations": partitions,
        "limitation": "U is for the first group. Exact conditional test with midranks for ties; two-sided p doubles the smaller inclusive tail. Requires independent, exchangeable observations under the null of equal distributions; not by itself a test of equal medians or causality.",
    }

def wilcoxon_signed_rank(x, y):
    """Exact two-sided signed-rank test: condition on nonzero magnitudes."""
    require(len(x) == len(y) and len(x) <= 100,
            "Wilcoxon signed-rank requires equal-length samples with at most 100 pairs")
    # Use the canonical decimal representation of each parsed value. This
    # avoids assigning different ranks to 0.3−0.2 and 0.2−0.1.
    differences = [Fraction(str(b)) - Fraction(str(a)) for a, b in zip(x, y)]
    nonzero = [d for d in differences if d]
    require(2 <= len(nonzero) <= 14,
            "Wilcoxon signed-rank requires 2 to 14 nonzero pair differences")
    ranks = [int(2 * r) for r in average_ranks([abs(d) for d in nonzero])]
    positive = sum(r for r, d in zip(ranks, nonzero) if d > 0)
    total = sum(ranks)
    # Each rank can contribute zero or its weight independently. Counting
    # subsets by sum preserves multiplicity even when ranks are tied.
    counts = [1] + [0] * total
    for rank in ranks:
        for score in range(total, rank - 1, -1):
            counts[score] += counts[score - rank]
    smaller = min(positive, total - positive)
    permutations = 1 << len(nonzero)
    return {
        "method": "wilcoxon_signed_rank_exact_two_sided",
        "n": len(x), "n_nonzero": len(nonzero), "n_zero": len(x) - len(nonzero),
        "w_statistic": smaller / 2,
        "rank_sum_positive": positive / 2, "rank_sum_negative": (total - positive) / 2,
        "p_value": min(permutations, 2 * sum(counts[:smaller + 1])) / permutations,
        "permutations": permutations,
        "limitation": "Requires independent pairs and a symmetric difference distribution under the null. Uses second minus first, decimal representations of parsed inputs, midranks for ties, and excludes zero differences. W is the smaller rank sum; p doubles the smaller inclusive sign-permutation tail.",
    }

def additional_statistics(data):
    method = data["method"]
    allowed = {"method", "groups"} if method == "fisher_exact" else (
        {"method", "values"} if method in ("holm", "benjamini_hochberg") else
        {"method", "values", "paired_values"})
    require(set(data) == allowed, "Supply exactly the inputs for the selected statistical method")
    if method == "fisher_exact":
        return fisher_exact(data["groups"])
    if method in ("holm", "benjamini_hochberg"):
        return adjust_p_values(data["values"], method)
    x, y = sample(data["values"]), sample(data["paired_values"])
    if method == "mann_whitney_u":
        return mann_whitney_u(x, y)
    if method == "wilcoxon_signed_rank":
        return wilcoxon_signed_rank(x, y)
    if method == "spearman":
        require(len(x) == len(y) and len(x) >= 3 and min(x) != max(x) and min(y) != max(y),
                "Spearman requires at least three nonconstant paired observations")
        rho = statistics.correlation(average_ranks(x), average_ranks(y))
        return {"method":"spearman", "n":len(x), "spearman_rho":rho,
                "limitation":"Descriptive rank association with average ranks for ties. No significance test or causal inference; observations must be appropriately paired."}
    # Pooled sample SD, independent groups; effect direction is y minus x.
    try:
        from scientific_inference import independent_mean_difference, scaled_independent_spreads

        def pooled_variance(first, second):
            return math.fsum(((len(first)-1)*statistics.variance(first),
                              (len(second)-1)*statistics.variance(second))) / (len(first)+len(second)-2)

        variance = pooled_variance(x, y)
        if variance < math.ldexp(1.0, -1000):
            scaled = scaled_independent_spreads(x, y)
            require(scaled is not None, "Zero pooled sample deviation")
            first, second, difference, exponent = scaled
            deviation = math.sqrt(pooled_variance(first, second))
            effect = difference / deviation
            pooled = math.ldexp(deviation, exponent)
            require(pooled > 0, "Pooled sample deviation is below the output range")
        else:
            pooled = math.sqrt(variance)
            effect = independent_mean_difference(x, y) / pooled
        require(math.isfinite(effect), "Numerical range exceeded")
    except (ArithmeticError, statistics.StatisticsError):
        require(False, "Numerically degenerate sample")
    return {"method":"cohen_d_independent_pooled", "n":len(x)+len(y), "n_x":len(x), "n_y":len(y),
            "cohen_d":effect, "pooled_sd":pooled,
            "limitation":"Uncorrected pooled-SD standardized mean difference (y minus x); independent groups and a meaningful common variance required. No p-value or causal inference."}

NORMAL_Z_POWER_METHOD = "normal_z_power_one_sample_two_sided"
NORMAL_Z_POWER_DISTRIBUTION = "one_sample_normal_known_population_sd"


def normal_z_power_inputs(data):
    require(set(data) == {"method", "planned_sample_size", "standardized_effect", "alpha"},
            "Provide only planned_sample_size, standardized_effect and alpha")
    size, effect, alpha = (data[key] for key in ("planned_sample_size", "standardized_effect", "alpha"))
    require(type(size) is int and 2 <= size <= 100000, "Planned sample size must be 2 to 100000")
    require(type(effect) in (int, float) and -10 <= effect <= 10, "Standardized effect must be in [-10, 10]")
    require(type(alpha) in (int, float) and 0.000001 <= alpha <= 0.2, "Alpha must be in [0.000001, 0.2]")
    return size, effect, alpha


def normal_z_power_one_sample(data):
    """Prospective two-sided power for one independent sample with known SD."""
    size, effect, alpha = normal_z_power_inputs(data)
    # The critical value is under H0; under the alternative the standardized
    # statistic is N(effect * sqrt(size), 1). Include both rejection tails.
    cutoff = -statistics.NormalDist().inv_cdf(alpha / 2)
    shift = abs(effect) * math.sqrt(size)
    power = (math.erfc((cutoff - shift) / math.sqrt(2)) + math.erfc((cutoff + shift) / math.sqrt(2))) / 2
    return {"method": NORMAL_Z_POWER_METHOD, "planned_sample_size": size,
            "standardized_effect": effect, "alpha": alpha, "power_estimate": power,
            "assumed_distribution": NORMAL_Z_POWER_DISTRIBUTION,
            "limitation": "Prospective design calculation only for independent normal observations with known population SD. "
                          "The standardized effect is a prespecified mean shift divided by that SD. "
                          "Not observed power, a p-value, a t-test, or evidence of a study result."}


def _paired_fit_needs_exact(values):
    from scientific_inference import _precision_origin

    low, high = min(values), max(values)
    # correlation() multiplies the two sums of centered squares. Leave
    # headroom for this product and up to 10,000 observations per axis.
    _, exponent = math.frexp(high - low)
    return not -240 <= exponent <= 240 or bool(_precision_origin(low, high))


def _binary_integer_axis(values):
    # Every validated int/float is an exact dyadic rational. Scale each axis
    # by its own power of two so the centered moments use integer arithmetic.
    ratios = [v.as_integer_ratio() for v in values]
    shift = max(d.bit_length() - 1 for _, d in ratios)
    return [n << (shift - (d.bit_length() - 1)) for n, d in ratios], 1 << shift


def _exact_paired_fit(x, y, method):
    # Rare large-offset or extreme-scale path: retain parsed numbers until final
    # rounding, including when mean(y) and slope * mean(x) nearly cancel.
    count = len(x)
    x_int, x_scale = _binary_integer_axis(x)
    y_int, y_scale = _binary_integer_axis(y)
    sum_x = sum(x_int)
    sum_y = sum(y_int)
    sum_xx = sum(a * a for a in x_int)
    sum_yy = sum(b * b for b in y_int)
    sum_xy = sum(a * b for a, b in zip(x_int, y_int))
    xx = count * sum_xx - sum_x * sum_x
    yy = count * sum_yy - sum_y * sum_y
    xy = count * sum_xy - sum_x * sum_y
    ratio = Fraction(xy * xy, xx * yy)
    r_squared = float(ratio)
    if ratio and r_squared < math.ldexp(1.0, -1022):
        # The square can underflow even when the correlation is representable.
        exponent = (ratio.numerator.bit_length() - ratio.denominator.bit_length()) // 2
        r = math.ldexp(math.sqrt(float(ratio * (1 << (-2 * exponent)))), exponent)
    else:
        r = math.sqrt(r_squared)
    result = {"pearson_r": -r if xy < 0 else r}
    if method == "linear_regression":
        slope = Fraction(xy * x_scale, xx * y_scale)
        intercept = Fraction(sum_y * xx - xy * sum_x, count * xx * y_scale)
        result.update(slope=float(slope), intercept=float(intercept),
                      r_squared=r_squared)
    return result


def analyze(data):
    method=data.get("method")
    if method == "normal_z_power_one_sample":
        return normal_z_power_one_sample(data)
    if method in ADDITIONAL_METHODS:
        return additional_statistics(data)
    if method in ("paired_t","welch_t","anova","chi_square","kruskal_wallis","levene_median"):
        from scientific_inference import infer
        return infer(data,sample)
    x=sample(data.get("values"));y=sample(data.get("paired_values"))
    require(len(x)==len(y),"Paired samples must have equal length")
    if method=="paired_sign":
        require(len(x)<=1000,"Sign test limited to 1000 pairs")
        pos=sum(b>a for a,b in zip(x,y));neg=sum(b<a for a,b in zip(x,y));n=pos+neg
        require(n>0,"No nonzero differences")
        p=min(1.0,2*sum(math.comb(n,k) for k in range(min(pos,neg)+1))/(2**n))
        return {"method":"paired_sign_exact_two_sided","positive":pos,"negative":neg,"ties":len(x)-n,"p_value":p,"median_difference":statistics.median(b-a for a,b in zip(x,y)),"limitation":"Exact sign test assumes independent pairs. Ties excluded; not a test of mean differences."}
    require(method in ("pearson","linear_regression"),"Unknown statistical method")
    require(len(x)>=3 and min(x)!=max(x) and min(y)!=max(y),"At least three nonconstant pairs required")
    try:
        if _paired_fit_needs_exact(x) or _paired_fit_needs_exact(y):
            fit_fields = _exact_paired_fit(x, y, method)
        else:
            # Rounding in the sums can push a perfect fit just past +/-1.
            r = max(-1.0, min(1.0, statistics.correlation(x, y)))
            fit_fields = {"pearson_r": r}
            if method == "linear_regression":
                fit = statistics.linear_regression(x, y)
                fit_fields.update(slope=fit.slope, intercept=fit.intercept, r_squared=r*r)
        result = {"method": method, "n": len(x), "pearson_r": fit_fields.pop("pearson_r"),
                  "limitation": "Descriptive association only; assumptions, residuals and causal inference not verified."}
        result.update(fit_fields)
        require(all(math.isfinite(v) for v in result.values() if type(v) in (int,float)),"Numerical range exceeded")
        return result
    except (ArithmeticError,statistics.StatisticsError):
        require(False,"Numerically degenerate sample")
