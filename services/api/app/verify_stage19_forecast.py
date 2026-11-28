"""Controlled synthetic series; independent final horizon excluded from selection."""
from app.modules.forecasting.live_selection import select_live
from app.modules.forecasting.baselines import tsb, moving_average, seasonal_naive
from random import Random
from statistics import mean
import json


def benchmark():
    rng=Random(42)
    report={}
    for h in (7,14,30):
        errors={k:[] for k in ('selected','tsb','moving_average','seasonal_naive')}; picks={}
        for i in range(48):
            kind=i%4
            data=[max(0,10+(0.12*t if kind==0 else -0.04*t if kind==1 else 0)+(t%7)*.7+rng.gauss(0,.5)) if kind!=3 else (rng.randrange(1,8) if rng.random()<.2 else 0) for t in range(150)]
            hist,test=data[:-h],data[-h:]; sel=select_live(hist,h);picks[sel['model']]=picks.get(sel['model'],0)+1
            for k,p in [('selected',sel['forecast_daily']),('tsb',tsb(hist,h)),('moving_average',moving_average(hist,h)),('seasonal_naive',seasonal_naive(hist,h))]:errors[k].extend(abs(a-b) for a,b in zip(p,test))
        report[str(h)]={'mae':{k:round(mean(v),6) for k,v in errors.items()},'selected_models':picks}
    return report

if __name__=='__main__':print(json.dumps(benchmark(),indent=2))
