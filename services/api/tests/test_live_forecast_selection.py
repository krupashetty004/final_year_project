from app.modules.forecasting.live_selection import select_live

def test_weekly_signal_selects_seasonal():
    result=select_live([1,2,3,4,5,6,7]*13,7)
    assert result['model']=='seasonal_naive'
    assert result['forecast_daily']==[1,2,3,4,5,6,7]
    assert result['validation_folds']==4
    assert result['validation_metrics']['seasonal_naive']['mae']==0

def test_sparse_and_short_fallback():
    assert select_live([2,0,0],7)['model']=='tsb'
    result=select_live([0]*90,30)
    assert result['model']=='tsb'
    assert result['validation_metrics']['tsb']['wape'] is None
    assert result['forecast_daily']==[0]*30

def test_missing_targets_not_zero():
    values=[1.0]*90
    values[-2]=None
    result=select_live(values,7)
    assert result['validation_samples']<28
    assert 'seasonal_naive' not in result['validation_metrics']
    assert all(v['mae']>=0 for v in result['validation_metrics'].values())

def test_horizons_and_bounds():
    for horizon in (7,14,30):
        result=select_live([2.0]*90,horizon)
        assert len(result['forecast_daily'])==horizon
        assert result['validation_folds']>=2
