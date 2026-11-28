import pytest
from app.modules.forecasting.live_selection import select_live
from app.modules.forecasting.seasonal_trend import seasonal_trend

@pytest.mark.parametrize('horizon',[7,14,30])
def test_trend_selected_and_independent_holdout(horizon):
    data=[10+.12*i+(i%7)*.7 for i in range(150)]
    result=select_live(data[:-horizon],horizon)
    assert result['model']=='seasonal_trend'
    assert max(abs(a-b) for a,b in zip(result['forecast_daily'],data[-horizon:]))<.01

def test_stable_weekly_baseline_wins_tie():
    assert select_live([1,2,3,4,5,6,7]*13,7)['model']=='seasonal_naive'

def test_sparse_and_missing_coverage():
    assert select_live([1,0,0,0,0,0,0]*13,7)['model']!='seasonal_trend'
    with pytest.raises(ValueError):seasonal_trend([None if i%7==0 else 2 for i in range(90)],7)

def test_missing_is_not_zero():
    data=[10+.12*i+(i%7)*.7 if i%13 else None for i in range(120)]
    predicted=seasonal_trend(data,7)
    assert max(abs(a-(10+.12*i+(i%7)*.7)) for i,a in enumerate(predicted,120))<.01

def test_bounds_and_invalid_values():
    assert all(0<=v<=100 for v in seasonal_trend([50-i for i in range(42)],30))
    with pytest.raises(ValueError):seasonal_trend([1]*27+[float('nan')],7)
