"""Explicit t tests, one-way ANOVA, Pearson chi-square and rank tests.

Distribution tails evaluated with mpmath, checked against independent reference
fixtures. Does not infer the study design or verify statistical assumptions.
"""
from collections import Counter
from fractions import Fraction
import math,statistics
from scientific_runtime import require,EngineProblem

def tail_beta(a,b,x):
    from mpmath import mp
    ctx=mp.clone();ctx.dps=35
    try:r=float(ctx.betainc(a,b,0,x,regularized=True))
    except (ValueError,ArithmeticError):raise EngineProblem(422,"Distribution evaluation failed") from None
    require(math.isfinite(r) and 0<=r<=1,"Invalid distribution tail")
    return r

def finite(result):
    require(all(math.isfinite(v) for v in result.values() if type(v) in (int,float)),"Numerical range exceeded")
    return result

def kruskal_wallis(data, sample):
    from scientific_stats import average_ranks

    groups = data.get("groups")
    require(data.keys() == {"method", "groups"}, "Kruskal–Wallis accepts groups only")
    require(isinstance(groups, list) and 3 <= len(groups) <= 10,
            "Kruskal–Wallis requires 3–10 independent groups")
    require(all(isinstance(g, list) and len(g) >= 5 for g in groups),
            "Kruskal–Wallis chi-square approximation requires at least five observations per group")
    sizes = [len(g) for g in groups]
    n = sum(sizes)
    require(n <= 3000, "Kruskal–Wallis sample budget exceeded")
    pooled = [v for g in groups for v in sample(g)]
    counts = Counter(pooled)
    require(len(counts) > 1, "Kruskal–Wallis is undefined when all observations tie")
    correction = 1 - sum(t**3 - t for t in counts.values()) / (n**3 - n)
    ranks = average_ranks(pooled)
    centered = []
    pos = 0
    for size in sizes:
        delta = math.fsum(ranks[pos:pos+size]) - size * (n + 1) / 2
        centered.append(delta**2 / size)
        pos += size
    # Centered form is algebraically equivalent to the rank-sum formula
    # but stays nonnegative near exact equality of group mean ranks.
    h = 12 * math.fsum(centered) / (n * (n + 1) * correction)
    df = len(sizes) - 1
    from mpmath import mp
    ctx = mp.clone()
    ctx.dps = 35
    p = float(ctx.gammainc(df/2, h/2, ctx.inf, regularized=True))
    require(0 <= p <= 1, "Invalid distribution tail")
    return finite({"method": "kruskal_wallis_chi_square_approx", "n": n, "n_groups": len(sizes),
                   "group_sizes": sizes, "h_statistic": h, "df": df, "p_value": p,
                   "limitation": "Requires independent observations and groups. Approximate p-value with tie correction; "
                                 "median interpretation requires similarly shaped distributions. "
                                 "Omnibus only: no pairwise, causal or study-design conclusion."})


def _precision_origin(low, high):
    # A common large offset is irrelevant to these tests, but rounding a
    # midpoint in the original coordinates can erase meaningful variation.
    # Recenter only when the span is tiny relative to the magnitude to
    # leave ordinary inputs and their recorded checkpoint values unchanged.
    magnitude = max(abs(low), abs(high))
    return low if magnitude and high - low <= math.ldexp(magnitude, -26) else 0


def independent_mean_difference(x, y):
    """Return mean(y) minus mean(x) without rounding a shared large offset."""
    origin = _precision_origin(min(min(x), min(y)), max(max(x), max(y)))
    if origin:
        return statistics.mean(v - origin for v in y) - statistics.mean(v - origin for v in x)
    return statistics.mean(y) - statistics.mean(x)


