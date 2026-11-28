from datetime import date, timedelta
from decimal import Decimal
from random import Random
import pytest
from app.agents.waste_projection import project, scenarios

TODAY = date(2026, 11, 28)


def batch(id, qty=5, held=0, expiry=2, created=0, cost=100, status='active'):
    return dict(id=id, remaining_qty=qty, held=held, expiry_date=None if expiry is None else TODAY+timedelta(days=expiry), created_at_utc=TODAY+timedelta(days=created), cost_price_paise=cost, status=status)


def test_fefo_vs_fifo():
    rows=[batch('older', expiry=10, created=-10), batch('urgent', expiry=1, created=-2)]
    fefo=project(rows,[2]*7,TODAY)
    fifo=project(rows,[2]*7,TODAY,policy='fifo')
    assert Decimal(fefo['expired_qty'])==1
    assert Decimal(fifo['expired_qty'])==5
    assert fefo['expired_cost_paise']==100 and fifo['expired_cost_paise']==500


def test_reserved_and_expired_excluded():
    rows=[batch('a',held=3,expiry=0),batch('b',expiry=-1),batch('c',status='expired'),batch('d',expiry=None)]
    r=project(rows,[0]*7,TODAY)
    assert Decimal(r['initial_free_qty'])==7
    assert Decimal(r['expired_qty'])==2 and Decimal(r['remaining_qty'])==5


def test_expiry_day_inclusive():
    r=project([batch('a',expiry=0)],[5]+[0]*6,TODAY)
    assert Decimal(r['sold_qty'])==5 and Decimal(r['expired_qty'])==0


def test_missing_history():
    assert scenarios([batch('a')],3,2,TODAY)['status']=='insufficient_history'


def test_scenarios_monotonic():
    r=scenarios([batch('a',qty=10,expiry=1)],56,10,TODAY)['scenarios']
    assert [Decimal(r[k]['expired_qty']) for k in ('low','base','high')]==[8,6,4]


@pytest.mark.parametrize('rows,daily', [([batch('a',held=6)],[1]*7),([batch('a'),batch('a')],[1]*7),([batch('a',cost=-1)],[1]*7),([batch('a')],[float('nan')]*7),([batch('a')],[-1]*7)])
def test_invalid(rows,daily):
    with pytest.raises(ValueError):project(rows,daily,TODAY)


def test_randomized_conservation_and_ordering():
    rng=Random(21)
    for _ in range(500):
        rows=[batch(str(i),qty=rng.randint(1,20),expiry=rng.randint(0,10),created=-rng.randint(1,20)) for i in range(5)]
        daily=[rng.randint(0,8) for _ in range(7)]
        a=project(rows,daily,TODAY)
        b=project(rows,daily,TODAY,policy='fifo')
        assert Decimal(a['expired_qty'])<=Decimal(b['expired_qty'])
        assert a==project(list(reversed(rows)),daily,TODAY)
        assert Decimal(a['initial_free_qty'])==sum(Decimal(a[k]) for k in ('sold_qty','expired_qty','remaining_qty'))
