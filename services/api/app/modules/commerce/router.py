from uuid import UUID
from fastapi import APIRouter,Depends,HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import text
from app.database.session import get_db
from app.models.entities import User
from app.modules.auth.router import current_user
from .contracts import CheckoutRequest
from .service import CommerceError,checkout,cancel,expire_stale,prepare_store

router=APIRouter(prefix='/commerce',tags=['commerce'])

def transact(db,fn):
    try:
        result=fn();db.commit();return result
    except CommerceError as e:
        db.rollback();raise HTTPException(e.code,e.message) from e
    except Exception:
        db.rollback();raise

@router.post('/checkout')
def create_checkout(payload:CheckoutRequest,user:User=Depends(current_user),db:Session=Depends(get_db)):
    if user.role!='customer': raise HTTPException(403,'Customer role required')
    def operation():
        expire_stale(db,customer_id=user.id)
        return checkout(db,user.id,payload)
    return transact(db,operation)

@router.post('/orders/{order_id}/cancel')
def cancel_order(order_id:UUID,user:User=Depends(current_user),db:Session=Depends(get_db)):
    if user.role!='customer': raise HTTPException(403,'Customer role required')
    return transact(db,lambda:cancel(db,user.id,order_id))

@router.post('/orders/{order_id}/stores/{store_id}/prepare')
def prepare(order_id:UUID,store_id:UUID,user:User=Depends(current_user),db:Session=Depends(get_db)):
    if user.role not in ('owner','admin'): raise HTTPException(403,'Merchant role required')
    return transact(db,lambda:prepare_store(db,user.id,user.role,order_id,store_id))

@router.get('/orders/{order_id}')
def get_order(order_id:UUID,user:User=Depends(current_user),db:Session=Depends(get_db)):
    if user.role!='customer': raise HTTPException(403,'Customer role required')
    order=db.execute(text('SELECT id,status,payment_method,total_paise,created_at,expires_at FROM public.commerce_orders WHERE id=:id AND customer_id=:customer'),{'id':order_id,'customer':user.id}).mappings().one_or_none()
    if order is None: raise HTTPException(404,'Order not found')
    items=db.execute(text('SELECT i.store_id,i.product_id,i.quantity,i.unit_type,i.unit_price_paise,i.total_paise,i.status,p.name AS product_name,s.name AS store_name FROM public.commerce_order_items i JOIN public.products p ON p.id=i.product_id JOIN public.stores s ON s.id=i.store_id WHERE i.order_id=:id ORDER BY i.id'),{'id':order_id}).mappings().all()
    fulfillment=None
    if db.execute(text("SELECT to_regclass('public.commerce_deliveries')")).scalar_one() is not None:
        fulfillment=db.execute(text("""SELECT d.status AS delivery_status,d.fee_paise,
            p.status AS payment_status,p.amount_paise AS payable_paise FROM public.commerce_deliveries d
            JOIN public.commerce_payments p ON p.order_id=d.order_id WHERE d.order_id=:id"""),{'id':order_id}).mappings().one_or_none()
    refunded=0
    if db.execute(text("SELECT to_regclass('public.commerce_refunds')")).scalar_one() is not None:
        refunded=int(db.execute(text('SELECT COALESCE(sum(amount_paise),0) FROM public.commerce_refunds WHERE order_id=:id'),{'id':order_id}).scalar_one())
    return {'refunded_total_paise':refunded,'order_id':str(order['id']),'status':order['status'],'payment_method':order['payment_method'],'payment_status':fulfillment['payment_status'] if fulfillment else 'pending_delivery_confirmation','merchandise_total_paise':order['total_paise'],'created_at':order['created_at'].isoformat(),'expires_at':order['expires_at'].isoformat(),'items':[{'store_id':str(i['store_id']),'product_id':str(i['product_id']),'product_name':i['product_name'],'store_name':i['store_name'],'quantity':str(i['quantity']),'unit_type':i['unit_type'],'unit_price_paise':i['unit_price_paise'],'total_paise':i['total_paise'],'status':i['status']} for i in items],'delivery':dict(fulfillment) if fulfillment else None}