def scaled_independent_spreads(x, y):
    """Work in a common power-of-two unit without discarding subgroup spread."""
    x_origin, y_origin = min(x), min(y)
    span = max(max(x) - x_origin, max(y) - y_origin)
    if span == 0:
        return None
    exponent = math.frexp(span)[1]
    x_units = [math.ldexp(value - x_origin, -exponent) for value in x]
    y_units = [math.ldexp(value - y_origin, -exponent) for value in y]
    # Restore each group's origin when comparing means. Centering each group
    # separately avoids losing its spread even when the two origins differ.
    difference = math.fsum((math.ldexp(y_origin - x_origin, -exponent),
                            statistics.mean(y_units), -statistics.mean(x_units)))
    return x_units, y_units, difference, exponent


def welch_components(x, y):
    a = statistics.variance(x) / len(x)
    b = statistics.variance(y) / len(y)
    exponent = 0
    magnitude = max(a, b)
    if not math.ldexp(1.0, -480) <= magnitude <= math.ldexp(1.0, 480):
        # Welch degrees of freedom square the variance terms again. Enter
        # common-scale coordinates well before binary64 subnormal rounding
        # or overflow; keep the established path for ordinary receipts.
        scaled = scaled_independent_spreads(x, y)
        require(scaled is not None, "Zero group variation")
        xs, ys, difference, exponent = scaled
        a = statistics.variance(xs) / len(xs)
        b = statistics.variance(ys) / len(ys)
    else:
        difference = independent_mean_difference(x, y)
    combined = a + b
    require(combined > 0, "Zero group variation")
    denominator = a*a/(len(x)-1) + b*b/(len(y)-1)
    require(denominator > 0, "Numerically degenerate variance")
    mean_difference = math.ldexp(difference, exponent) if exponent else difference
    return mean_difference, difference / math.sqrt(combined), combined**2 / denominator


def group_f(groups):
    origin = _precision_origin(min(map(min, groups)), max(map(max, groups)))
    if origin:
        groups = [[value - origin for value in group] for group in groups]
    n=sum(map(len,groups));k=len(groups);means=[statistics.mean(g) for g in groups]
    grand=math.fsum(len(g)*m for g,m in zip(groups,means))/n
    between=math.fsum(len(g)*(m-grand)**2 for g,m in zip(groups,means))
    within=math.fsum((v-m)**2 for g,m in zip(groups,means) for v in g)
    require(within>0,"Zero within-group variation")
    d1=k-1;d2=n-k;f=(between/d1)/(within/d2)
    require(math.isfinite(f),"Numerical range exceeded")
    return f, d1, d2, between, within


