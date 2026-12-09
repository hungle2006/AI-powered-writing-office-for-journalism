"""Explicit two-sided t tests, one-way ANOVA and Pearson chi-square.

Distribution tails evaluated with mpmath, checked against independent reference
fixtures. Does not infer the study design or verify statistical assumptions.
"""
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

def infer(data,sample):
    method=data["method"]
    try:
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
            n=sum(map(len,groups));k=len(groups);means=[statistics.mean(g) for g in groups]
            grand=math.fsum(len(g)*m for g,m in zip(groups,means))/n
            between=math.fsum(len(g)*(m-grand)**2 for g,m in zip(groups,means))
            within=math.fsum((v-m)**2 for g,m in zip(groups,means) for v in g)
            require(within>0,"Zero within-group variation")
            d1=k-1;d2=n-k;f=(between/d1)/(within/d2)
            require(math.isfinite(f),"Numerical range exceeded")
            return finite({"method":"one_way_anova","f":f,"df_between":d1,"df_within":d2,"p_value":tail_beta(d2/2,d1/2,d2/(d2+d1*f)),
                           "eta_squared":between/(between+within),"limitation":"Assumes independent groups, approximately normal residuals and equal variances; no post-hoc comparisons."})
        x=sample(data.get("values"));y=sample(data.get("paired_values"))
        require(len(x)<=1000 and len(y)<=1000,"T-test sample budget exceeded")
        if method=="paired_t":
            require(len(x)==len(y),"Paired samples must have equal length")
            differences=[b-a for a,b in zip(x,y)]
            diff=statistics.mean(differences);se=statistics.stdev(differences)/math.sqrt(len(x));df=len(x)-1
            notice="Paired t-test assumes independent pairs and approximately normal differences."
        else:
            diff=statistics.mean(y)-statistics.mean(x)
            a=statistics.variance(x)/len(x);b=statistics.variance(y)/len(y)
            require(a+b>0,"Zero group variation")
            se=math.sqrt(a+b)
            denom=a*a/(len(x)-1)+b*b/(len(y)-1)
            require(denom>0,"Numerically degenerate variance")
            df=(a+b)**2/denom
            notice="Welch t-test assumes independent groups and approximately normal sampling distributions."
        require(se>0 and math.isfinite(df),"Zero or invalid standard error")
        t=diff/se
        require(math.isfinite(t),"Numerical range exceeded")
        p=tail_beta(df/2,0.5,1/(1+(t/math.sqrt(df))**2))
        return finite({"method":method+"_two_sided","mean_difference_y_minus_x":diff,"t":t,"df":df,"p_value":p,"limitation":notice+" No causal conclusion."})
    except (ArithmeticError,statistics.StatisticsError):
        raise EngineProblem(422,"Numerically degenerate sample") from None
