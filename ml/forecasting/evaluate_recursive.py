"""Rolling-origin recursive evaluation; trains an isolated earlier-cutoff model.

A separate fit is necessary: the saved model used validation through Oct 16,
leaving only 28 later days. This does not overwrite the production artifact.
"""
import json
from pathlib import Path
import lightgbm as lgb
import numpy as np
import pandas as pd
from train import ROOT, FEATURES, add_features, load_data, metrics
from app.modules.forecasting.baselines import tsb


def run():
    raw, categories = load_data(ROOT/'database/retail_connect.sqlite', 200, 73)
    feats = add_features(raw)
    end = raw.day.max()
    test_start = end - pd.Timedelta(days=43)
    val_start = test_start - pd.Timedelta(days=28)
    train, val = feats[feats.day < val_start], feats[(feats.day >= val_start) & (feats.day < test_start)]
    model = lgb.LGBMRegressor(n_estimators=150, learning_rate=.05, num_leaves=15, random_state=42, n_jobs=2, verbosity=-1)
    model.fit(train[FEATURES],train.quantity,eval_set=[(val[FEATURES],val.quantity)],callbacks=[lgb.early_stopping(15,verbose=False)])
    groups = [g.sort_values('day').reset_index(drop=True) for _,g in raw.groupby(['store_id','product_id'],sort=True)]
    records=[]
    for origin in pd.date_range(test_start-pd.Timedelta(days=1),end-pd.Timedelta(days=7),freq='7D'):
        horizon=min(30,(end-origin).days)
        histories=[g.loc[g.day<=origin,'quantity'].tolist() for g in groups]
        if any(len(h)<28 for h in histories): raise ValueError('insufficient history')
        paths={name:[h.copy() for h in histories] for name in ('lightgbm','moving_average','seasonal_naive','tsb')}
        tsb_vals=[tsb(h,1)[0] for h in histories]
        for step in range(1,horizon+1):
            day=origin+pd.Timedelta(days=step)
            rows=[]
            for i,g in enumerate(groups):
                h=paths['lightgbm'][i]
                rows.append({'dow':day.day_of_week,'month':day.month,'lag1':h[-1],'lag7':h[-7],'lag14':h[-14], 'mean7':np.mean(h[-7:]),'mean28':np.mean(h[-28:]),'nonzero28':np.mean(np.array(h[-28:])>0),'category_code':int(g.category_code.iloc[0])})
            pred=np.maximum(0,model.predict(pd.DataFrame(rows)[FEATURES]))
            for i,g in enumerate(groups):
                actual=g.loc[g.day==day,'quantity']
                if len(actual)!=1: raise ValueError('missing evaluation day')
                predictions={'lightgbm':float(pred[i]),'seasonal_naive':paths['seasonal_naive'][i][-7], 'moving_average':float(np.mean(paths['moving_average'][i][-7:])), 'tsb':tsb_vals[i]}
                for name,value in predictions.items(): paths[name][i].append(value)
                records.append({'origin':str(origin.date()),'step':step,'unit':g.unit_type.iloc[0],'store':g.store_id.iloc[0],'product':g.product_id.iloc[0],'actual':float(actual.iloc[0]),**predictions})
    df=pd.DataFrame(records); results={}
    for horizon in (7,14,30):
        eligible=df.groupby(['origin','store','product']).step.transform('max')>=horizon
        sub=df[eligible & (df.step<=horizon)]
        totals=sub.groupby(['origin','store','product','unit'],as_index=False)[['actual','lightgbm','moving_average','seasonal_naive','tsb']].sum()
        results[str(horizon)]={unit:{name:metrics(group.actual,group[name]) for name in ('lightgbm','moving_average','seasonal_naive','tsb')} for unit,group in totals.groupby('unit')}
    report={'method':'rolling origin, recursive fixed model, cumulative demand per horizon','train_end_exclusive':str(val_start.date()),'validation_end_exclusive':str(test_start.date()),'data_end':str(end.date()),'origins':sorted(df.origin.unique().tolist()),'series':len(groups),'best_iteration':model.best_iteration_,'metrics_by_horizon_and_unit':results,'limitations':['synthetic sales','unknown stockouts','zeros mean no observed sale','isolated evaluation model trained earlier than saved artifact','overlapping horizons share observations','series selected before validation']}
    output=ROOT/'ml/experiments/forecast_recursive_horizons.json'; output.write_text(json.dumps(report,indent=2),encoding='utf-8'); print(json.dumps(report,indent=2))

if __name__=='__main__': run()
