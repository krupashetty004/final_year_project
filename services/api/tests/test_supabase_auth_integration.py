"""Opt-in disposable PostgreSQL integration test. Uses a single outer transaction and rolls it back."""
import os,uuid
from types import SimpleNamespace
from unittest.mock import patch
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine,text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session
from app.core.config import Settings
from app.database.session import get_db
from app.main import app
from app.modules.auth import router as auth

@pytest.mark.skipif(os.environ.get('RUN_LOCAL_DB_INTEGRATION')!='1',reason='explicit opt-in required')
def test_authentication_with_rolled_back_real_postgres():
    url=Settings().DATABASE_URL; parsed=make_url(url)
    assert parsed.host in ('localhost','127.0.0.1','::1') and parsed.database=='retail_connect_test', 'Use disposable local retail_connect_test only'
    engine=create_engine(url,hide_parameters=True,connect_args={'connect_timeout':10})
    email=f'codex-test-{uuid.uuid4().hex}@example.invalid'
    conn=engine.connect(); outer=conn.begin(); session=Session(bind=conn,join_transaction_mode='create_savepoint',expire_on_commit=False)
    try:
        app.dependency_overrides[get_db]=lambda:session
        auth._attempts.clear()
        with patch.object(auth,'get_settings',return_value=SimpleNamespace(JWT_SECRET='isolated-test-secret-with-at-least-32-bytes',ACCESS_TOKEN_EXPIRE_MINUTES=30)):
            client=TestClient(app)
            response=client.post('/api/v1/auth/register',json={'email':email,'password':'temporary test password','full_name':'Integration Test'})
            assert response.status_code==201
            login=client.post('/api/v1/auth/login',json={'email':email,'password':'temporary test password'})
            assert login.status_code==200
            me=client.get('/api/v1/auth/me',headers={'Authorization':'Bearer '+login.json()['access_token']})
            assert me.status_code==200 and me.json()['role']=='customer'
            assert client.post('/api/v1/auth/logout',headers={'Authorization':'Bearer '+login.json()['access_token']}).status_code==200
            assert client.get('/api/v1/auth/me',headers={'Authorization':'Bearer '+login.json()['access_token']}).status_code==401
    finally:
        app.dependency_overrides.clear(); auth._attempts.clear(); session.close(); outer.rollback(); conn.close()
    with engine.connect() as check:
        assert check.execute(text('select count(*) from public.users where email=:email'),{'email':email}).scalar_one()==0
    engine.dispose()
@pytest.mark.skipif(os.environ.get('RUN_LOCAL_DB_INTEGRATION')!='1',reason='explicit opt-in required')
def test_forecasting_live_sales_and_owner_isolation():
    from datetime import datetime,timedelta,timezone
    from app.modules.auth.router import current_user
    url=Settings().DATABASE_URL; parsed=make_url(url)
    assert parsed.host in ('localhost','127.0.0.1','::1') and parsed.database=='retail_connect_test', 'Use disposable local retail_connect_test only'
    engine=create_engine(url,hide_parameters=True,connect_args={'connect_timeout':10})
    user_id,store_id,product_id=uuid.uuid4(),uuid.uuid4(),uuid.uuid4()
    conn=engine.connect(); outer=conn.begin(); session=Session(bind=conn,join_transaction_mode='create_savepoint',expire_on_commit=False)
    try:
        session.execute(text("insert into public.users(id,email,password_hash,full_name,role) values (:id,:email,'unused','Test owner','owner')"),{'id':user_id,'email':f'{user_id.hex}@example.invalid'})
        session.execute(text("insert into public.stores(id,owner_id,store_code,name,address,city,state,pincode,latitude,longitude) values (:id,:owner,:code,'Test','Test','Test','Test','000000',12,77)"),{'id':store_id,'owner':user_id,'code':store_id.hex[:24]})
        session.execute(text("insert into public.products(id,sku_code,name,brand,category,unit_type,pack_size_value,pack_size_unit,mrp_paise,default_cost_paise,expiry_category) values (:id,:sku,'Test','Test','Test','kg',1,'kg',100,80,'grocery')"),{'id':product_id,'sku':product_id.hex})
        session.execute(text("insert into public.store_inventory(store_id,product_id,available_qty,reserved_qty,unit_type,selling_price_paise,cost_price_paise,mrp_paise) values (:store,:product,10,3,'kg',90,80,100)"),{'store':store_id,'product':product_id})
        session.execute(text("insert into public.sales(store_id,product_id,sold_at_utc,quantity,unit_type,unit_selling_price_paise,unit_cost_paise,total_revenue_paise) values (:store,:product,:sold,2,'kg',90,80,180)"),{'store':store_id,'product':product_id,'sold':datetime.now(timezone.utc)-timedelta(days=1)})
        session.flush()
        app.dependency_overrides[get_db]=lambda:session
        app.dependency_overrides[current_user]=lambda:SimpleNamespace(id=user_id,role='owner')
        client=TestClient(app); path=f'/api/v1/forecasting/stores/{store_id}/products/{product_id}'
        response=client.get(path); assert response.status_code==200 and response.json()['sellable_stock']=='7.000'
        app.dependency_overrides[current_user]=lambda:SimpleNamespace(id=uuid.uuid4(),role='owner')
        assert client.get(path).status_code==404
    finally:
        app.dependency_overrides.clear(); session.close(); outer.rollback(); conn.close()
    with engine.connect() as check:
        assert check.execute(text('select count(*) from public.stores where id=:id'),{'id':store_id}).scalar_one()==0
    engine.dispose()
