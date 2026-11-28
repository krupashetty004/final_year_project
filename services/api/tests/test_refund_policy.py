from decimal import Decimal
from random import Random
import pytest
from app.modules.commerce.refund_policy import damage_scope, writeoff_quantities, full_refund


def test_damage_scope():
    assert damage_scope(['a','b'],['b'],False,True)=={'b'}
    assert damage_scope(['a'],[],True,False)==set()


@pytest.mark.parametrize('returned,damaged,sellable,attested', [(['a'],['b'],False,True),(['a','a'],[],True,False),(['a'],['a','a'],False,True),(['a'],[],False,True),(['a'],['a'],True,True),(['a'],['a'],False,False),(['a'],[],True,True)])
def test_invalid_scope(returned,damaged,sellable,attested):
    with pytest.raises(ValueError):damage_scope(returned,damaged,sellable,attested)


def test_writeoff():
    assert writeoff_quantities(10,4,2,5,3)==(Decimal(8),Decimal(2),Decimal(3))


@pytest.mark.parametrize('args',[(10,4,5,8,0),(10,11,2,8,0),(10,4,2,4,3),(10,4,0,8,0),(10,4,2,8,-1),(10,4,'NaN',8,0)])
def test_invalid_writeoff(args):
    with pytest.raises(ValueError):writeoff_quantities(*args)


def test_randomized_writeoff():
    rng=Random(31)
    for _ in range(1000):
        q=Decimal(rng.randint(1,10000))/1000
        held=Decimal(rng.randint(0,10000))/1000
        free=Decimal(rng.randint(0,10000))/1000
        on_hand=q+held+free
        a,r,b=writeoff_quantities(on_hand,q+held,q,on_hand,held)
        assert a-r==free and b==a and r==held


def payment(status='collected',at='now',amount=12345):
    return dict(status=status,collected_at=at,amount_paise=amount)


def test_full_refund():
    assert full_refund('delivered','delivered',payment(),12345,True)==12345


@pytest.mark.parametrize('order,delivery,p,amount,attested',[('picked_up','arrived',payment(),12345,True),('delivered','delivered',payment('refunded'),12345,True),('delivered','delivered',payment(at=None),12345,True),('delivered','delivered',payment(),12344,True),('delivered','delivered',payment(),12345,False),('delivered','delivered',payment(),True,True),('delivered','delivered',None,12345,True)])
def test_invalid_refund(order,delivery,p,amount,attested):
    with pytest.raises(ValueError):full_refund(order,delivery,p,amount,attested)
