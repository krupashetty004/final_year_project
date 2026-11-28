from random import Random
import pytest
from app.modules.pricing.rounding import rounded_price
from app.modules.forecasting.history import observed_history


def inventory(current, cost=0, mrp=10000, margin=0):
    return dict(selling_price_paise=current, cost_price_paise=cost, mrp_paise=mrp, min_margin_bps=margin)


def proposal(price):
    return dict(status='approval_required', proposed_price_paise=price)


@pytest.mark.parametrize('current,price,expected', [(99,97,97),(101,103,103),(100,99,99),(100,101,101),(9100,8372,8400),(105,99,100),(195,198,200)])
def test_price_direction(current, price, expected):
    assert rounded_price(inventory(current), proposal(price)) == expected


@pytest.mark.parametrize('price', [None,True,100.0,89,111,100])
def test_invalid_or_unchanged_price(price):
    assert rounded_price(inventory(100), proposal(price)) is None


def test_cost_and_mrp_constraints():
    assert rounded_price(inventory(1000, cost=900, margin=1000), proposal(980)) is None
    assert rounded_price(inventory(1000, mrp=1010), proposal(1020)) is None
    assert rounded_price(inventory(1000), dict(status='no_change', proposed_price_paise=900)) is None


def test_randomized_price_direction_and_bounds():
    rng=Random(26)
    for _ in range(5000):
        current=rng.randrange(1,20000); cost=rng.randrange(current+1); margin=rng.randrange(5001); mrp=current+rng.randrange(1000)
        floor=max(1,(current*9+9)//10,(cost*(10000+margin)+9999)//10000)
        ceiling=min(mrp,current*11//10)
        if floor>ceiling:continue
        p=rng.randint(floor,ceiling)
        v=rounded_price(inventory(current,cost,mrp,margin),proposal(p))
        if p==current:assert v is None
        else:
            assert floor<=v<=ceiling
            assert (v-current)*(p-current)>0


def test_history_preserves_day_alignment_and_internal_zeros():
    data=[0.,0.,2.,0.,3.,0.]
    assert observed_history(data)==[None,None,2.,0.,3.,0.]
    assert data==[0.,0.,2.,0.,3.,0.]
    assert observed_history([2.])==[2.]


@pytest.mark.parametrize('data', [[],[0,0],[-1,2],[float('nan'),1],[float('inf'),2]])
def test_invalid_history(data):
    with pytest.raises(ValueError):observed_history(data)
