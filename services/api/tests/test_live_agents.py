import pytest
from app.agents.live_coordinator import LiveRequest,propose_live
from app.modules.pricing.merchant_live import rounded_price

def test_explicit_items_validation():
    with pytest.raises(ValueError):
        LiveRequest(latitude=12,longitude=77,items=[{'product_id':'invalid','quantity_milli':1000,'unit_type':'kg'}])
    with pytest.raises(ValueError):
        LiveRequest(latitude=12,longitude=77,items=[{'product_id':'00000000-0000-0000-0000-000000000001','quantity_milli':500,'unit_type':'pcs'}])

def test_clarification_before_db_access():
    result=propose_live(None,None,LiveRequest(latitude=12,longitude=77,text='rice'))
    assert result['status']=='clarification'

def test_live_basket_uses_server_offers(monkeypatch):
    from app.agents import live_coordinator
    from app.modules.shopping.basket import Offer
    pid='00000000-0000-0000-0000-000000000001'
    monkeypatch.setattr(live_coordinator,'offers',lambda *args:([Offer(store_id='s',product_id=pid,unit_type='kg',available_milli=2000,unit_price_paise=9000,delivery_paise=2000,eta_minutes=10)],{('s',pid):{'inventory_id':'inventory','store_name':'store','distance_km':0,'unit_price_paise':9000}}))
    result=propose_live(None,None,LiveRequest(latitude=12,longitude=77,items=[{'product_id':pid,'quantity_milli':1000,'unit_type':'kg'}]))
    assert result['status']=='customer_approval_required'
    assert result['checkout_items'][0]['expected_unit_price_paise']==9000
    assert result['basket']['total_paise']==11000

def test_rounded_price_constraints():
    inv={'selling_price_paise':10000,'cost_price_paise':8000,'min_margin_bps':1000,'mrp_paise':11000}
    assert rounded_price(inv,{'status':'approval_required','proposed_price_paise':9230})==9200
    assert rounded_price({**inv,'cost_price_paise':10000}, {'status':'approval_required','proposed_price_paise':9230}) is None
    assert rounded_price({**inv,'cost_price_paise':10000}, {'status':'approval_required','proposed_price_paise':11000})==11000
