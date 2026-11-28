from datetime import date
from decimal import Decimal
from uuid import uuid4
import pytest
from app.modules.inventory.stock_router import Receipt,OfflineSale
from app.demo_seed import select_accounts,prepare

def test_stock_receipt_contract():
    receipt=Receipt(operation_id=uuid4(),expected_version=1,quantity='2.125',batch_code='B',cost_price_paise=500)
    assert receipt.quantity==Decimal('2.125')
    with pytest.raises(ValueError):
        OfflineSale(operation_id=uuid4(),expected_version=1,quantity='0.0001',expected_unit_price_paise=100)
    with pytest.raises(ValueError):
        Receipt(operation_id=uuid4(),expected_version=0,quantity='1',batch_code='B',cost_price_paise=500)

def test_demo_sanitization():
    data={'users':[{'id':'o','role':'owner'},{'id':'c','role':'customer'},{'id':'r','role':'delivery_partner'},
                   {'id':'inactive','role':'customer'}],
          'stores':[{'id':'s','owner_id':'o','store_code':'1','is_verified':1}],
          'store_inventory':[{'store_id':'s','reserved_qty':2,'last_price_changed_at_utc':'x'}],
          'stock_batches':[{'remaining_qty':0,'status':'active'}],'suppliers':[{'contact_phone':'x'}]}
    # Selection uses first ID in source order (real snapshot is sorted).
    selected,store,shift=prepare(data,{role:'hash-'+role for role in ('owner','customer','delivery_partner','admin')},True,date(2026,11,28))
    assert data['store_inventory'][0]['reserved_qty']==0
    assert data['users'][3]['is_active']==0
    assert data['users'][0]['email']=='demo-owner@example.invalid'
    assert data['users'][0]['phone'] is None
    assert data['stock_batches'][0]['status']=='depleted'
    assert shift.days==15
