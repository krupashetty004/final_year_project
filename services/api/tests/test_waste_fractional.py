from datetime import date,timedelta
from decimal import Decimal
from random import Random
from app.agents.waste_projection import scenarios


def test_fractional_observed_rate_conservation():
    today=date(2026,11,28)
    rng=Random(22)
    for _ in range(500):
        rows=[dict(id=str(i),remaining_qty=Decimal(rng.randrange(1,100000))/1000,held=Decimal(0),expiry_date=today+timedelta(days=i),created_at_utc=today,cost_price_paise=101,status='active') for i in range(5)]
        r=scenarios(rows,Decimal(rng.randrange(1,100000))/1000,3,today)
        for s in r['scenarios'].values():
            assert Decimal(s['initial_free_qty'])==sum(Decimal(s[k]) for k in ('sold_qty','expired_qty','remaining_qty'))
        assert Decimal(r['scenarios']['low']['expired_qty'])>=Decimal(r['scenarios']['base']['expired_qty'])>=Decimal(r['scenarios']['high']['expired_qty'])
