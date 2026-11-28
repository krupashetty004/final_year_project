"""Role-scoped HTTP interface for delivery and COD acknowledgment."""
from decimal import Decimal
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, field_validator, model_validator, StrictBool
from sqlalchemy import text
from sqlalchemy.orm import Session
from app.database.session import get_db
from app.models.entities import User
from app.modules.auth.router import current_user
from .router import transact
from . import lifecycle as service
from .refund_policy import damage_scope
from app.modules.delivery.batch_live import preview as preview_batch,assign_batch

router=APIRouter(prefix='/commerce',tags=['fulfillment'])

class Location(BaseModel):
    latitude:float=Field(ge=-90,le=90,allow_inf_nan=False)
    longitude:float=Field(ge=-180,le=180,allow_inf_nan=False)

class DeliveryConfirmation(Location):
    address:str=Field(min_length=5,max_length=500)
    expected_fee_paise:int=Field(ge=0,le=1000000)
    @field_validator('address')
    @classmethod
    def clean(cls,v):
        v=v.strip()
        if len(v)<5: raise ValueError('Address required')
        return v

class RiderProfile(Location):
    capacity_kg:Decimal=Field(gt=0,le=100,decimal_places=3,allow_inf_nan=False)
    available:bool

class Assignment(BaseModel):
    verified_load_kg:Decimal=Field(gt=0,le=100,decimal_places=3,allow_inf_nan=False)
    max_route_minutes:int|None=Field(default=None,ge=1,le=1440,strict=True)

class BatchOrder(BaseModel):
    order_id:UUID
    verified_load_kg:Decimal=Field(gt=0,le=100,decimal_places=3,allow_inf_nan=False)
    max_minutes:int=Field(ge=1,le=1440,strict=True)

class BatchPreview(BaseModel):
    rider_id:UUID
    orders:list[BatchOrder]=Field(min_length=2,max_length=2)
    @model_validator(mode='after')
    def distinct(self):
        if self.orders[0].order_id==self.orders[1].order_id:raise ValueError('Two distinct orders required')
        return self

class BatchAssignment(BatchPreview):
    batch_id:UUID

class CashReport(BaseModel):
    collected_paise:int=Field(gt=0)

def require(user,*roles):
    if user.role not in roles: raise HTTPException(403,'Role not authorized')

@router.post('/orders/{order_id}/delivery-quote')
def quote(order_id:UUID,payload:Location,user:User=Depends(current_user),db:Session=Depends(get_db)):
    require(user,'customer')
    return transact(db,lambda:service.quote(db,user.id,order_id,payload.latitude,payload.longitude))

@router.post('/orders/{order_id}/confirm-delivery-quote')
def confirm_quote(order_id:UUID,payload:DeliveryConfirmation,user:User=Depends(current_user),db:Session=Depends(get_db)):
    require(user,'customer')
    return transact(db,lambda:service.confirm_quote(db,user.id,order_id,payload))

@router.put('/rider/profile')
def profile(payload:RiderProfile,user:User=Depends(current_user),db:Session=Depends(get_db)):
    require(user,'delivery_partner')
    return transact(db,lambda:service.update_rider(db,user.id,payload))

@router.post('/orders/{order_id}/assign-rider')
def assign(order_id:UUID,payload:Assignment,user:User=Depends(current_user),db:Session=Depends(get_db)):
    require(user,'admin')
    return transact(db,lambda:service.assign(db,order_id,payload.verified_load_kg,payload.max_route_minutes))

@router.post('/orders/{order_id}/rider/accept')
def accept(order_id:UUID,user:User=Depends(current_user),db:Session=Depends(get_db)):
    require(user,'delivery_partner')
    return transact(db,lambda:service.rider_action(db,user.id,order_id,'accept'))

@router.post('/orders/{order_id}/rider/decline')
def decline(order_id:UUID,user:User=Depends(current_user),db:Session=Depends(get_db)):
    require(user,'delivery_partner')
    return transact(db,lambda:service.rider_action(db,user.id,order_id,'decline'))

