"""Opt-in PostgreSQL test: new commerce DDL and fixtures are rolled back together."""
import importlib.util,os,uuid
from pathlib import Path
from decimal import Decimal
import pytest
from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import create_engine,text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session
from app.core.config import Settings
from app.modules.commerce.contracts import CheckoutRequest
from app.modules.commerce.service import checkout,cancel,prepare_store,expire_stale,CommerceError

@pytest.mark.skipif(os.environ.get('RUN_SUPABASE_INTEGRATION')!='1',reason='explicit opt-in required')
def test_reservation_transaction_and_rollback():
    url=Settings().DATABASE_URL; parsed=make_url(url); ref='dwkpwriofssxmlgvyfyt'
    assert parsed.host==f'db.{ref}.supabase.co' or (parsed.host and parsed.host.endswith('.pooler.supabase.com') and parsed.username==f'postgres.{ref}')
    engine=create_engine(url,hide_parameters=True,connect_args={'connect_timeout':10})
    conn=engine.connect(); outer=conn.begin(); session=Session(bind=conn,join_transaction_mode='create_savepoint')
    try:
        existing=conn.execute(text("select to_regclass('public.commerce_orders')")).scalar_one()
        path=Path(__file__).resolve().parents[1]/'alembic'/'versions'/'0003_commerce_core.py'
        spec=importlib.util.spec_from_file_location('commerce_migration_test',path); mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
        if existing is None:
            with Operations.context(MigrationContext.configure(conn)): mod.upgrade()
        owner,customer,other,store,product,inv,batch=[uuid.uuid4() for _ in range(7)]
        for id,role in ((owner,'owner'),(customer,'customer'),(other,'customer')):
            session.execute(text("insert into public.users(id,email,password_hash,full_name,role) values (:id,:email,'unused','Test',:role)"),{'id':id,'email':f'{id.hex}@example.invalid','role':role})
        session.execute(text("insert into public.stores(id,owner_id,store_code,name,address,city,state,pincode,latitude,longitude,is_verified) values (:id,:owner,:code,'Test','Test','Test','Test','000000',12,77,true)"),{'id':store,'owner':owner,'code':store.hex[:24]})
        session.execute(text("insert into public.products(id,sku_code,name,brand,category,unit_type,pack_size_value,pack_size_unit,mrp_paise,default_cost_paise,expiry_category) values (:id,:sku,'Test','Test','Test','kg',1,'kg',100,80,'grocery')"),{'id':product,'sku':product.hex})
        session.execute(text("insert into public.store_inventory(id,store_id,product_id,available_qty,reserved_qty,unit_type,selling_price_paise,cost_price_paise,mrp_paise) values (:id,:store,:product,5,0,'kg',90,80,100)"),{'id':inv,'store':store,'product':product})
        session.execute(text("insert into public.stock_batches(id,store_inventory_id,store_id,product_id,batch_code,initial_qty,remaining_qty,cost_price_paise,expiry_date) values (:id,:inv,:store,:product,'test',5,5,80,current_date+10)"),{'id':batch,'inv':inv,'store':store,'product':product})
        def req(key,qty):return CheckoutRequest(idempotency_key=key,items=[{'inventory_id':inv,'quantity':str(qty),'expected_unit_price_paise':90}])
        session.execute(text('update public.stock_batches set expiry_date=current_date-2 where id=:id'),{'id':batch})
        with pytest.raises(CommerceError):
            with session.begin_nested(): checkout(session,customer,req('expired-checkout',1))
        session.execute(text('update public.stock_batches set expiry_date=current_date+10 where id=:id'),{'id':batch})
        with pytest.raises(CommerceError):
            with session.begin_nested(): checkout(session,customer,CheckoutRequest(idempotency_key='wrong-price',items=[{'inventory_id':inv,'quantity':'1','expected_unit_price_paise':99}]))
        first=checkout(session,customer,req('checkout-first',4)); assert checkout(session,customer,req('checkout-first',4))['replayed']
        assert session.execute(text('select reserved_qty from public.store_inventory where id=:id'),{'id':inv}).scalar_one()==Decimal(4)
        with pytest.raises(CommerceError):
            with session.begin_nested():checkout(session,other,req('checkout-other',2))
        oid=uuid.UUID(first['order_id']); assert cancel(session,customer,oid)['status']=='cancelled'
        assert session.execute(text('select reserved_qty from public.store_inventory where id=:id'),{'id':inv}).scalar_one()==0
        second=checkout(session,customer,req('checkout-second',3)); second_id=uuid.UUID(second['order_id'])
        with pytest.raises(CommerceError): prepare_store(session,uuid.uuid4(),'owner',second_id,store)
        assert prepare_store(session,owner,'owner',second_id,store)['status']=='prepared'
        actual=session.execute(text('select available_qty,reserved_qty from public.store_inventory where id=:id'),{'id':inv}).one()
        assert actual==(Decimal(5),Decimal(3))
        assert session.execute(text('select count(*) from public.sales where store_id=:id'),{'id':store}).scalar_one()==0
        from fastapi.testclient import TestClient
        from types import SimpleNamespace
        from app.main import app
        from app.database.session import get_db
        from app.modules.auth.router import current_user
        app.dependency_overrides[get_db]=lambda:session
        app.dependency_overrides[current_user]=lambda:SimpleNamespace(id=other,role='customer')
        client=TestClient(app)
        response=client.post('/api/v1/commerce/checkout',json={'idempotency_key':'checkout-api-1','items':[{'inventory_id':str(inv),'quantity':'1','expected_unit_price_paise':90}]})
        assert response.status_code==200
        api_order=response.json()['order_id']
        assert client.get('/api/v1/commerce/orders/'+api_order).status_code==200
        app.dependency_overrides[current_user]=lambda:SimpleNamespace(id=customer,role='customer')
        assert client.get('/api/v1/commerce/orders/'+api_order).status_code==404
        app.dependency_overrides[current_user]=lambda:SimpleNamespace(id=other,role='customer')
        assert client.post('/api/v1/commerce/orders/'+api_order+'/cancel').status_code==200
        expiring=checkout(session,other,req('checkout-expiry',1))
        session.execute(text("update public.commerce_orders set expires_at=now()-interval '1 second' where id=:id"),{'id':uuid.UUID(expiring['order_id'])})
        assert expire_stale(session,customer_id=other)==1
        assert session.execute(text('select reserved_qty from public.store_inventory where id=:id'),{'id':inv}).scalar_one()==Decimal(3)
        assert cancel(session,customer,second_id)['status']=='cancelled'
        assert session.execute(text('select reserved_qty from public.store_inventory where id=:id'),{'id':inv}).scalar_one()==0
        app.dependency_overrides.clear()
    finally:
        from app.main import app
        app.dependency_overrides.clear(); session.close(); outer.rollback(); conn.close()
    with engine.connect() as check: assert (check.execute(text("select to_regclass('public.commerce_orders')")).scalar_one() is None)==(existing is None)
    engine.dispose()
