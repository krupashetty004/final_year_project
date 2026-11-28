"""Role-scoped portal read models and administrator store verification."""
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.orm import Session
from app.database.session import get_db
from app.models.entities import User
from app.modules.auth.router import current_user
from app.modules.commerce.router import transact
from app.modules.commerce.service import CommerceError

router=APIRouter(prefix='/portal',tags=['role portals'])

def require(user,*roles):
    if user.role not in roles:
        raise HTTPException(403,'Role not authorized')

def rows(db,sql,**params):
    return [dict(r) for r in db.execute(text(sql),params).mappings().all()]

@router.get('/merchant/stores')
def merchant_stores(user:User=Depends(current_user),db:Session=Depends(get_db)):
    require(user,'owner','admin')
    return rows(db,"""SELECT id,name,city,is_verified FROM public.stores
        WHERE (:admin OR owner_id=:owner) ORDER BY name,id""",
        admin=user.role=='admin',owner=user.id)

@router.get('/merchant/stores/{store_id}/inventory')
def inventory(store_id:UUID,limit:int=Query(100,ge=1,le=200),offset:int=Query(0,ge=0),
              user:User=Depends(current_user),db:Session=Depends(get_db)):
    require(user,'owner','admin')
    store=db.execute(text("""SELECT id FROM public.stores WHERE id=:id
        AND (:admin OR owner_id=:owner)"""),{'id':store_id,'admin':user.role=='admin','owner':user.id}).scalar_one_or_none()
    if store is None: raise HTTPException(404,'Store not found')
    return rows(db,"""SELECT i.id,i.product_id,p.name,p.brand,i.unit_type,i.available_qty,
        i.reserved_qty,i.incoming_qty,i.selling_price_paise,i.mrp_paise,i.version,
        i.reorder_point_qty,i.is_listed FROM public.store_inventory i
        JOIN public.products p ON p.id=i.product_id WHERE i.store_id=:store
        ORDER BY p.name,i.id LIMIT :limit OFFSET :offset""",store=store_id,limit=limit,offset=offset)

@router.get('/admin/users')
def users(limit:int=Query(100,ge=1,le=200),offset:int=Query(0,ge=0),user:User=Depends(current_user),db:Session=Depends(get_db)):
    require(user,'admin')
    return rows(db,"""SELECT id,full_name,email,role,is_active,is_synthetic
        FROM public.users ORDER BY created_at_utc DESC,id LIMIT :limit OFFSET :offset""",limit=limit,offset=offset)

@router.get('/admin/stores')
def stores(limit:int=Query(100,ge=1,le=200),offset:int=Query(0,ge=0),user:User=Depends(current_user),db:Session=Depends(get_db)):
    require(user,'admin')
    return rows(db,"""SELECT id,name,city,state,is_verified,is_synthetic FROM public.stores
        ORDER BY name,id LIMIT :limit OFFSET :offset""",limit=limit,offset=offset)

class Verification(BaseModel):
    verified:bool

@router.put('/admin/stores/{store_id}/verification')
def verify_store(store_id:UUID,payload:Verification,user:User=Depends(current_user),db:Session=Depends(get_db)):
    require(user,'admin')
    def operation():
        found=db.execute(text("""UPDATE public.stores SET is_verified=:verified,updated_at_utc=now()
            WHERE id=:id RETURNING id"""),{'id':store_id,'verified':payload.verified}).scalar_one_or_none()
        if found is None: raise CommerceError(404,'Store not found')
        return {'id':str(found),'is_verified':payload.verified}
    return transact(db,operation)

@router.get('/merchant/agent-runs')
def runs(user:User=Depends(current_user),db:Session=Depends(get_db)):
    require(user,'owner','admin')
    return rows(db,"""SELECT a.id,a.agent_type,a.model_name,a.status,a.latency_ms,a.started_at_utc
        FROM public.agent_runs a LEFT JOIN public.stores s ON s.id=a.store_id
        WHERE (:admin OR s.owner_id=:owner) ORDER BY a.started_at_utc DESC LIMIT 100""",
        admin=user.role=='admin',owner=user.id)

@router.get('/rider/orders/{order_id}/pickups')
def pickups(order_id:UUID,user:User=Depends(current_user),db:Session=Depends(get_db)):
    require(user,'delivery_partner')
    delivery=db.execute(text("""SELECT order_id FROM public.commerce_deliveries WHERE order_id=:id
        AND rider_id=:rider AND status IN ('assigned','accepted','picking_up','picked_up','arrived')"""),
        {'id':order_id,'rider':user.id}).scalar_one_or_none()
    if delivery is None: raise HTTPException(404,'Delivery not found')
    return rows(db,"""SELECT p.store_id,p.collected_at,s.name,s.address,s.latitude,s.longitude
       FROM public.commerce_pickups p JOIN public.stores s ON s.id=p.store_id
       WHERE p.order_id=:id ORDER BY s.name,p.store_id""",id=order_id)