@router.post('/orders/{order_id}/rider/pickups/{store_id}')
def pickup(order_id:UUID,store_id:UUID,user:User=Depends(current_user),db:Session=Depends(get_db)):
    require(user,'delivery_partner')
    return transact(db,lambda:service.rider_action(db,user.id,order_id,'pickup',store_id=store_id))

@router.post('/orders/{order_id}/rider/arrive')
def arrive(order_id:UUID,payload:CashReport,user:User=Depends(current_user),db:Session=Depends(get_db)):
    require(user,'delivery_partner')
    return transact(db,lambda:service.rider_action(db,user.id,order_id,'arrive',cash_paise=payload.collected_paise))

@router.post('/orders/{order_id}/confirm-receipt')
def receipt(order_id:UUID,user:User=Depends(current_user),db:Session=Depends(get_db)):
    require(user,'customer')
    return transact(db,lambda:service.complete(db,user.id,order_id))

@router.get('/orders')
def list_orders(user:User=Depends(current_user),db:Session=Depends(get_db)):
    require(user,'customer','owner','delivery_partner','admin')
    if user.role=='owner':
        # Merchants only see their own store lines, not customer address or other stores.
        result=service.rows(db,"""SELECT o.id AS order_id,i.store_id,i.product_id,i.quantity,i.unit_type,i.status,
          i.total_paise,o.created_at,p.name AS product_name,d.status AS delivery_status FROM public.commerce_order_items i JOIN public.commerce_orders o ON o.id=i.order_id
          LEFT JOIN public.commerce_deliveries d ON d.order_id=o.id
          JOIN public.stores s ON s.id=i.store_id JOIN public.products p ON p.id=i.product_id WHERE s.owner_id=:user
          ORDER BY o.created_at DESC,i.id LIMIT 200""",user=user.id)
    elif user.role=='delivery_partner':
        result=service.rows(db,"""SELECT d.order_id,d.status,CASE WHEN d.status<>'assigned' THEN d.address END AS address,CASE WHEN d.status<>'assigned' THEN d.latitude END AS latitude,CASE WHEN d.status<>'assigned' THEN d.longitude END AS longitude,d.route,
          p.amount_paise AS payable_paise FROM public.commerce_deliveries d
          JOIN public.commerce_payments p ON p.order_id=d.order_id
          WHERE d.rider_id=:user AND d.status NOT IN ('cancelled','delivered')
          ORDER BY d.updated_at DESC LIMIT 100""",user=user.id)
    else:
        result=service.rows(db,"""SELECT o.id AS order_id,o.status,o.total_paise AS merchandise_total_paise,
          d.status AS delivery_status,d.fee_paise,p.status AS payment_status,p.amount_paise AS payable_paise,
          COALESCE((SELECT sum(r.amount_paise) FROM public.commerce_refunds r WHERE r.order_id=o.id),0)::bigint AS refunded_total_paise,o.created_at
          FROM public.commerce_orders o LEFT JOIN public.commerce_deliveries d ON d.order_id=o.id
          LEFT JOIN public.commerce_payments p ON p.order_id=o.id
          WHERE (:admin OR o.customer_id=:user) ORDER BY o.created_at DESC LIMIT 100""",admin=user.role=='admin',user=user.id)
    return [dict(r) for r in result]

@router.get('/notifications')
def notifications(user:User=Depends(current_user),db:Session=Depends(get_db)):
    return [dict(r) for r in service.rows(db,"""SELECT id,order_id,event,created_at,read_at
      FROM public.commerce_notifications WHERE user_id=:user ORDER BY created_at DESC LIMIT 100""",user=user.id)]

