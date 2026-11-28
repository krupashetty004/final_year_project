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
