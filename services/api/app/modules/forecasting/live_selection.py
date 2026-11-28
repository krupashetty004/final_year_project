"""Bounded per-series rolling-origin selection of deterministic live baselines.

Selection evidence is chronological historical validation, not an unbiased
future test. None means censored/missing; never score such targets as zero.
"""
from math import sqrt
from .baselines import tsb,moving_average,seasonal_naive,_validate

MODELS={'tsb':tsb,'moving_average':moving_average,'seasonal_naive':seasonal_naive}

def select_live(values,horizon):
    data=_validate(values,horizon)
    if len(data)>365 or horizon>30:raise ValueError('Live forecast supports 365 history and 30 forecast days')
    default=tsb(data,horizon)
    candidates={}
    for name,fn in MODELS.items():
        try:candidates[name]=fn(data,horizon)
        except ValueError:continue
    errors={name:[] for name in candidates}
    actual=[]
    folds=0
    # Up to four disjoint validation blocks, all candidates evaluated on
    # identical observed targets with training prefix ending before each block.
    for end in range(len(data)-horizon, max(27,len(data)-4*horizon-1),-horizon):
        train=data[:end];target=data[end:end+horizon]
        known=[i for i,v in enumerate(target) if v is not None]
        if len(train)<28 or len(known)<max(1,(horizon+1)//2):continue
        try:pred={name:MODELS[name](train,horizon) for name in candidates}
        except ValueError:continue
        folds+=1
        actual.extend(float(target[i]) for i in known)
        for name in candidates:errors[name].extend(pred[name][i]-float(target[i]) for i in known)
    if folds<2:
        return {'model':'tsb','forecast_daily':default,'validation_folds':folds,
          'validation_samples':len(actual),'validation_metrics':{},
          'selection_reason':'Insufficient common historical validation; TSB fallback.'}
    metrics={}
    total=sum(actual)
    for name,e in errors.items():
        metrics[name]={'mae':sum(abs(v) for v in e)/len(e),'rmse':sqrt(sum(v*v for v in e)/len(e)),
          'wape':sum(abs(v) for v in e)/total if total>0 else None}
    # Stable ties retain TSB. No learned artifact is silently promoted.
    model=min(candidates,key=lambda name:(metrics[name]['mae'],list(MODELS).index(name)))
    return {'model':model,'forecast_daily':candidates[model],'validation_folds':folds,
      'validation_samples':len(actual),'validation_metrics':metrics,
      'selection_reason':'Lowest MAE on common rolling-origin historical blocks; not an independent test.'}