@router.post('/notifications/{notification_id}/read')
def mark_read(notification_id:UUID,user:User=Depends(current_user),db:Session=Depends(get_db)):
    def operation():
        found=service.run(db,"""UPDATE public.commerce_notifications SET read_at=COALESCE(read_at,now())
          WHERE id=:id AND user_id=:user RETURNING id""",id=notification_id,user=user.id).scalar_one_or_none()
        if found is None: raise service.CommerceError(404,'Notification not found')
        return {'read':True}
    return transact(db,operation)

class ReleaseReason(BaseModel):
    reason:str=Field(min_length=5,max_length=500)
    @field_validator('reason')
    @classmethod
    def nonblank(cls,value):
        value=value.strip()
        if len(value)<5:raise ValueError('Reason required')
        return value

class Incident(ReleaseReason):
    incident_id:UUID

class DamagedQuantity(BaseModel):
    reservation_id:UUID
    quantity:Decimal=Field(gt=0,le=100000000,decimal_places=3,allow_inf_nan=False)

class ReturnedCancellation(BaseModel):
    incident_id:UUID
    resolution_id:UUID
    returned_store_ids:list[UUID]=Field(min_length=1,max_length=10)
    reason:str=Field(min_length=5,max_length=350)
    all_goods_sellable:StrictBool
    damaged_store_ids:list[UUID]=Field(default_factory=list,max_length=10)
    damaged_quantities:list[DamagedQuantity]=Field(default_factory=list,max_length=200)
    damaged_goods_segregated:StrictBool=False
    no_cash_collected:StrictBool
    refunded_cash_paise:int|None=Field(default=None,gt=0,le=9223372036854775807,strict=True)
    @model_validator(mode='after')
    def attest(self):
        self.reason=self.reason.strip()
        if self.damaged_quantities:
            if self.damaged_store_ids or self.all_goods_sellable or not self.damaged_goods_segregated or len({x.reservation_id for x in self.damaged_quantities})!=len(self.damaged_quantities):
                raise ValueError('Use unique exact damaged quantities OR whole damaged parcels, with segregation attested')
            damage_scope(self.returned_store_ids,[],True,False)
        else:
            damage_scope(self.returned_store_ids,self.damaged_store_ids,self.all_goods_sellable,self.damaged_goods_segregated)
        if len(self.reason)<5 or self.no_cash_collected==(self.refunded_cash_paise is not None):
            raise ValueError('Verify physical return and either no cash or exact cash already returned')
        return self

@router.post('/orders/{order_id}/cancel-returned')
def cancel_returned(order_id:UUID,payload:ReturnedCancellation,user:User=Depends(current_user),db:Session=Depends(get_db)):
    require(user,'admin')
    return transact(db,lambda:service.cancel_returned_order(db,user,order_id,payload))

class FullRefund(BaseModel):
    resolution_id:UUID
    refunded_cash_paise:int=Field(gt=0,le=9223372036854775807,strict=True)
    cash_already_returned:StrictBool
    no_automatic_restock:StrictBool
    reason:str=Field(min_length=5,max_length=350)
    @model_validator(mode='after')
    def attest(self):
        self.reason=self.reason.strip()
        if len(self.reason)<5 or not self.cash_already_returned or not self.no_automatic_restock:
            raise ValueError('Attest physical cash return and no automatic stock reentry')
        return self

@router.post('/orders/{order_id}/record-full-refund')
def full_refund(order_id:UUID,payload:FullRefund,user:User=Depends(current_user),db:Session=Depends(get_db)):
    require(user,'admin')
    return transact(db,lambda:service.record_full_refund(db,user,order_id,payload))

@router.post('/orders/{order_id}/record-refund')
def refund(order_id:UUID,payload:FullRefund,user:User=Depends(current_user),db:Session=Depends(get_db)):
    require(user,'admin')
    return transact(db,lambda:service.record_refund(db,user,order_id,payload))

