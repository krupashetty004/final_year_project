import pytest
from app.agents.intent_draft import validate_draft
from app.agents.live_coordinator import LiveRequest,propose_live
from app.agents.orchestration import snapshots

def test_draft_validated_and_no_tool_payload():
    assert validate_draft('{"normalized_request":"2 kg rice","language":"en"}')['language']=='en'
    with pytest.raises(ValueError):validate_draft('{"normalized_request":"rice","language":"en"}')
    with pytest.raises(ValueError):validate_draft('{"normalized_request":"2 kg rice","language":"en","sql":"DROP TABLE"}')

def test_bounded_refresh(monkeypatch):
    from app.agents import live_coordinator
    calls=[]
    def no_offers(*args):
        calls.append(1);return [],{}
    monkeypatch.setattr(live_coordinator,'offers',no_offers)
    req=LiveRequest(latitude=12,longitude=77,items=[{'product_id':'00000000-0000-0000-0000-000000000001','quantity_milli':1000,'unit_type':'kg'}])
    result=propose_live(None,None,req)
    assert result['status']=='unavailable' and len(calls)==2
    assert result['refresh_count']==1
    assert [c['tool_name'] for c in result['tool_calls']].count('inventory')==2

def test_no_raw_text_in_snapshots():
    req=LiveRequest(latitude=12,longitude=77,text='private raw request')
    a,b=snapshots(req,{'status':'clarification','intent_draft':{'normalized_request':'private'}})
    assert a is None and b is None

@pytest.mark.parametrize('recover',[True,False])
def test_invalid_optimizer_evidence_recovery(monkeypatch,recover):
    from app.agents import live_coordinator as g
    from app.modules.shopping.basket import Offer
    pid='00000000-0000-0000-0000-000000000001'
    offer=Offer(store_id='s',product_id=pid,unit_type='kg',available_milli=1000,unit_price_paise=100,delivery_paise=20,eta_minutes=10)
    facts={('s',pid):{'inventory_id':'stock','store_name':'Store','distance_km':1,'unit_price_paise':100}}
    monkeypatch.setattr(g,'offers',lambda *args:([offer],facts))
    original=g.optimize_basket
    calls=[]
    def tamper(request):
        result=original(request)
        if not calls or not recover:result['total_paise']-=1
        calls.append(1)
        return result
    monkeypatch.setattr(g,'optimize_basket',tamper)
    result=g.propose_live(None,None,g.LiveRequest(latitude=12,longitude=77,items=[{'product_id':pid,'quantity_milli':1000,'unit_type':'kg'}]))
    assert len(calls)==2
    if recover:
        assert result['status']=='customer_approval_required'
        assert result['basket']['total_paise']==120
        assert result['checkout_items']==[{'inventory_id':'stock','quantity':'1','expected_unit_price_paise':100}]
    else:
        assert result['status']=='unavailable' and not result['checkout_items']
        assert result['basket']['status']=='invalid_evidence'
        assert result['trace'].count('pricing:evidence_rejected')==2
