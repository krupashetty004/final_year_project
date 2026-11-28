from datetime import date,timedelta
from uuid import uuid4
import pytest
from app.modules.shopping.household import predict_cycle,SavedList,ListItem

def test_repeat_cycle():
    today=date(2026,11,28)
    days=[today-timedelta(days=d) for d in (21,14,7,7)]
    result=predict_cycle(days,today)
    assert result['interval_days']==7 and result['estimated_due']==today
    assert result['observed_purchase_days']==3

def test_insufficient_or_irregular_history():
    today=date(2026,11,28)
    assert predict_cycle([today,today-timedelta(days=7)],today) is None
    assert predict_cycle([today,today-timedelta(days=2),today-timedelta(days=4),today-timedelta(days=90)],today) is None

def test_saved_list_validation():
    i=ListItem(product_id=uuid4(),quantity_milli=1000,unit_type='pcs')
    with pytest.raises(ValueError):SavedList(name='Weekly',items=[i,i])
    with pytest.raises(ValueError):ListItem(product_id=uuid4(),quantity_milli=500,unit_type='pcs')
