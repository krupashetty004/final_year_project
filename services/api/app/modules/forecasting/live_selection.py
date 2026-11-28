"""Bounded rolling-origin selection; missing targets are never scored as zero."""
from math import sqrt
from .baselines import tsb,moving_average,seasonal_naive,_validate
from .seasonal_trend import seasonal_trend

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
    actual=[]; trend_errors=[]; trend_valid=True; folds=0
    try:trend=seasonal_trend(data,horizon)
    except ValueError:trend=None
    # Up to four disjoint historical blocks; fit only before the target block.
    for end in range(len(data)-horizon,max(27,len(data)-4*horizon-1),-horizon):
        train=data[:end];target=data[end:end+horizon]
        known=[i for i,v in enumerate(target) if v is not None]
        if len(train)<28 or len(known)<max(1,(horizon+1)//2):continue
        try:pred={name:MODELS[name](train,horizon) for name in candidates}
        except ValueError:continue
        folds+=1
        actual.extend(float(target[i]) for i in known)
        for name in candidates:errors[name].extend(pred[name][i]-float(target[i]) for i in known)
        if trend is not None and trend_valid:
            try:estimate=seasonal_trend(train,horizon)
            except ValueError:trend_valid=False
            else:trend_errors.extend(estimate[i]-float(target[i]) for i in known)
    if folds<2:
        return {'model':'tsb','forecast_daily':default,'validation_folds':folds,
          'validation_samples':len(actual),'validation_metrics':{},
          'selection_reason':'Insufficient common historical validation; TSB fallback.'}
    if trend is not None and trend_valid and len(trend_errors)==len(actual):
        errors['seasonal_trend']=trend_errors
    total=sum(actual)
    metrics={name:{'mae':sum(abs(v) for v in e)/len(e),'rmse':sqrt(sum(v*v for v in e)/len(e)),
        'wape':sum(abs(v) for v in e)/total if total>0 else None} for name,e in errors.items()}
    model=min(candidates,key=lambda name:(metrics[name]['mae'],list(MODELS).index(name)))
    reason='Lowest baseline MAE on common historical blocks; not an independent test.'
    # Keep simpler baseline unless the learned candidate beats it by at least 5%.
    if 'seasonal_trend' in metrics and metrics[model]['mae']>0 and metrics['seasonal_trend']['mae']<=.95*metrics[model]['mae']:
        model='seasonal_trend';candidates[model]=trend
        reason='Fitted seasonal trend improved common historical MAE by at least 5%; not an independent test.'
    return {'model':model,'forecast_daily':candidates[model],'validation_folds':folds,
      'validation_samples':len(actual),'validation_metrics':metrics,'selection_reason':reason}
