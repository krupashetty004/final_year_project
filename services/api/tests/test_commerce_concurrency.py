"""Opt-in concurrent PostgreSQL check with committed, uniquely identified fixtures."""
import os,uuid,threading
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
import pytest
from sqlalchemy import create_engine,text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session
from app.core.config import Settings
from app.modules.commerce.contracts import CheckoutRequest
from app.modules.commerce.service import checkout,CommerceError

@pytest.mark.skipif(os.environ.get('RUN_LOCAL_DB_INTEGRATION')!='1',reason='explicit opt-in required')
def test_competing_checkouts_do_not_oversell():
    url=Settings().DATABASE_URL; parsed=make_url(url)
    assert parsed.host in ('localhost','127.0.0.1','::1') and parsed.database=='retail_connect_test', 'Use disposable local retail_connect_test only'
    engine=create_engine(url,hide_parameters=True,connect_args={'connect_timeout':10},pool_size=3,max_overflow=0)
    owner,c1,c2,store,product,inv,batch=[uuid.uuid4() for _ in range(7)]; ids={'owner':owner,'c1':c1,'c2':c2,'store':store,'product':product,'inv':inv,'batch':batch}
    try:
        with engine.begin() as c:
            for id,role in ((owner,'owner'),(c1,'customer'),(c2,'customer')): c.execute(text("insert into public.users(id,email,password_hash,full_name,role) values (:id,:email,'unused','Concurrency Test',:role)"),{'id':id,'email':f'{id.hex}@example.invalid','role':role})
            c.execute(text("insert into public.stores(id,owner_id,store_code,name,address,city,state,pincode,latitude,longitude,is_verified) values (:id,:owner,:code,'Test','Test','Test','Test','000000',12,77,true)"),{'id':store,'owner':owner,'code':store.hex[:24]})
            c.execute(text("insert into public.products(id,sku_code,name,brand,category,unit_type,pack_size_value,pack_size_unit,mrp_paise,default_cost_paise,expiry_category) values (:id,:sku,'Test','Test','Test','kg',1,'kg',100,80,'grocery')"),{'id':product,'sku':product.hex})
            c.execute(text("insert into public.store_inventory(id,store_id,product_id,available_qty,reserved_qty,unit_type,selling_price_paise,cost_price_paise,mrp_paise) values (:inv,:store,:product,5,0,'kg',90,80,100)"),ids)
            c.execute(text("insert into public.stock_batches(id,store_inventory_id,store_id,product_id,batch_code,initial_qty,remaining_qty,cost_price_paise,expiry_date) values (:batch,:inv,:store,:product,'test',5,5,80,current_date+10)"),ids)
        barrier=threading.Barrier(2)
        def run(user,key):
            req=CheckoutRequest(idempotency_key=key,items=[{'inventory_id':inv,'quantity':'4','expected_unit_price_paise':90}])
            with Session(engine) as session:
                barrier.wait(timeout=15)
                try: result=checkout(session,user,req);session.commit();return result['status']
                except CommerceError as e:session.rollback();return f'error:{e.code}'
        with ThreadPoolExecutor(max_workers=2) as pool:
            futures=[pool.submit(run,c1,'concurrent-one'),pool.submit(run,c2,'concurrent-two')]
            outcomes=[f.result(timeout=60) for f in futures]
        assert sorted(outcomes)==['error:409','reserved']
        with engine.connect() as c:
            assert c.execute(text('select reserved_qty from public.store_inventory where id=:id'),{'id':inv}).scalar_one()==Decimal('4')
            assert c.execute(text('select count(*) from public.commerce_orders where customer_id in (:a,:b)'),{'a':c1,'b':c2}).scalar_one()==1
            prior=c.execute(text('select id,customer_id from public.commerce_orders where customer_id in (:a,:b)'),{'a':c1,'b':c2}).one()
        from app.modules.commerce.service import cancel
        with Session(engine) as session:
            cancel(session,prior.customer_id,prior.id); session.commit()
        barrier=threading.Barrier(2)
        def same_key():
            req=CheckoutRequest(idempotency_key='concurrent-same',items=[{'inventory_id':inv,'quantity':'4','expected_unit_price_paise':90}])
            with Session(engine) as session:
                barrier.wait(timeout=15); result=checkout(session,c1,req); session.commit(); return result
        with ThreadPoolExecutor(max_workers=2) as pool:
            results=[f.result(timeout=60) for f in [pool.submit(same_key),pool.submit(same_key)]]
        assert results[0]['order_id']==results[1]['order_id']
        assert sorted(x['replayed'] for x in results)==[False,True]
        with engine.connect() as c:
            assert c.execute(text("select count(*) from public.commerce_orders where customer_id=:id and idempotency_key='concurrent-same'"),{'id':c1}).scalar_one()==1
    finally:
        with engine.begin() as c:
            c.execute(text('delete from public.commerce_notifications where order_id in (select id from public.commerce_orders where customer_id in (:a,:b))'),{'a':c1,'b':c2})
            c.execute(text('delete from public.commerce_batch_reservations where order_item_id in (select id from public.commerce_order_items where order_id in (select id from public.commerce_orders where customer_id in (:a,:b)))'),{'a':c1,'b':c2})
            c.execute(text('delete from public.commerce_order_items where order_id in (select id from public.commerce_orders where customer_id in (:a,:b))'),{'a':c1,'b':c2})
            c.execute(text('delete from public.commerce_orders where customer_id in (:a,:b)'),{'a':c1,'b':c2})
            c.execute(text('delete from public.stock_batches where id=:id'),{'id':batch})
            c.execute(text('delete from public.store_inventory where id=:id'),{'id':inv})
            c.execute(text('delete from public.stores where id=:id'),{'id':store})
            c.execute(text('delete from public.products where id=:id'),{'id':product})
            c.execute(text('delete from public.users where id in (:a,:b,:c)'),{'a':owner,'b':c1,'c':c2})
        engine.dispose()
