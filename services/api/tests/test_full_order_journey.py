"""Real HTTP handlers, PostgreSQL, LangGraph and OR-Tools; no external model or payment service."""
import os
from uuid import uuid4
from decimal import Decimal
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine,text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session
from app.core.config import Settings
from app.core.security import hash_password
from app.database.session import get_db
from app.main import app
from app.modules.auth import router as auth

@pytest.mark.skipif(os.environ.get('RUN_LOCAL_DB_INTEGRATION')!='1',reason='disposable database opt-in required')
def test_authenticated_order_journey(monkeypatch):
    url=Settings().DATABASE_URL
    parsed=make_url(url)
    assert parsed.host in ('localhost','127.0.0.1','::1') and parsed.database=='retail_connect_test'
    engine=create_engine(url,hide_parameters=True)
    conn=engine.connect()
    outer=conn.begin()
    db=Session(bind=conn,join_transaction_mode='create_savepoint',expire_on_commit=False)
    previous=app.dependency_overrides.copy()
    auth._attempts.clear()
    try:
        monkeypatch.setattr('app.modules.commerce.lifecycle.get_settings',lambda: type('LocalSettings',(),{'OSRM_BASE_URL':''})())
        def sql(statement,**params):
            return db.execute(text(statement),params)
        actors={role:uuid4() for role in ('customer','other','owner','owner2','admin','delivery_partner')}
        password='isolated-journey-test-password'
        hashed=hash_password(password)
        for role,uid in actors.items():
            sql("""INSERT INTO public.users(id,email,password_hash,full_name,role,is_synthetic)
                VALUES(:id,:email,:password,'CI fixture',:role,true)""",
                id=uid,email=f'{uid.hex}@example.invalid',password=hashed,role='customer' if role=='other' else 'owner' if role=='owner2' else role)
        store,product,inv,batch=[uuid4() for _ in range(4)]
        sql("""INSERT INTO public.stores(id,owner_id,store_code,name,address,city,state,pincode,latitude,longitude,is_verified,is_synthetic)
            VALUES(:id,:owner,:code,'CI Store','Fixture address','Test','Test','000000',12,77,true,true)""",
            id=store,owner=actors['owner'],code=store.hex[:24])
        sql("""INSERT INTO public.products(id,sku_code,name,brand,category,unit_type,pack_size_value,pack_size_unit,
            mrp_paise,default_cost_paise,expiry_category,is_synthetic)
            VALUES(:id,:sku,'CI Rice','CI','Test','kg',1,'kg',10000,6000,'grocery',true)""",id=product,sku=product.hex)
        sql("""INSERT INTO public.store_inventory(id,store_id,product_id,available_qty,reserved_qty,unit_type,selling_price_paise,cost_price_paise,mrp_paise)
            VALUES(:id,:store,:product,5,0,'kg',9000,6000,10000)""",id=inv,store=store,product=product)
        sql("""INSERT INTO public.stock_batches(id,store_inventory_id,store_id,product_id,batch_code,initial_qty,remaining_qty,cost_price_paise,expiry_date)
            VALUES(:id,:inv,:store,:product,'fixture',5,5,6000,current_date+10)""",id=batch,inv=inv,store=store,product=product)
        db.commit()
        app.dependency_overrides[get_db]=lambda:db
        client=TestClient(app)
        headers={}
        for role,uid in actors.items():
            r=client.post('/api/v1/auth/login',json={'email':f'{uid.hex}@example.invalid','password':password})
            assert r.status_code==200,r.text
            headers[role]={'Authorization':'Bearer '+r.json()['access_token']}
        def call(role,method,path,payload=None,status=200):
            kw={'headers':headers[role]}
            if payload is not None:kw['json']=payload
            result=client.request(method,'/api/v1'+path,**kw)
            assert result.status_code==status,(method,path,result.status_code,result.text)
            return result.json()
        def stock():
            return sql('SELECT available_qty,reserved_qty FROM public.store_inventory WHERE id=:id',id=inv).one()
        proposal=call('customer','POST','/shopping/proposal',{'latitude':12,'longitude':77,'items':[{'product_id':str(product),'quantity_milli':2000,'unit_type':'kg'}],'budget_paise':22000})
        assert proposal['status']=='customer_approval_required'
        assert proposal['basket']['total_paise']==20000
        assert stock()==(Decimal(5),Decimal(0))
        sid=proposal['session_id']
        call('other','POST',f'/shopping/sessions/{sid}/approve',{'revision':1},404)
        approval=call('customer','POST',f'/shopping/sessions/{sid}/approve',{'revision':1})
        oid=approval['order_id']; base='/commerce/orders/'+oid
        assert stock()==(Decimal(5),Decimal(2))
        assert call('customer','POST',f'/shopping/sessions/{sid}/approve',{'revision':1})['order_id']==oid
        call('other','GET',base,status=404)
        call('customer','POST',base+'/assign-rider',{'verified_load_kg':'2'},403)
        loc={'latitude':12,'longitude':77}
        quote=call('customer','POST',base+'/delivery-quote',loc)
        assert quote['payable_paise']==20000 and quote['approved_budget_paise']==22000
        distant={'latitude':12.043,'longitude':77}
        call('customer','POST',base+'/delivery-quote',distant,409)
        call('customer','POST',base+'/confirm-delivery-quote',{**distant,'address':'Fixture far destination','expected_fee_paise':4391},409)
        assert sql('SELECT count(*) FROM public.commerce_deliveries WHERE order_id=:id',id=oid).scalar_one()==0
        call('customer','POST',base+'/confirm-delivery-quote',{**loc,'address':'Fixture destination','expected_fee_paise':1999},409)
        call('customer','POST',base+'/confirm-delivery-quote',{**loc,'address':'Fixture destination','expected_fee_paise':2000})
        call('owner','POST',base+'/stores/'+str(store)+'/prepare')
        call('delivery_partner','PUT','/commerce/rider/profile',{**loc,'capacity_kg':'10','available':True})
        call('admin','POST',base+'/assign-rider',{'verified_load_kg':'2','max_route_minutes':True},422)
        call('admin','POST',base+'/assign-rider',{'verified_load_kg':'2','max_route_minutes':1},409)
        assigned=call('admin','POST',base+'/assign-rider',{'verified_load_kg':'2','max_route_minutes':120})
        assert assigned['route']['max_route_minutes']==120
        assert assigned['route']['stops'][0]['arrival_min']==0
        assert assigned['route']['estimated_travel_and_wait_minutes']<=120
        assert assigned['rider_id']==str(actors['delivery_partner'])
        assert assigned['route']['distance_type']=='straight_line'
        rider_orders=call('delivery_partner','GET','/commerce/orders')
        assert rider_orders[0]['address'] is None
        call('delivery_partner','POST',base+'/rider/accept')
        assert call('delivery_partner','GET','/commerce/orders')[0]['address']=='Fixture destination'
        call('customer','POST',base+'/confirm-receipt',status=409)
        call('delivery_partner','POST',base+'/rider/pickups/'+str(store))
        call('customer','POST',base+'/cancel',status=409)
        call('delivery_partner','POST',base+'/rider/arrive',{'collected_paise':19999},409)
        call('delivery_partner','POST',base+'/rider/arrive',{'collected_paise':20000})
        assert call('customer','POST',base+'/confirm-receipt')['status']=='delivered'
        assert call('customer','POST',base+'/confirm-receipt')['replayed']
        assert stock()==(Decimal(3),Decimal(0))
        assert sql('SELECT remaining_qty FROM public.stock_batches WHERE id=:id',id=batch).scalar_one()==Decimal(3)
        assert sql('SELECT count(*),sum(quantity),sum(total_revenue_paise) FROM public.sales WHERE store_id=:id',id=store).one()==(1,Decimal(2),18000)
        assert sql("SELECT status FROM public.commerce_payments WHERE order_id=:id",id=oid).scalar_one()=='collected'
        assert sql('SELECT count(*) FROM public.commerce_inventory_events WHERE inventory_id=:id',id=inv).scalar_one()==1
        assert call('customer','GET',base)['items'][0]['product_name']=='CI Rice'
        # Real stock/price conflict: checkout must replan without reserving
        # new goods, then terminate when the review revision limit is reached.
        next_proposal=call('customer','POST','/shopping/proposal',{'latitude':12,'longitude':77,
            'items':[{'product_id':str(product),'quantity_milli':1000,'unit_type':'kg'}],'budget_paise':15000})
        next_sid=next_proposal['session_id']
        sql('UPDATE public.store_inventory SET selling_price_paise=9100,version=version+1 WHERE id=:id',id=inv)
        db.commit()
        updated=call('customer','POST',f'/shopping/sessions/{next_sid}/approve',{'revision':1})
        assert updated['status']=='customer_approval_required' and updated['revision']==2 and updated['replanned']
        assert updated['basket']['total_paise']==11100 and stock()==(Decimal(3),Decimal(0))
        call('customer','POST',f'/shopping/sessions/{next_sid}/approve',{'revision':1},409)
        latest=call('customer','POST',f'/shopping/sessions/{next_sid}/replan',{'revision':2})
        assert latest['revision']==3
        exhausted=call('customer','POST',f'/shopping/sessions/{next_sid}/replan',{'revision':3})
        assert exhausted['status']=='unavailable'
        call('customer','POST',f'/shopping/sessions/{next_sid}/approve',{'revision':3},409)
        assert stock()==(Decimal(3),Decimal(0))
        # Independently owned stores must each prepare their allocated lines.
        store2,product2,inv2,batch2=[uuid4() for _ in range(4)]
        sql("""INSERT INTO public.stores(id,owner_id,store_code,name,address,city,state,pincode,latitude,longitude,is_verified,is_synthetic)
            VALUES(:id,:owner,:code,'Second CI Store','Fixture address','Test','Test','000000',12,77,true,true)""",
            id=store2,owner=actors['owner2'],code=store2.hex[:24])
        sql("""INSERT INTO public.products(id,sku_code,name,brand,category,unit_type,pack_size_value,pack_size_unit,
            mrp_paise,default_cost_paise,expiry_category,is_synthetic)
            VALUES(:id,:sku,'CI Oil','CI','Test','l',1,'l',10000,6000,'grocery',true)""",id=product2,sku=product2.hex)
        sql("""INSERT INTO public.store_inventory(id,store_id,product_id,available_qty,reserved_qty,unit_type,selling_price_paise,cost_price_paise,mrp_paise)
            VALUES(:id,:store,:product,5,0,'l',8000,6000,10000)""",id=inv2,store=store2,product=product2)
        sql("""INSERT INTO public.stock_batches(id,store_inventory_id,store_id,product_id,batch_code,initial_qty,remaining_qty,cost_price_paise,expiry_date)
            VALUES(:id,:inv,:store,:product,'fixture',5,5,6000,current_date+10)""",id=batch2,inv=inv2,store=store2,product=product2)
        db.commit()
        combined=call('customer','POST','/shopping/proposal',{**loc,'items':[
            {'product_id':str(product),'quantity_milli':1000,'unit_type':'kg'},
            {'product_id':str(product2),'quantity_milli':1000,'unit_type':'l'}],'budget_paise':22000})
        assert combined['status']=='customer_approval_required' and combined['basket']['total_paise']==21100
        order2=call('customer','POST','/shopping/sessions/'+combined['session_id']+'/approve',{'revision':1})['order_id']
        multi='/commerce/orders/'+order2
        call('customer','POST',multi+'/confirm-delivery-quote',{**loc,'address':'Fixture destination','expected_fee_paise':4000})
        call('owner','POST',multi+'/stores/'+str(store2)+'/prepare',status=404)
        call('owner','POST',multi+'/stores/'+str(store)+'/prepare')
        assert sql('SELECT status FROM public.commerce_orders WHERE id=:id',id=order2).scalar_one()=='reserved'
        call('admin','POST',multi+'/assign-rider',{'verified_load_kg':'2'},409)
        call('owner2','POST',multi+'/stores/'+str(store2)+'/prepare')
        assert sql('SELECT status FROM public.commerce_orders WHERE id=:id',id=order2).scalar_one()=='prepared'
        call('delivery_partner','PUT','/commerce/rider/profile',{**loc,'capacity_kg':'10','available':True})
        assigned2=call('admin','POST',multi+'/assign-rider',{'verified_load_kg':'2'})
        assert {s['id'] for s in assigned2['route']['stops']}=={'rider',str(store),str(store2),'customer'}
        call('delivery_partner','POST',multi+'/rider/accept')
        call('delivery_partner','POST',multi+'/rider/pickups/'+str(store))
        call('delivery_partner','POST',multi+'/rider/arrive',{'collected_paise':21100},409)
        assert call('delivery_partner','POST',multi+'/rider/pickups/'+str(store))['replayed']
        call('delivery_partner','POST',multi+'/rider/pickups/'+str(store2))
        call('delivery_partner','POST',multi+'/rider/arrive',{'collected_paise':21100})
        assert call('customer','POST',multi+'/confirm-receipt')['status']=='delivered'
        assert stock()==(Decimal(2),Decimal(0))
        assert sql('SELECT available_qty,reserved_qty FROM public.store_inventory WHERE id=:id',id=inv2).one()==(Decimal(4),Decimal(0))
        assert sql('SELECT sum(total_revenue_paise) FROM public.sales WHERE store_id=:id',id=store2).scalar_one()==8000
        # Exact earliest-expiry advice and cost exposure on known quantities.
        sql("UPDATE public.stock_batches SET expiry_date=(now() AT TIME ZONE 'Asia/Kolkata')::date+1 WHERE id=:id",id=batch)
        db.commit()
        advice=call('owner','GET','/intelligence/stores/'+str(store)+'/summary')['advisor']
        assert advice['listings']==1 and advice['consistent_listings']==1
        assert advice['expiry_risk_listings']==1 and int(advice['expiry_cost_paise'])==12000
        action=advice['actions'][0]
        assert action['id']==str(inv) and action['priority']==3
        assert action['next_expiry']==sql("SELECT ((now() AT TIME ZONE 'Asia/Kolkata')::date+1)::text").scalar_one()
        call('owner2','GET','/intelligence/stores/'+str(store)+'/summary',status=404)
        assert stock()==(Decimal(2),Decimal(0))
        # Post-pickup returned cancellation: partial multi-store pickup,
        # exact custody attestation, no sale or phantom stock and replay safety.
        returned=call('customer','POST','/shopping/proposal',{**loc,'items':[
            {'product_id':str(product),'quantity_milli':1000,'unit_type':'kg'},
            {'product_id':str(product2),'quantity_milli':1000,'unit_type':'l'}],'budget_paise':22000})
        order3=call('customer','POST','/shopping/sessions/'+returned['session_id']+'/approve',{'revision':1})['order_id']
        ret='/commerce/orders/'+order3
        call('customer','POST',ret+'/confirm-delivery-quote',{**loc,'address':'Fixture destination','expected_fee_paise':4000})
        call('owner','POST',ret+'/stores/'+str(store)+'/prepare')
        call('owner2','POST',ret+'/stores/'+str(store2)+'/prepare')
        call('delivery_partner','PUT','/commerce/rider/profile',{**loc,'capacity_kg':'10','available':True})
        call('admin','POST',ret+'/assign-rider',{'verified_load_kg':'2'})
        call('delivery_partner','POST',ret+'/rider/accept')
        call('delivery_partner','POST',ret+'/rider/pickups/'+str(store))
        incident_id=str(uuid4())
        call('delivery_partner','POST',ret+'/incident',{'incident_id':incident_id,'reason':'Fixture customer unavailable'})
        body={'incident_id':incident_id,'resolution_id':str(uuid4()),'returned_store_ids':[str(store)],
            'reason':'Merchant confirmed sealed sellable return','all_goods_sellable':True,'no_cash_collected':True}
        call('customer','POST',ret+'/cancel-returned',body,403)
        call('admin','POST',ret+'/cancel-returned',{**body,'no_cash_collected':False},422)
        call('admin','POST',ret+'/cancel-returned',{**body,'returned_store_ids':[str(store2)]},409)
        call('admin','POST',ret+'/cancel-returned',{**body,'incident_id':str(uuid4())},409)
        assert stock()==(Decimal(2),Decimal(1))
        assert call('admin','GET',ret+'/return-check')[0]['store_id']==str(store)
        assert not call('admin','POST',ret+'/cancel-returned',body)['replayed']
        assert call('admin','POST',ret+'/cancel-returned',body)['replayed']
        call('admin','POST',ret+'/cancel-returned',{**body,'reason':'Different return reason'},409)
        assert stock()==(Decimal(2),Decimal(0))
        assert sql('SELECT available_qty,reserved_qty FROM public.store_inventory WHERE id=:id',id=inv2).one()==(Decimal(4),Decimal(0))
        assert sql('SELECT remaining_qty FROM public.stock_batches WHERE id=:id',id=batch).scalar_one()==Decimal(2)
        assert sql("SELECT status FROM public.commerce_payments WHERE order_id=:id",id=order3).scalar_one()=='cancelled'
        assert sql("SELECT count(*) FROM public.commerce_batch_reservations r JOIN public.commerce_order_items i ON i.id=r.order_item_id WHERE i.order_id=:id AND r.status='released'",id=order3).scalar_one()==2
        assert sql('SELECT count(*) FROM public.sales WHERE store_id IN (:a,:b)',a=store,b=store2).scalar_one()==3
        assert call('customer','GET',ret)['status']=='cancelled'
        # Authenticated pricing approval: stale recommendation, ownership,
        # exact price, version and audit replay on a genuine recorded-sale fixture.
        sql("""INSERT INTO public.sales(store_id,product_id,sold_at_utc,quantity,unit_type,unit_selling_price_paise,unit_cost_paise,total_revenue_paise,is_synthetic)
          VALUES(:store,:product,now()-interval '2 days',1,'kg',9100,6000,9100,true)""",store=store,product=product)
        db.commit()
        price_path='/merchant/inventory/'+str(inv)
        call('owner2','POST',price_path+'/analyze',status=404)
        proposal=call('owner','POST',price_path+'/analyze')
        assert proposal['approval_required'] and proposal['rounded_price_paise']==8400
        decision={'recommendation_id':proposal['recommendation_id'],'expected_inventory_version':proposal['inventory_version'],'decision':'approve','reason':'Fixture verified approval'}
        call('owner2','POST',price_path+'/pricing-decision',decision,404)
        sql("UPDATE public.pricing_recommendations SET created_at_utc=now()-interval '25 hours' WHERE id=:id",id=proposal['recommendation_id'])
        db.commit()
        call('owner','POST',price_path+'/pricing-decision',decision,409)
        fresh=call('owner','POST',price_path+'/analyze')
        decision={**decision,'recommendation_id':fresh['recommendation_id'],'expected_inventory_version':fresh['inventory_version']}
        # Simulate a mismatched batch without updating the listing version.
        # Both manual analysis and approval must refuse rather than silently clamp.
        sql('UPDATE public.stock_batches SET remaining_qty=remaining_qty+1 WHERE id=:id',id=batch)
        db.commit()
        call('owner','POST',price_path+'/analyze',status=409)
        call('owner','POST',price_path+'/pricing-decision',decision,409)
        assert sql("SELECT status FROM public.pricing_recommendations WHERE id=:id",id=fresh['recommendation_id']).scalar_one()=='pending'
        assert sql('SELECT selling_price_paise,version FROM public.store_inventory WHERE id=:id',id=inv).one()==(9100,fresh['inventory_version'])
        sql('UPDATE public.stock_batches SET remaining_qty=remaining_qty-1 WHERE id=:id',id=batch)
        db.commit()
        assert call('owner','POST',price_path+'/pricing-decision',decision)['price_paise']==8400
        replay=call('owner','POST',price_path+'/pricing-decision',decision)
        assert replay['replayed'] and replay['price_paise']==8400
        assert sql('SELECT selling_price_paise,version FROM public.store_inventory WHERE id=:id',id=inv).one()==(8400,fresh['inventory_version']+1)
        assert sql('SELECT count(*) FROM public.price_history WHERE pricing_recommendation_id=:id',id=fresh['recommendation_id']).scalar_one()==1
        assert stock()==(Decimal(2),Decimal(0))
        # Cash was reported, but receipt was never confirmed. The admin can
        # attest full cash return and complete sellable physical return only.
        p4=call('customer','POST','/shopping/proposal',{**loc,'items':[{'product_id':str(product),'quantity_milli':1000,'unit_type':'kg'}],'budget_paise':15000})
        order4=call('customer','POST','/shopping/sessions/'+p4['session_id']+'/approve',{'revision':1})['order_id']
        ret4='/commerce/orders/'+order4
        q4=call('customer','POST',ret4+'/delivery-quote',loc)
        call('customer','POST',ret4+'/confirm-delivery-quote',{**loc,'address':'Fixture return destination','expected_fee_paise':q4['delivery_fee_paise']})
        call('owner','POST',ret4+'/stores/'+str(store)+'/prepare')
        call('delivery_partner','PUT','/commerce/rider/profile',{**loc,'capacity_kg':'10','available':True})
        call('admin','POST',ret4+'/assign-rider',{'verified_load_kg':'1'})
        call('delivery_partner','POST',ret4+'/rider/accept')
        call('delivery_partner','POST',ret4+'/rider/pickups/'+str(store))
        call('delivery_partner','POST',ret4+'/rider/arrive',{'collected_paise':q4['payable_paise']})
        incident4=str(uuid4())
        call('delivery_partner','POST',ret4+'/incident',{'incident_id':incident4,'reason':'Fixture customer declined receipt'})
        paid={**body,'incident_id':incident4,'resolution_id':str(uuid4()),'no_cash_collected':False,'refunded_cash_paise':q4['payable_paise']}
        call('owner','POST',ret4+'/cancel-returned',paid,403)
        call('admin','POST',ret4+'/cancel-returned',{**paid,'refunded_cash_paise':q4['payable_paise']-1},409)
        call('admin','POST',ret4+'/cancel-returned',{**paid,'all_goods_sellable':False},422)
        assert stock()==(Decimal(2),Decimal(1))
        sale_count=sql('SELECT count(*) FROM public.sales WHERE store_id=:id',id=store).scalar_one()
        assert not call('admin','POST',ret4+'/cancel-returned',paid)['replayed']
        assert call('admin','POST',ret4+'/cancel-returned',paid)['replayed']
        call('customer','POST',ret4+'/confirm-receipt',status=409)
        assert stock()==(Decimal(2),Decimal(0))
        assert sql('SELECT count(*) FROM public.sales WHERE store_id=:id',id=store).scalar_one()==sale_count
        assert sql("SELECT status FROM public.commerce_payments WHERE order_id=:id",id=order4).scalar_one()=='cancelled'
        assert sql("SELECT stage FROM public.delivery_incidents WHERE id=:id",id=paid['resolution_id']).scalar_one()=='cash_return_cancelled'
        # Advisory batch preview: two prepared orders, common pickup store,
        # exact capacity and deadlines; no live assignment or stock mutation.
        monkeypatch.setattr('app.modules.delivery.batch_live.get_settings',lambda: type('LocalSettings',(),{'OSRM_BASE_URL':''})())
        pair=[]
        for _ in range(2):
            p=call('customer','POST','/shopping/proposal',{**loc,'items':[{'product_id':str(product),'quantity_milli':1000,'unit_type':'kg'}],'budget_paise':15000})
            oid=call('customer','POST','/shopping/sessions/'+p['session_id']+'/approve',{'revision':1})['order_id']
            call('customer','POST','/commerce/orders/'+oid+'/confirm-delivery-quote',{**loc,'address':'Batch fixture destination','expected_fee_paise':2000})
            call('owner','POST','/commerce/orders/'+oid+'/stores/'+str(store)+'/prepare')
            pair.append({'order_id':oid,'verified_load_kg':'1','max_minutes':60})
        call('delivery_partner','PUT','/commerce/rider/profile',{**loc,'capacity_kg':'10','available':True})
        preview={'rider_id':str(actors['delivery_partner']),'orders':pair}
        before=stock()
        call('customer','POST','/commerce/delivery/batch-preview',preview,403)
        call('admin','POST','/commerce/delivery/batch-preview',{**preview,'orders':[pair[0],pair[0]]},422)
        plan=call('admin','POST','/commerce/delivery/batch-preview',preview)
        assert plan['status']=='feasible' and len(plan['stops'])==4 and plan['distance_type']=='straight_line'
        assert call('admin','POST','/commerce/delivery/batch-preview',{**preview,'orders':[{**p,'verified_load_kg':'6'} for p in pair]})['status']=='capacity_exceeded'
        assert stock()==before==(Decimal(2),Decimal(2))
        for p in pair:
            assert sql('SELECT status,rider_id FROM public.commerce_deliveries WHERE order_id=:id',id=p['order_id']).one()==('awaiting_assignment',None)
        # Actual two-order atomic group assignment, per-order settlement and stock conservation.
        batch_request={**preview,'batch_id':str(uuid4())}
        call('customer','POST','/commerce/delivery/assign-batch',batch_request,403)
        call('admin','POST','/commerce/delivery/assign-batch',{**batch_request,'orders':[{**p,'verified_load_kg':'6'} for p in pair]},409)
        assigned_batch=call('admin','POST','/commerce/delivery/assign-batch',batch_request)
        assert assigned_batch['status']=='assigned'
        assert call('admin','POST','/commerce/delivery/assign-batch',batch_request)['replayed']
        call('admin','POST','/commerce/delivery/assign-batch',{**batch_request,'orders':[{**p,'max_minutes':61} for p in pair]},409)
        # Removing one member's batch membership would create an unrelated
        # active assignment; the database guard must reject it even via SQL.
        with pytest.raises(IntegrityError):
            with db.begin_nested():
                sql("UPDATE public.commerce_deliveries SET batch_id=NULL WHERE order_id=:id",id=pair[0]['order_id'])
        assert sql("SELECT count(*) FROM public.commerce_deliveries WHERE batch_id=:id AND status='assigned'",id=batch_request['batch_id']).scalar_one()==2
        assert stock()==before
        drops=[s['id'][6:] for s in assigned_batch['plan']['stops'] if s['id'].startswith('order:')]
        first,second=['/commerce/orders/'+i for i in drops]
        call('delivery_partner','POST',first+'/rider/accept')
        call('delivery_partner','POST',first+'/rider/pickups/'+str(store),status=409)
        call('delivery_partner','POST',second+'/rider/accept')
        call('delivery_partner','POST',first+'/rider/pickups/'+str(store))
        call('delivery_partner','POST',second+'/rider/decline',status=409)
        call('delivery_partner','POST',first+'/rider/arrive',{'collected_paise':10400},409)
        call('delivery_partner','POST',second+'/rider/pickups/'+str(store))
        call('delivery_partner','POST',second+'/rider/arrive',{'collected_paise':10400},409)
        call('delivery_partner','POST',first+'/rider/arrive',{'collected_paise':10400})
        call('delivery_partner','POST',second+'/rider/arrive',{'collected_paise':10400},409)
        call('customer','POST',first+'/confirm-receipt')
        assert stock()==(Decimal(1),Decimal(1))
        call('delivery_partner','POST',second+'/rider/arrive',{'collected_paise':10400})
        call('customer','POST',second+'/confirm-receipt')
        assert stock()==(Decimal(0),Decimal(0))
        assert sql("SELECT count(*) FROM public.commerce_deliveries WHERE batch_id=:id AND status='delivered'",id=batch_request['batch_id']).scalar_one()==2
        assert sql("SELECT count(*) FROM public.commerce_payments WHERE order_id IN (:a,:b) AND status='collected'",a=drops[0],b=drops[1]).scalar_one()==2
        # A completed-sale refund is distinct from cancellation and restock.
        sale_count=sql('SELECT count(*) FROM public.sales WHERE store_id=:id',id=store).scalar_one()
        refund={'resolution_id':str(uuid4()),'refunded_cash_paise':10400,'cash_already_returned':True,'no_automatic_restock':True,'reason':'Fixture full physical cash refund'}
        call('owner','POST',first+'/record-full-refund',refund,403)
        call('admin','POST',first+'/record-full-refund',{**refund,'refunded_cash_paise':10399},409)
        call('admin','POST',first+'/record-full-refund',{**refund,'no_automatic_restock':False},422)
        assert not call('admin','POST',first+'/record-full-refund',refund)['replayed']
        assert call('admin','POST',first+'/record-full-refund',refund)['replayed']
        call('admin','POST',first+'/record-full-refund',{**refund,'resolution_id':str(uuid4())},409)
        assert call('customer','POST',first+'/confirm-receipt')['payment_status']=='refunded'
        assert call('customer','GET',first)['payment_status']=='refunded'
        assert sql('SELECT amount_paise FROM public.commerce_refunds WHERE order_id=:id',id=drops[0]).scalar_one()==10400
        assert stock()==(Decimal(0),Decimal(0))
        assert sql('SELECT count(*) FROM public.sales WHERE store_id=:id',id=store).scalar_one()==sale_count
        partial={**refund,'resolution_id':str(uuid4()),'refunded_cash_paise':4000,'reason':'Fixture partial physical refund'}
        call('owner','POST',second+'/record-refund',partial,403)
        result=call('admin','POST',second+'/record-refund',partial)
        assert result['status']=='partially_refunded' and result['remaining_paise']==6400
        assert call('admin','POST',second+'/record-refund',partial)['replayed']
        call('admin','POST',second+'/record-refund',{**partial,'refunded_cash_paise':4001},409)
        call('admin','POST',second+'/record-refund',{**partial,'resolution_id':str(uuid4()),'refunded_cash_paise':6401},409)
        remainder={**partial,'resolution_id':str(uuid4()),'refunded_cash_paise':6400}
        call('admin','POST',second+'/record-full-refund',remainder,409)
        assert call('admin','POST',second+'/record-refund',remainder)['status']=='refunded'
        assert call('admin','POST',second+'/record-refund',partial)['replayed']
        assert call('customer','GET',second)['refunded_total_paise']==10400
        assert sql('SELECT sum(amount_paise) FROM public.commerce_refunds WHERE order_id=:id',id=drops[1]).scalar_one()==10400
        assert stock()==(Decimal(0),Decimal(0))
        assert sql('SELECT count(*) FROM public.sales WHERE store_id=:id',id=store).scalar_one()==sale_count
        # Fresh fixture stock, two independent holds; damaged parcel write-off
        # must preserve the other order's reservation and not create a sale.
        fresh_batch=uuid4()
        sql("""INSERT INTO public.stock_batches(id,store_inventory_id,store_id,product_id,batch_code,initial_qty,remaining_qty,cost_price_paise,expiry_date)
          VALUES(:id,:inv,:store,:product,'damage-fixture',2,2,6000,current_date+10)""",id=fresh_batch,inv=inv,store=store,product=product)
        sql('UPDATE public.store_inventory SET available_qty=2,version=version+1 WHERE id=:id',id=inv)
        db.commit()
        new_pair=[]
        for _ in range(2):
            p=call('customer','POST','/shopping/proposal',{**loc,'items':[{'product_id':str(product),'quantity_milli':1000,'unit_type':'kg'}],'budget_paise':15000})
            oid=call('customer','POST','/shopping/sessions/'+p['session_id']+'/approve',{'revision':1})['order_id']
            path='/commerce/orders/'+oid
            q=call('customer','POST',path+'/delivery-quote',loc)
            call('customer','POST',path+'/confirm-delivery-quote',{**loc,'address':'Damage fixture destination','expected_fee_paise':q['delivery_fee_paise']})
            call('owner','POST',path+'/stores/'+str(store)+'/prepare')
            new_pair.append(path)
        damage,other=new_pair
        call('delivery_partner','PUT','/commerce/rider/profile',{**loc,'capacity_kg':'10','available':True})
        call('admin','POST',damage+'/assign-rider',{'verified_load_kg':'1'})
        call('delivery_partner','POST',damage+'/rider/accept')
        call('delivery_partner','POST',damage+'/rider/pickups/'+str(store))
        incident_id=str(uuid4())
        call('delivery_partner','POST',damage+'/incident',{'incident_id':incident_id,'reason':'Fixture parcel damaged and returned'})
        damage_body={'incident_id':incident_id,'resolution_id':str(uuid4()),'returned_store_ids':[str(store)],'reason':'Fixture whole parcel segregated','all_goods_sellable':False,'damaged_store_ids':[str(store)],'damaged_goods_segregated':True,'no_cash_collected':True}
        call('admin','POST',damage+'/cancel-returned',{**damage_body,'damaged_goods_segregated':False},422)
        assert stock()==(Decimal(2),Decimal(2))
        batch_evidence=call('admin','GET',damage+'/return-batches')
        assert len(batch_evidence)==1
        partial_damage={**damage_body,'damaged_store_ids':[],'damaged_quantities':[{'reservation_id':batch_evidence[0]['reservation_id'],'quantity':'0.250'}]}
        call('admin','POST',damage+'/cancel-returned',{**partial_damage,'damaged_quantities':[{'reservation_id':str(uuid4()),'quantity':'0.250'}]},409)
        call('admin','POST',damage+'/cancel-returned',{**partial_damage,'damaged_quantities':[{'reservation_id':batch_evidence[0]['reservation_id'],'quantity':'1.001'}]},409)
        assert stock()==(Decimal(2),Decimal(2))
        assert not call('admin','POST',damage+'/cancel-returned',partial_damage)['replayed']
        assert call('admin','POST',damage+'/cancel-returned',partial_damage)['replayed']
        assert stock()==(Decimal('1.750'),Decimal(1))
        assert sql('SELECT remaining_qty FROM public.stock_batches WHERE id=:id',id=fresh_batch).scalar_one()==Decimal('1.750')
        assert sql('SELECT written_off_qty FROM public.commerce_batch_reservations WHERE id=:id',id=batch_evidence[0]['reservation_id']).scalar_one()==Decimal('.250')
        assert sql("SELECT quantity_delta FROM public.commerce_inventory_events WHERE event='ORDER_RETURN_WRITEOFF' AND inventory_id=:id",id=inv).scalar_one()==Decimal('-.250')
        assert sql('SELECT count(*) FROM public.sales WHERE store_id=:id',id=store).scalar_one()==sale_count
        call('customer','POST',other+'/cancel')
        assert stock()==(Decimal('1.750'),Decimal(0))
        call('customer','POST','/auth/logout')
        call('customer','GET','/auth/me',status=401)
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(previous)
        auth._attempts.clear()
        db.close();outer.rollback();conn.close();engine.dispose()