@router.get('/orders/{order_id}/return-check')
def return_check(order_id:UUID,user:User=Depends(current_user),db:Session=Depends(get_db)):
    require(user,'admin')
    result=service.rows(db,"""SELECT p.store_id,s.name AS store_name FROM public.commerce_pickups p
        JOIN public.stores s ON s.id=p.store_id WHERE p.order_id=:id AND p.collected_at IS NOT NULL ORDER BY p.store_id""",id=order_id)
    return [dict(r) for r in result]


@router.get('/orders/{order_id}/return-batches')
def return_batches(order_id:UUID,user:User=Depends(current_user),db:Session=Depends(get_db)):
    require(user,'admin')
    result=service.rows(db,"""SELECT r.id AS reservation_id,r.quantity,i.unit_type,p.name AS product_name,s.name AS store_name,b.batch_code
      FROM public.commerce_batch_reservations r JOIN public.commerce_order_items i ON i.id=r.order_item_id
      JOIN public.commerce_pickups c ON c.order_id=i.order_id AND c.store_id=i.store_id
      JOIN public.products p ON p.id=i.product_id JOIN public.stores s ON s.id=i.store_id
      JOIN public.stock_batches b ON b.id=r.batch_id
      WHERE i.order_id=:id AND c.collected_at IS NOT NULL AND r.status='reserved' ORDER BY s.name,p.name,b.batch_code,r.id LIMIT 201""",id=order_id)
    if len(result)>200:raise HTTPException(409,'Too many return batches; manual reconciliation required')
    return [{**dict(r),'quantity':str(r['quantity'])} for r in result]


@router.post('/orders/{order_id}/release-assignment')
def release(order_id:UUID,payload:ReleaseReason,user:User=Depends(current_user),db:Session=Depends(get_db)):
    require(user,'admin')
    return transact(db,lambda:service.release_assignment(db,order_id,payload.reason))

@router.post('/orders/{order_id}/incident')
def incident(order_id:UUID,payload:Incident,user:User=Depends(current_user),db:Session=Depends(get_db)):
    require(user,'admin','delivery_partner')
    return transact(db,lambda:service.report_incident(db,user,order_id,payload))

@router.get('/delivery/incidents')
def incidents(user:User=Depends(current_user),db:Session=Depends(get_db)):
    require(user,'admin')
    return [dict(r) for r in service.rows(db,"""SELECT id,order_id,stage,reason,created_at
        FROM public.delivery_incidents ORDER BY created_at DESC LIMIT 100""")]

@router.post('/delivery/batch-preview')
def batch_preview(payload:BatchPreview,user:User=Depends(current_user),db:Session=Depends(get_db)):
    require(user,'admin')
    return transact(db,lambda:preview_batch(db,payload))

@router.post('/delivery/assign-batch')
def batch_assign(payload:BatchAssignment,user:User=Depends(current_user),db:Session=Depends(get_db)):
    require(user,'admin')
    return transact(db,lambda:assign_batch(db,payload))

@router.get('/delivery/metrics')
def metrics(user:User=Depends(current_user),db:Session=Depends(get_db)):
    require(user,'admin')
    # Observed event timestamps, not GPS truth or a trained ETA model.
    return dict(service.one(db,"""SELECT count(*) AS assignments,
      count(*) FILTER (WHERE h.status='declined') AS declined,
      count(*) FILTER (WHERE h.status='released') AS released,
      count(*) FILTER (WHERE h.arrived_at IS NOT NULL) AS arrival_samples,
      avg(abs(extract(epoch FROM (h.arrived_at-h.assigned_at))/60-
        CAST(h.route->>'estimated_travel_and_wait_minutes' AS numeric)))
        FILTER (WHERE h.arrived_at IS NOT NULL AND h.route ? 'estimated_travel_and_wait_minutes') AS mean_absolute_dispatch_to_arrival_error_min,
      count(*) FILTER (WHERE h.route->>'distance_type'='road_network') AS road_estimate_assignments
      FROM public.delivery_assignment_history h"""))
