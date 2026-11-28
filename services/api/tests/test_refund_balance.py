from random import Random
import pytest
from app.modules.commerce.refund_balance import refund_balance


def payment(status='collected', amount=10000, at='now'):
    return dict(status=status, amount_paise=amount, collected_at=at)


def apply(p, prior, amount, **kw):
    return refund_balance('delivered','delivered',p,prior,amount,True,**kw)


def test_partial_and_final():
    assert apply(payment(),0,3000)==dict(status='partially_refunded',amount_paise=3000,refunded_total_paise=3000,remaining_paise=7000)
    assert apply(payment('partially_refunded'),3000,7000)==dict(status='refunded',amount_paise=7000,refunded_total_paise=10000,remaining_paise=0)


@pytest.mark.parametrize('p,prior,amount',[(payment(),0,10001),(payment(),1,1),(payment('partially_refunded'),0,1),(payment('partially_refunded'),3000,7001),(payment('refunded'),10000,1),(payment(at=None),0,1),(payment(),0,True),(payment(),0,1.0),(payment(),0,0),(payment(),-1,1)])
def test_invalid(p,prior,amount):
    with pytest.raises(ValueError):apply(p,prior,amount)


def test_full_compatibility():
    assert apply(payment(),0,10000,full_only=True)['status']=='refunded'
    with pytest.raises(ValueError):apply(payment(),0,9999,full_only=True)
    with pytest.raises(ValueError):apply(payment('partially_refunded'),1,9999,full_only=True)


def test_randomized_conservation():
    rng=Random(32)
    for _ in range(1000):
        total=rng.randint(2,1000000);first=rng.randint(1,total-1)
        a=apply(payment(amount=total),0,first)
        b=apply(payment('partially_refunded',total),first,total-first)
        assert a['remaining_paise']+first==total and b['remaining_paise']==0 and b['refunded_total_paise']==total
        with pytest.raises(ValueError):apply(payment('partially_refunded',total),first,total-first+1)
