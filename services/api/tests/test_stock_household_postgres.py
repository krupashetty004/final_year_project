"""Cross-account CRUD and merchant operation replay against migrated PostgreSQL."""
import os
from uuid import uuid4
from types import SimpleNamespace
from decimal import Decimal
import pytest
from sqlalchemy import create_engine,text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session
from app.core.config import Settings
from app.modules.inventory.stock_ops import mutate
from app.modules.inventory.stock_router import Receipt,OfflineSale
from app.modules.shopping.household import SavedList,save_list,delete_list,lists,repeat_suggestions
from app.modules.commerce.service import CommerceError
from app.modules.shopping.discovery import Preferences,save_preferences

@pytest.mark.skipif(os.environ.get('RUN_LOCAL_DB_INTEGRATION')!='1',reason='disposable database opt-in required')
def test_stock_and_household_transactions():
    url=Settings().DATABASE_URL; parsed=make_url(url)
    assert parsed.host in ('localhost','127.0.0.1','::1') and parsed.database=='retail_connect_test'
    engine=create_engine(url,hide_parameters=True)
    with engine.connect() as conn:
        tx=conn.begin()
        db=Session(bind=conn,join_transaction_mode='create_savepoint')
        try:
            owner,c1,c2,store,product,inv=[uuid4() for _ in range(6)]
            for uid,role in [(owner,'owner'),(c1,'customer'),(c2,'customer')]:
                db.execute(text("INSERT INTO public.users(id,email,password_hash,full_name,role) VALUES(:id,:email,'unused','CI',:role)"),{'id':uid,'email':uid.hex+'@example.invalid','role':role})
            db.execute(text("INSERT INTO public.stores(id,owner_id,store_code,name,address,city,state,pincode,latitude,longitude,is_verified) VALUES(:id,:owner,:code,'CI','Test','Test','Test','000000',12,77,true)"),{'id':store,'owner':owner,'code':store.hex[:24]})
            db.execute(text("INSERT INTO public.products(id,sku_code,name,brand,category,unit_type,pack_size_value,pack_size_unit,mrp_paise,default_cost_paise,expiry_category) VALUES(:id,:sku,'Rice','CI','Test','kg',1,'kg',10000,6000,'grocery')"),{'id':product,'sku':product.hex})
            db.execute(text("INSERT INTO public.store_inventory(id,store_id,product_id,available_qty,reserved_qty,unit_type,selling_price_paise,cost_price_paise,mrp_paise) VALUES(:id,:store,:product,0,0,'kg',9000,6000,10000)"),{'id':inv,'store':store,'product':product})
            user=SimpleNamespace(id=owner,role='owner')
            receipt=Receipt(operation_id=uuid4(),expected_version=1,quantity='4',batch_code='CI',cost_price_paise=6000)
            assert not mutate(db,user,inv,receipt,'STOCK_ADDED')['replayed']
            assert mutate(db,user,inv,receipt,'STOCK_ADDED')['replayed']
            sale=OfflineSale(operation_id=uuid4(),expected_version=2,quantity='1.25',expected_unit_price_paise=9000)
            assert not mutate(db,user,inv,sale,'OFFLINE_SALE')['replayed']
            assert mutate(db,user,inv,sale,'OFFLINE_SALE')['replayed']
            assert db.execute(text('SELECT available_qty,reserved_qty,version FROM public.store_inventory WHERE id=:id'),{'id':inv}).one()==(Decimal('2.75'),Decimal(0),3)
            with pytest.raises(CommerceError):
                with db.begin_nested():mutate(db,user,inv,receipt.model_copy(update={'operation_id':uuid4()}),'STOCK_ADDED')
            payload=SavedList(name='CI list',items=[{'product_id':product,'quantity_milli':1000,'unit_type':'kg'}])
            lid=save_list(db,c1,payload)['id']
            assert len(lists(db,c1))==1 and lists(db,c2)==[]
            with pytest.raises(CommerceError):
                with db.begin_nested():delete_list(db,c2,lid)
            assert delete_list(db,c1,lid)['deleted']
            assert repeat_suggestions(db,c1)=={'enabled':False,'items':[]}
            save_preferences(db,c1,Preferences(personalized=True))
            assert repeat_suggestions(db,c1)['enabled']
        finally:
            db.close();tx.rollback()
    engine.dispose()
