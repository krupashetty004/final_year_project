"""Reproducible one-day-ahead synthetic-sales experiment.

SQLite is opened read-only. Missing sale days are treated as zero *observed sales*,
not proven zero demand: stockout history is unavailable. Splits are chronological.
"""
import argparse
import hashlib
import json
import sqlite3
import sys
from pathlib import Path

import joblib
import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.metrics import mean_absolute_error, mean_squared_error

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'services' / 'api'))
from app.modules.forecasting.baselines import tsb

FEATURES = ['dow', 'month', 'lag1', 'lag7', 'lag14', 'mean7', 'mean28', 'nonzero28', 'category_code']


def load_data(path, max_series, holdout_days):
    with sqlite3.connect(f'file:{Path(path).resolve().as_posix()}?mode=ro', uri=True) as conn:
        df = pd.read_sql_query('''SELECT s.store_id, s.product_id, substr(s.sold_at_utc,1,10) AS day,
          sum(s.quantity) AS quantity, p.category, s.unit_type FROM sales s JOIN products p ON p.id=s.product_id
          WHERE s.is_synthetic=1 GROUP BY s.store_id,s.product_id,day,p.category,s.unit_type''', conn)
    if df.empty or df.quantity.isna().any() or (df.quantity < 0).any():
        raise ValueError('sales data are empty or invalid')
    df['day'] = pd.to_datetime(df.day, errors='raise')
    if (df.groupby(['store_id','product_id']).unit_type.nunique() > 1).any():
        raise ValueError('a store-product series contains incompatible units')
    selection_cutoff = df.day.max() - pd.Timedelta(days=holdout_days)
    counts = df[df.day < selection_cutoff].groupby(['store_id', 'product_id']).size().sort_values(ascending=False, kind='stable').head(max_series)
    keys = set(counts.index)
    df = df[[tuple(x) in keys for x in df[['store_id','product_id']].itertuples(index=False, name=None)]]
    start, end = df.day.min(), df.day.max()
    categories = sorted(df.category.unique().tolist())
    panels = []
    for (store, product), g in df.groupby(['store_id','product_id'], sort=True):
        panel = g.set_index('day').reindex(pd.date_range(start, end, freq='D'))
        panel['quantity'] = panel.quantity.fillna(0.0)
        panel['store_id'], panel['product_id'] = store, product
        panel['category_code'] = categories.index(g.category.iloc[0])
        panel['unit_type'] = g.unit_type.iloc[0]
        panel.index.name = 'day'
        panels.append(panel.reset_index()[['day','store_id','product_id','category_code','unit_type','quantity']])
    return pd.concat(panels, ignore_index=True), categories


def add_features(frame):
    frame = frame.sort_values(['store_id','product_id','day']).copy()
    group = frame.groupby(['store_id','product_id'], sort=False)['quantity']
    for lag in (1,7,14): frame[f'lag{lag}'] = group.shift(lag)
    for window in (7,28):
        frame[f'mean{window}'] = group.transform(lambda s: s.shift(1).rolling(window, min_periods=window).mean())
    frame['nonzero28'] = group.transform(lambda s: s.shift(1).rolling(28, min_periods=28).apply(lambda x: np.mean(x > 0), raw=True))
    frame['dow'], frame['month'] = frame.day.dt.dayofweek, frame.day.dt.month
    return frame.dropna(subset=FEATURES).copy()


def metrics(y, pred):
    y, pred = np.asarray(y), np.asarray(pred)
    denom = np.abs(y).sum()
    return {'mae': float(mean_absolute_error(y,pred)), 'rmse': float(np.sqrt(mean_squared_error(y,pred))),
            'wape': float(np.abs(y-pred).sum()/denom) if denom else None,
            'mean_error': float(np.mean(pred-y)), 'zero_day_mae': float(np.abs(pred[y==0]).mean()) if (y==0).any() else None}


