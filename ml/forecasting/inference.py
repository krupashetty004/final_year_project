"""Recursive inference and inventory planning using an explicitly loaded artifact."""
from datetime import timedelta
from math import ceil, sqrt
import joblib
import numpy as np
import pandas as pd


def forecast(artifact_path, history, last_date, category, horizon=7):
    if len(history) < 28 or not 1 <= horizon <= 30 or any(not np.isfinite(x) or x < 0 for x in history):
        raise ValueError('provide 28 nonnegative observed days and horizon 1-30')
    artifact = joblib.load(artifact_path)  # Load only trusted local artifacts.
    if category not in artifact['categories']:
        raise ValueError('unknown category')
    data = list(map(float,history)); day = pd.Timestamp(last_date)
    predictions = []
    for _ in range(horizon):
        day += timedelta(days=1)
        row = {'dow':day.dayofweek,'month':day.month,'lag1':data[-1],'lag7':data[-7],'lag14':data[-14],
               'mean7':np.mean(data[-7:]),'mean28':np.mean(data[-28:]),'nonzero28':np.mean(np.array(data[-28:])>0),
               'category_code':artifact['categories'].index(category)}
        value = max(0.0,float(artifact['model'].predict(pd.DataFrame([row])[artifact['features']])[0]))
        predictions.append(value); data.append(value)
    return predictions


def replenishment(forecasts, on_hand, reserved, incoming, lead_days, daily_error_std, pack_size, service_z=1.645):
    values = [on_hand,reserved,incoming,daily_error_std,pack_size,service_z]
    if any(not np.isfinite(x) or x < 0 for x in values) or pack_size <= 0 or reserved > on_hand:
        raise ValueError('invalid stock or planning inputs')
    if not 1 <= lead_days <= len(forecasts) or any(not np.isfinite(x) or x < 0 for x in forecasts):
        raise ValueError('forecast must cover a positive lead time')
    safety = service_z * daily_error_std * sqrt(lead_days)
    reorder_point = sum(forecasts[:lead_days]) + safety
    net_stock = on_hand - reserved + incoming
    order = ceil(max(0.0,reorder_point-net_stock)/pack_size)*pack_size
    return {'safety_stock':safety,'reorder_point':reorder_point,'net_stock':net_stock,'order_quantity':order,
            'assumption':'on_hand includes reserved stock; incoming is expected within lead time'}
