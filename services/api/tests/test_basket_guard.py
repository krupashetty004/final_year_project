from copy import deepcopy
from types import SimpleNamespace
from random import Random
import pytest
from app.agents.basket_guard import checked_basket


def fixture():
    req=[dict(product_id='a',quantity_milli=1500,unit_type='kg'),dict(product_id='b',quantity_milli=1000,unit_type='pcs')]
    offers=[SimpleNamespace(store_id='s',product_id=r['product_id'],unit_type=r['unit_type'],available_milli=3000,unit_price_paise=101,delivery_paise=20,eta_minutes=10) for r in req]
    facts={('s',r['product_id']):dict(inventory_id=r['product_id'],store_name='Store',distance_km=1,unit_price_paise=101) for r in req}
    plan=dict(status='optimal',items=[dict(**r,store_id='s',price_paise=152 if r['product_id']=='a' else 101) for r in req],stores=['s'],delivery_paise=20,total_paise=273,estimated_eta_minutes=10)
    return plan,req,offers,facts


def test_valid_and_input_unchanged():
    p,r,o,f=fixture(); before=deepcopy(p)
    result,lines=checked_basket(p,r,o,f,273,'single_store')
    assert p==before and result['items'][0]['inventory_id']=='a'
    assert lines==[dict(inventory_id='a',quantity='1.5',expected_unit_price_paise=101),dict(inventory_id='b',quantity='1',expected_unit_price_paise=101)]

@pytest.mark.parametrize('key,value',[('product_id','c'),('store_id','x'),('quantity_milli',1499),('quantity_milli',1500.0),('unit_type','g'),('price_paise',151)])
def test_bad_line(key,value):
    p,r,o,f=fixture();p['items'][0][key]=value
    with pytest.raises(ValueError):checked_basket(p,r,o,f,273,'cheapest')

@pytest.mark.parametrize('key,value',[('stores',['s','x']),('delivery_paise',0),('total_paise',272),('estimated_eta_minutes',9),('status','unavailable')])
def test_bad_summary(key,value):
    p,r,o,f=fixture();p[key]=value
    with pytest.raises(ValueError):checked_basket(p,r,o,f,273,'cheapest')


def test_budget_and_missing_or_conflicting_facts():
    p,r,o,f=fixture()
    with pytest.raises(ValueError):checked_basket(p,r,o,f,272,'cheapest')
    f['s','a']['unit_price_paise']=100
    with pytest.raises(ValueError):checked_basket(p,r,o,f,273,'cheapest')
    del f['s','a']
    with pytest.raises(ValueError):checked_basket(p,r,o,f,273,'cheapest')


def test_duplicate_and_insufficient_stock():
    p,r,o,f=fixture();p['items'][1]=deepcopy(p['items'][0])
    with pytest.raises(ValueError):checked_basket(p,r,o,f,273,'cheapest')
    p,r,o,f=fixture();o[0].available_milli=1499
    with pytest.raises(ValueError):checked_basket(p,r,o,f,273,'cheapest')


def test_randomized_valid_and_one_paise_tamper():
    rng=Random(22)
    for _ in range(500):
        p,r,o,f=fixture();quantity=rng.randrange(1,3001);price=rng.randrange(1,100000)
        r[0]['quantity_milli']=p['items'][0]['quantity_milli']=quantity
        o[0].unit_price_paise=f['s','a']['unit_price_paise']=price
        p['items'][0]['price_paise']=(price*quantity+999)//1000
        p['total_paise']=p['items'][0]['price_paise']+121
        checked_basket(p,r,o,f,p['total_paise'],'cheapest')
        p['total_paise']-=1
        with pytest.raises(ValueError):checked_basket(p,r,o,f,None,'cheapest')
