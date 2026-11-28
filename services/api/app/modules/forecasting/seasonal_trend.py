"""CPU-only fitted weekly fixed effects and regularized time trend.

Fit on observed prefix only; no future observations or imputed missing targets.
The bounded linear extrapolation is a candidate, not a demand guarantee.
"""
from math import isfinite


def seasonal_trend(values, horizon):
    if not 1 <= horizon <= 30 or not 28 <= len(values) <= 365:
        raise ValueError('Need 28-365 history days and 1-30 forecast days')
    observed=[(i,float(v)) for i,v in enumerate(values) if v is not None]
    if any(not isfinite(v) or v<0 for _,v in observed):
        raise ValueError('Invalid observed values')
    if len(observed)<28 or sum(v>0 for _,v in observed)<len(observed)*.6:
        raise ValueError('Trend not eligible for sparse demand')
    groups=[[(i,v) for i,v in observed if i%7==d] for d in range(7)]
    if min(map(len,groups))<3:
        raise ValueError('Insufficient weekly coverage')
    centers=[(sum(i for i,_ in g)/len(g),sum(v for _,v in g)/len(g)) for g in groups]
    numerator=sum((i-centers[d][0])*(v-centers[d][1]) for d,g in enumerate(groups) for i,v in g)
    denominator=sum((i-centers[d][0])**2 for d,g in enumerate(groups) for i,_ in g)
    slope=numerator/(denominator+1.)
    cap=2*max(v for _,v in observed)
    return [max(0.,min(cap,centers[i%7][1]+slope*(i-centers[i%7][0]))) for i in range(len(values),len(values)+horizon)]
