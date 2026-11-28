from datetime import date
from decimal import Decimal
from uuid import UUID
from fastapi import APIRouter,Depends
from pydantic import BaseModel,Field
from sqlalchemy import text
from sqlalchemy.orm import Session
from app.database.session import get_db
from app.modules.auth.router import current_user
from app.modules.commerce.router import transact
from app.models.entities import User
from app.modules.pricing.merchant_live import authorized_inventory
from .stock_ops import mutate

router=APIRouter(prefix='/merchant/inventory',tags=['merchant stock'])

class StockOperation(BaseModel):
    operation_id:UUID
    expected_version:int=Field(ge=1)
    quantity:Decimal=Field(gt=0,le=1000000,decimal_places=3,allow_inf_nan=False)

class Receipt(StockOperation):
    batch_code:str=Field(min_length=1,max_length=64)
    cost_price_paise:int=Field(ge=0,le=100000000)
    manufactured_date:date|None=None
    expiry_date:date|None=None

class OfflineSale(StockOperation):
    expected_unit_price_paise:int=Field(gt=0,le=100000000)

@router.post('/{inventory_id}/receive')
def receive(inventory_id:UUID,payload:Receipt,user:User=Depends(current_user),db:Session=Depends(get_db)):
    return transact(db,lambda:mutate(db,user,inventory_id,payload,'STOCK_ADDED'))

@router.post('/{inventory_id}/offline-sale')
def sale(inventory_id:UUID,payload:OfflineSale,user:User=Depends(current_user),db:Session=Depends(get_db)):
    return transact(db,lambda:mutate(db,user,inventory_id,payload,'OFFLINE_SALE'))

@router.get('/{inventory_id}/stock-history')
def history(inventory_id:UUID,user:User=Depends(current_user),db:Session=Depends(get_db)):
    def operation():
        authorized_inventory(db,user,inventory_id)
        return [dict(r) for r in db.execute(text("""SELECT id,operation,quantity_delta,detail,created_at
            FROM public.merchant_stock_operations WHERE inventory_id=:id ORDER BY created_at DESC LIMIT 100"""),
            {'id':inventory_id}).mappings().all()]
    return transact(db,operation)

@router.get('/{inventory_id}/operations/{operation_id}')
def operation_status(inventory_id:UUID,operation_id:UUID,user:User=Depends(current_user),db:Session=Depends(get_db)):
    def operation():
        authorized_inventory(db,user,inventory_id)
        found=db.execute(text("""SELECT id FROM public.merchant_stock_operations
          WHERE id=:op AND inventory_id=:inv AND actor_id=:actor"""),
          {'op':operation_id,'inv':inventory_id,'actor':user.id}).scalar_one_or_none()
        return {'committed':found is not None}
    return transact(db,operation)