def levene_median(data, sample):
    groups = data.get("groups")
    require(data.keys() == {"method", "groups"}, "Levene accepts groups only")
    require(isinstance(groups, list) and 2 <= len(groups) <= 10,
            "Levene requires 2–10 independent groups")
    require(all(isinstance(g, list) and len(g) >= 3 for g in groups),
            "Levene requires at least three observations per group")
    require(sum(map(len, groups)) <= 3000, "Levene sample budget exceeded")
    deviations = []
    constant = True
    for group in groups:
        values = sample(group)
        if constant:
            # Rounding the float midpoint can turn exactly equal deviations
            # (e.g. 0.1, 0.1, 0.3, 0.3) into spurious within-group variation.
            low, high = min(values), max(values)
            # Equal exact deviations imply one value, or two values on
            # opposite sides of the median with equal multiplicities.
            constant = low == high or (len(values) % 2 == 0 and
                values.count(low) == values.count(high) == len(values) // 2)
        origin = _precision_origin(min(values), max(values))
        if origin:
            values = [value - origin for value in values]
        midpoint = statistics.median(values)
        deviations.append([abs(v - midpoint) for v in values])
    require(not constant, "Zero within-group variation")
    f, d1, d2, _, _ = group_f(deviations)
    return finite({"method": "levene_median_brown_forsythe", "f": f,
                   "df_between": d1, "df_within": d2,
                   "p_value": tail_beta(d2/2, d1/2, d2/(d2+d1*f)),
                   "n_groups": len(deviations), "group_sizes": list(map(len, deviations)),
                   "limitation": "Tests differences in spread across independent groups. "
                                 "A large p-value does not establish equal variances. "
                                 "No automatic choice of another test or study-design conclusion."})


def infer(data,sample):
    method=data["method"]
    try:
        if method=="levene_median":
            return levene_median(data,sample)
        if method=="kruskal_wallis":
            return kruskal_wallis(data,sample)
        if method=="chi_square":
            rows=data.get("groups")
            require(isinstance(rows,list) and 2<=len(rows)<=10 and isinstance(rows[0],list) and 2<=len(rows[0])<=10,"Invalid contingency table")
            cols=len(rows[0])
            require(all(isinstance(row,list) and len(row)==cols and all(type(v) is int and 0<=v<=10**9 for v in row) for row in rows),"Counts must be bounded nonnegative integers")
            rs=[sum(row) for row in rows];cs=[sum(row[j] for row in rows) for j in range(cols)]
            require(min(rs)>0 and min(cs)>0,"Empty row or column")
            total=sum(rs);expected=[[a*b/total for b in cs] for a in rs]
            require(min(v for row in expected for v in row)>=5,"Expected cell count below five; asymptotic test not supported")
            stat=math.fsum((v-e)**2/e for row,ex in zip(rows,expected) for v,e in zip(row,ex));df=(len(rows)-1)*(cols-1)
            from mpmath import mp
            ctx=mp.clone();ctx.dps=35
            p=float(ctx.gammainc(df/2,stat/2,ctx.inf,regularized=True))
            return finite({"method":"pearson_chi_square_no_yates","chi_square":stat,"df":df,"p_value":p,"expected":expected,
                           "limitation":"Requires independent observations and prespecified categories; no Yates correction."})
        if method=="anova":
            groups=data.get("groups")
            require(isinstance(groups,list) and 2<=len(groups)<=10,"ANOVA requires 2–10 groups")
            groups=[sample(g) for g in groups]
            require(sum(map(len,groups))<=3000,"ANOVA sample budget exceeded")
            f, d1, d2, between, within = group_f(groups)
            return finite({"method":"one_way_anova","f":f,"df_between":d1,"df_within":d2,"p_value":tail_beta(d2/2,d1/2,d2/(d2+d1*f)),
                           "eta_squared":between/(between+within),"limitation":"Assumes independent groups, approximately normal residuals and equal variances; no post-hoc comparisons."})
        x=sample(data.get("values"));y=sample(data.get("paired_values"))
        require(len(x)<=1000 and len(y)<=1000,"T-test sample budget exceeded")
        if method=="paired_t":
            require(len(x)==len(y),"Paired samples must have equal length")
            differences=[b-a for a,b in zip(x,y)]
            # As in the signed-rank test, compare typed decimal differences:
            # binary subtraction can give equal differences a spurious spread.
            exact_differences = (Fraction(str(b))-Fraction(str(a)) for a,b in zip(x,y))
            first_difference = next(exact_differences)
            require(any(value != first_difference for value in exact_differences),"Zero or invalid standard error")
            diff=statistics.mean(differences);se=statistics.stdev(differences)/math.sqrt(len(x));df=len(x)-1
            require(se>0,"Zero or invalid standard error")
            t=diff/se
            notice="Paired t-test assumes independent pairs and approximately normal differences."
        else:
            diff,t,df=welch_components(x,y)
            notice="Welch t-test assumes independent groups and approximately normal sampling distributions."
        require(math.isfinite(t) and math.isfinite(df),"Numerical range exceeded")
        squared=(t/math.sqrt(df))**2
        if squared<1e-6:
            # When t is near zero, 1/(1+squared) loses precision and can
            # round to exactly 1. Evaluate the complementary beta form at
            # the small argument instead; preserve the far-tail path.
            p=1-tail_beta(0.5,df/2,squared/(1+squared))
        else:
            p=tail_beta(df/2,0.5,1/(1+squared))
        return finite({"method":method+"_two_sided","mean_difference_y_minus_x":diff,"t":t,"df":df,"p_value":p,"limitation":notice+" No causal conclusion."})
    except (ArithmeticError,statistics.StatisticsError):
        raise EngineProblem(422,"Numerically degenerate sample") from None
