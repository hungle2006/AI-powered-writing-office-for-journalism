"""Bounded scientific statistics; mpmath for distribution tails, no LLM."""
import math,statistics
from itertools import combinations
from scientific_runtime import require
def sample(values):
    require(isinstance(values,list) and 2<=len(values)<=10000 and all(type(v) in (int,float) and abs(v)<=1e100 and math.isfinite(v) for v in values),"Invalid sample")
    return values
# Explicit method selection. No automatic significance-test selection.
ADDITIONAL_METHODS = ("spearman", "fisher_exact", "cohen_d", "holm", "benjamini_hochberg", "mann_whitney_u")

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
    numerator = 0
    for k in range(max(0, row1-col2), min(row1, col1)+1):
        weight = math.comb(col1, k) * math.comb(col2, row1-k)
        if weight <= observed:
            numerator += weight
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
    for group in combinations(ranks, n_x):
        score = sum(group)
        lower += score <= observed
        upper += score >= observed
    return {
        "method": "mann_whitney_u_permutation_exact_two_sided",
        "n": total, "n_x": n_x, "n_y": n_y,
        "u_statistic": (observed - n_x * (n_x + 1)) / 2,
        "p_value": min(partitions, 2 * min(lower, upper)) / partitions,
        "permutations": partitions,
        "limitation": "U is for the first group. Exact conditional test with midranks for ties; two-sided p doubles the smaller inclusive tail. Requires independent, exchangeable observations under the null of equal distributions; not by itself a test of equal medians or causality.",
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
    if method == "spearman":
        require(len(x) == len(y) and len(x) >= 3 and min(x) != max(x) and min(y) != max(y),
                "Spearman requires at least three nonconstant paired observations")
        rho = statistics.correlation(average_ranks(x), average_ranks(y))
        return {"method":"spearman", "n":len(x), "spearman_rho":rho,
                "limitation":"Descriptive rank association with average ranks for ties. No significance test or causal inference; observations must be appropriately paired."}
    # Pooled sample SD, independent groups; effect direction is y minus x.
    try:
        pooled = math.sqrt(math.fsum(((len(x)-1)*statistics.variance(x),
                                     (len(y)-1)*statistics.variance(y)))/(len(x)+len(y)-2))
        require(pooled > 0, "Zero pooled sample deviation")
        effect = (statistics.mean(y)-statistics.mean(x))/pooled
        require(math.isfinite(effect), "Numerical range exceeded")
    except (ArithmeticError, statistics.StatisticsError):
        require(False, "Numerically degenerate sample")
    return {"method":"cohen_d_independent_pooled", "n":len(x)+len(y), "n_x":len(x), "n_y":len(y),
            "cohen_d":effect, "pooled_sd":pooled,
            "limitation":"Uncorrected pooled-SD standardized mean difference (y minus x); independent groups and a meaningful common variance required. No p-value or causal inference."}

def analyze(data):
    method=data.get("method")
    if method in ADDITIONAL_METHODS:
        return additional_statistics(data)
    if method in ("paired_t","welch_t","anova","chi_square"):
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
        r=statistics.correlation(x,y)
        result={"method":method,"n":len(x),"pearson_r":r,"limitation":"Descriptive association only; assumptions, residuals and causal inference not verified."}
        if method=="linear_regression":
            fit=statistics.linear_regression(x,y)
            result.update(slope=fit.slope,intercept=fit.intercept,r_squared=r*r)
        require(all(math.isfinite(v) for v in result.values() if type(v) in (int,float)),"Numerical range exceeded")
        return result
    except (ArithmeticError,statistics.StatisticsError):
        require(False,"Numerically degenerate sample")