def experiment(args):
    raw, categories = load_data(args.database,args.max_series,args.test_days+args.validation_days)
    features = add_features(raw)
    days = sorted(features.day.unique())
    test_start, val_start = days[-args.test_days], days[-(args.test_days+args.validation_days)]
    train = features[features.day < val_start]
    val = features[(features.day >= val_start) & (features.day < test_start)]
    test = features[features.day >= test_start].copy()
    if min(len(train),len(val),len(test)) == 0: raise ValueError('insufficient chronological history')
    model = lgb.LGBMRegressor(n_estimators=150, learning_rate=0.05, num_leaves=15, random_state=42, n_jobs=2, verbosity=-1)
    model.fit(train[FEATURES],train.quantity,eval_set=[(val[FEATURES],val.quantity)],callbacks=[lgb.early_stopping(15,verbose=False)])
    test['seasonal_naive'] = test.lag7
    test['moving_average'] = test.mean7
    # Only preceding observations are used at each evaluation origin.
    tsb_predictions = []
    for _, group in raw.groupby(['store_id','product_id'],sort=False):
        hist = []
        for row in group.sort_values('day').itertuples():
            if row.day >= test_start:
                tsb_predictions.append((row.store_id,row.product_id,row.day,tsb(hist,1)[0]))
            hist.append(row.quantity)
    tsb_df = pd.DataFrame(tsb_predictions,columns=['store_id','product_id','day','tsb'])
    test = test.merge(tsb_df,on=['store_id','product_id','day'],validate='one_to_one')
    test['lightgbm'] = np.maximum(0, model.predict(test[FEATURES]))
    scales = train.groupby(['store_id','product_id'])['quantity'].apply(lambda s: np.abs(np.diff(s.to_numpy())).mean())
    test = test.merge(scales.rename('naive_scale'), left_on=['store_id','product_id'], right_index=True, validate='many_to_one')
    output = Path(args.output); output.mkdir(parents=True,exist_ok=True)
    joblib.dump({'model':model,'features':FEATURES,'categories':categories,'train_end':str(pd.Timestamp(val_start).date()),'target':'next-day observed sales'},output/'lightgbm.joblib')
    scores = {name:metrics(test.quantity,test[name]) for name in ('seasonal_naive','moving_average','tsb','lightgbm')}
    for name, score in scores.items():
        valid = test.naive_scale > 0
        score['mase'] = float((np.abs(test.loc[valid, 'quantity']-test.loc[valid, name]) / test.loc[valid, 'naive_scale']).mean()) if valid.any() else None
        score['mase_coverage'] = float(valid.mean())
    by_unit = {unit:{name:metrics(group.quantity,group[name]) for name in ('seasonal_naive','moving_average','tsb','lightgbm')} for unit,group in test.groupby('unit_type')}
    results = {'data':{'source':'synthetic SQLite, read-only','sha256':hashlib.sha256(Path(args.database).read_bytes()).hexdigest(),
        'series':int(raw.groupby(['store_id','product_id']).ngroups),'daily_rows':len(raw),'start':str(raw.day.min().date()),'end':str(raw.day.max().date()),
        'zero_day_fraction':float((raw.quantity==0).mean()),'missing_sales_assumption':'zero observed sales; stockouts unknown'},
        'split':{'train_rows':len(train),'validation_rows':len(val),'test_rows':len(test),'validation_start':str(pd.Timestamp(val_start).date()),'test_start':str(pd.Timestamp(test_start).date()),'approach':'rolling one-day-ahead with observed past test sales'},
        'evaluation_mixed_units_diagnostic':scores, 'evaluation_by_unit':by_unit,
        'model':{'library':'lightgbm','version':lgb.__version__,'seed':42,'best_iteration':model.best_iteration_,'features':FEATURES},
        'limitations':['synthetic data only','zero sales can be stockout-censored','selected series by frequency before validation and test windows','rolling one-day-ahead evaluation is not a multi-day forecast evaluation','mixed-unit aggregate diagnostics are not a meaningful physical error; interpret by-unit results']}
    (output/'metrics.json').write_text(json.dumps(results,indent=2),encoding='utf-8')
    print(json.dumps(results,indent=2))

if __name__ == '__main__':
    p=argparse.ArgumentParser(); p.add_argument('--database',default=str(ROOT/'database/retail_connect.sqlite')); p.add_argument('--output',default=str(ROOT/'ml/artifacts/forecasting')); p.add_argument('--max-series',type=int,default=200); p.add_argument('--validation-days',type=int,default=28); p.add_argument('--test-days',type=int,default=28)
    experiment(p.parse_args())
