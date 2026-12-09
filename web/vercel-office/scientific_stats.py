"""Bounded scientific statistics; mpmath for distribution tails, no LLM."""
import math,statistics
from scientific_runtime import require
def sample(values):
    require(isinstance(values,list) and 2<=len(values)<=10000 and all(type(v) in (int,float) and abs(v)<=1e100 and math.isfinite(v) for v in values),"Invalid sample")
    return values
def analyze(data):
    method=data.get("method")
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
