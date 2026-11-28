"""Disposable Compose CI only. Real HTTP via Nginx, no credentials printed."""
import json
import os
from pathlib import Path
from secrets import token_urlsafe
from uuid import uuid4
from decimal import Decimal
from urllib.request import Request,urlopen
from urllib.error import HTTPError
from sqlalchemy import text
from app.database.session import engine
from app.demo_seed import DEMO_ROLES,read_snapshot,prepare,import_snapshot
from app.core.security import hash_password
from app.deploy import HEAD

def request(path,method='GET',payload=None,token=None):
    headers={'Accept':'application/json'}
    if payload is not None:headers['Content-Type']='application/json'
    if token:headers['Authorization']='Bearer '+token
    req=Request('http://web:8080'+path,method=method,headers=headers,
                data=json.dumps(payload).encode() if payload is not None else None)
    try:
        with urlopen(req,timeout=20) as response:
            return response.status,json.loads(response.read()),response.headers
    except HTTPError as e:return e.code,None,e.headers

def main():
    assert os.environ.get('RETAIL_DISPOSABLE_COMPOSE_CI')=='1'
    assert engine.url.host=='postgres' and engine.url.database=='retail_connect' and engine.url.username=='retail_app'
    assert request('/ready')[1]=={'status':'ready','schema_revision':HEAD}
    with engine.connect() as c:
        assert c.execute(text('SELECT count(*) FROM public.users')).scalar_one()==0
        role=c.execute(text("SELECT rolsuper,rolcreatedb,rolcreaterole,rolreplication,rolbypassrls FROM pg_roles WHERE rolname=current_user")).one()
        assert tuple(role)==(False,False,False,False,True)
        assert not c.execute(text("SELECT has_schema_privilege(current_user,'public','CREATE') OR has_database_privilege(current_user,current_database(),'TEMP') OR has_table_privilege(current_user,'public.alembic_version','INSERT,UPDATE,DELETE,TRUNCATE')")).scalar_one()
        assert not c.execute(text("SELECT has_table_privilege(current_user,'public.users','TRUNCATE')")).scalar_one()
    from sqlalchemy.exc import DBAPIError
    for statement in ('CREATE TABLE public.ci_forbidden(id int)','CREATE TEMP TABLE ci_forbidden(id int)','UPDATE public.alembic_version SET version_num=version_num','TRUNCATE public.users'):
        try:
            with engine.begin() as c:c.execute(text(statement))
        except DBAPIError as exc:assert getattr(exc.orig,'sqlstate',None)=='42501'
        else:raise AssertionError('Runtime role unexpectedly authorized a forbidden action')
    print('Verified non-superuser runtime role, denied DDL, temporary tables, version edits and truncate.')
    data=read_snapshot(Path('/fixture/retail_connect.sqlite'))
    passwords={role:token_urlsafe(24) for role in DEMO_ROLES}
    selected,store,shift=prepare(data,{role:hash_password(pw) for role,pw in passwords.items()},True)
    import_snapshot(engine,data,shift)
    tokens={}
    for role,pw in passwords.items():
        status,login,_=request('/live-api/v1/auth/login','POST',{'email':'demo-'+role+'@example.invalid','password':pw})
        assert status==200,'Login failed: '+role
        token=login['access_token']
        tokens[role]=token
        status,me,headers=request('/live-api/v1/auth/me',token=token)
        assert status==200 and me['role']==role
        assert 'no-store' in headers.get('Cache-Control','')
        if role=='customer':
            status,products,_=request('/live-api/v1/shopping/catalogue?q=rice',token=token)
            assert status==200 and len(products)>0
        print('Verified container proxy role:',role)
    verify_order(tokens,selected,store)
    assert request('/api/v1/auth/me')[0]==404
    assert request('/live-api/v1/auth/me')[0]==401
    print('Verified actual Compose readiness, seed, four role logins, protected API and live catalogue through Nginx.')

