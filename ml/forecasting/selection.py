"""Select candidate from an explicitly supplied, validated offline report.

Selection uses historical evaluation, not a guarantee on future data. Report must
match the target unit and horizon. Do not use the same report as an unbiased test
of a policy selected from it.
"""
import math

def select_forecaster(report, horizon, unit, available, minimum_samples=1):
    if horizon not in (7,14,30) or not unit: raise ValueError('unsupported horizon or unit')
    candidates=report.get('metrics_by_horizon_and_unit',{}).get(str(horizon),{}).get(unit)
    if not isinstance(candidates,dict): raise ValueError('no matching evaluation evidence')
    if report.get('series',0) < minimum_samples: raise ValueError('insufficient evaluation evidence')
    scored=[]
    for name in available:
        metric=candidates.get(name,{}).get('mae')
        if isinstance(metric,(float,int)) and not isinstance(metric,bool) and math.isfinite(metric) and metric>=0:
            scored.append((metric,name))
    if not scored: raise ValueError('no available evaluated model')
    error,name=min(scored)
    return {'model':name,'horizon':horizon,'unit':unit,'historical_mae':error,'warning':'selected on historical synthetic evaluation; validate on new data'}
