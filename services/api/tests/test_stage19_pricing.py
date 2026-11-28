from random import Random
from app.modules.pricing.engine import PricingInput,propose


def test_no_stock_no_markdown():
    p=propose(PricingInput(cost_paise=5000,current_paise=8000,mrp_paise=9000,min_margin_bps=1000,sellable_qty=0,forecast_daily_qty=1,days_to_expiry=3,nearby_median_price_paise=6000))
    assert p.status=='no_change' and not p.approval_required and p.proposed_price_paise==8000


def test_randomized_price_invariants():
    rng=Random(73)
    for _ in range(2000):
        mrp=rng.randrange(100,20000);current=rng.randrange(1,mrp+1);cost=rng.randrange(mrp+1)
        margin=rng.randrange(4001);change=rng.randrange(2001)
        x=PricingInput(cost_paise=cost,current_paise=current,mrp_paise=mrp,min_margin_bps=margin,max_change_bps=change,sellable_qty=rng.randrange(100),forecast_daily_qty=rng.randrange(20),days_to_expiry=rng.randrange(-1,40),price_already_changed_today=rng.random()<.1,nearby_median_price_paise=rng.randrange(1,mrp+1))
        p=propose(x)
        if p.approval_required:
            v=p.proposed_price_paise
            assert 0<v<=mrp and v*10000>=cost*(10000+margin)
            assert current*(10000-change)<=v*10000<=current*(10000+change)
            assert x.sellable_qty>0 and not x.price_already_changed_today and x.days_to_expiry>0
        else:assert p.status!='approval_required'