def verify_order(tokens,selected,store):
    """Commit a synthetic isolated SKU journey through the actual HTTP proxy."""
    sid=str(store['id'])
    product,inv,batch=[str(uuid4()) for _ in range(3)]
    loc={'latitude':float(store['latitude']),'longitude':float(store['longitude'])}
    with engine.begin() as c:
        c.execute(text("""INSERT INTO public.products(id,sku_code,name,brand,category,unit_type,
            pack_size_value,pack_size_unit,mrp_paise,default_cost_paise,expiry_category,is_synthetic)
            VALUES(:id,:sku,'Container CI Rice','CI','Test','kg',1,'kg',10000,6000,'grocery',true)"""),
            {'id':product,'sku':product.replace('-','')})
        c.execute(text("""INSERT INTO public.store_inventory(id,store_id,product_id,available_qty,reserved_qty,
            unit_type,selling_price_paise,cost_price_paise,mrp_paise)
            VALUES(:id,:store,:product,5,0,'kg',9000,6000,10000)"""),
            {'id':inv,'store':sid,'product':product})
        c.execute(text("""INSERT INTO public.stock_batches(id,store_inventory_id,store_id,product_id,
            batch_code,initial_qty,remaining_qty,cost_price_paise,expiry_date)
            VALUES(:id,:inv,:store,:product,'container-ci',5,5,6000,current_date+10)"""),
            {'id':batch,'inv':inv,'store':sid,'product':product})
    def call(role,method,path,payload=None,expected=200):
        status,result,_=request('/live-api/v1'+path,method,payload,tokens[role])
        assert status==expected,(role,method,path,status,expected)
        return result
    def stock():
        with engine.connect() as c:
            return c.execute(text('SELECT available_qty,reserved_qty FROM public.store_inventory WHERE id=:id'),{'id':inv}).one()
    p=call('customer','POST','/shopping/proposal',{**loc,'items':[{'product_id':product,'quantity_milli':2000,'unit_type':'kg'}],'budget_paise':23000})
    assert p['status']=='customer_approval_required'
    assert stock()==(Decimal(5),Decimal(0))
    session=p['session_id']
    a=call('customer','POST',f'/shopping/sessions/{session}/approve',{'revision':1})
    oid=a['order_id']; base='/commerce/orders/'+oid
    assert stock()==(Decimal(5),Decimal(2))
    assert call('customer','POST',f'/shopping/sessions/{session}/approve',{'revision':1})['order_id']==oid
    call('customer','POST',base+'/assign-rider',{'verified_load_kg':'2'},403)
    q=call('customer','POST',base+'/delivery-quote',loc)
    assert q['merchandise_total_paise']==18000 and q['payable_paise']<=23000
    call('customer','POST',base+'/confirm-delivery-quote',{**loc,'address':'Container synthetic destination','expected_fee_paise':q['delivery_fee_paise']})
    call('owner','POST',base+'/stores/'+sid+'/prepare')
    call('delivery_partner','PUT','/commerce/rider/profile',{**loc,'capacity_kg':'10','available':True})
    assignment=call('admin','POST',base+'/assign-rider',{'verified_load_kg':'2'})
    assert assignment['rider_id']==str(selected['delivery_partner'])
    call('delivery_partner','POST',base+'/rider/accept')
    call('delivery_partner','POST',base+'/rider/pickups/'+sid)
    call('delivery_partner','POST',base+'/rider/arrive',{'collected_paise':q['payable_paise']-1},409)
    call('delivery_partner','POST',base+'/rider/arrive',{'collected_paise':q['payable_paise']})
    assert call('customer','POST',base+'/confirm-receipt')['status']=='delivered'
    assert call('customer','POST',base+'/confirm-receipt')['replayed']
    assert stock()==(Decimal(3),Decimal(0))
    with engine.connect() as c:
        assert c.execute(text('SELECT remaining_qty FROM public.stock_batches WHERE id=:id'),{'id':batch}).scalar_one()==Decimal(3)
        assert c.execute(text('SELECT count(*),sum(quantity),sum(total_revenue_paise) FROM public.sales WHERE store_id=:store AND product_id=:product'),{'store':sid,'product':product}).one()==(1,Decimal(2),18000)
        assert c.execute(text('SELECT status FROM public.commerce_payments WHERE order_id=:id'),{'id':oid}).scalar_one()=='collected'
    print('Verified actual container order journey through Nginx and restricted DB role: approval, reservation, preparation, rider, COD, receipt replay and stock conservation.')

if __name__=='__main__':main()
