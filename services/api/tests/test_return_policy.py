import pytest
from app.modules.commerce.return_policy import return_mode


def payment(status='pending', collected_at=None, amount=20000):
    return dict(status=status, collected_at=collected_at, amount_paise=amount)


@pytest.mark.parametrize('state', ['picking_up', 'picked_up'])
def test_unpaid(state):
    assert return_mode(state,state,payment(),True,None)=='returned_cancelled'


def test_paid_before_receipt():
    assert return_mode('picked_up','arrived',payment('cash_reported'),False,20000)=='cash_return_cancelled'


@pytest.mark.parametrize('order,delivery,p,flag,refund',[
    ('picked_up','arrived',payment('cash_reported'),True,None),
    ('picked_up','arrived',payment('cash_reported'),False,19999),
    ('picked_up','arrived',payment('cash_reported'),False,20001),
    ('picked_up','arrived',payment('cash_reported'),True,20000),
    ('picked_up','picked_up',payment(),False,20000),
    ('picked_up','picked_up',payment(),False,None),
    ('delivered','delivered',payment('collected','timestamp'),False,20000),
    ('picked_up','arrived',payment('cash_reported','timestamp'),False,20000),
    ('picked_up','arrived',None,False,20000),
    ('picked_up','arrived',payment('cash_reported'),False,True),
    ('picked_up','arrived',payment('cash_reported'),False,20000.0),
    ('picked_up','arrived',payment('cash_reported'),False,0),
])
def test_reject(order,delivery,p,flag,refund):
    with pytest.raises(ValueError):return_mode(order,delivery,p,flag,refund)
