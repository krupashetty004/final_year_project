"""Role-scoped portal read models and administrator store verification."""
from datetime import datetime, timezone
from typing import Literal
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import select, text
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
def inventory(store_id:UUID,limit:int=Query(100,ge=1,le=200),offset:int=Query(0,ge=0),q:str=Query('',max_length=120),
              user:User=Depends(current_user),db:Session=Depends(get_db)):
    require(user,'owner','admin')
    store=db.execute(text("""SELECT id FROM public.stores WHERE id=:id
        AND (:admin OR owner_id=:owner)"""),{'id':store_id,'admin':user.role=='admin','owner':user.id}).scalar_one_or_none()
    if store is None: raise HTTPException(404,'Store not found')
    return rows(db,"""SELECT i.id,i.product_id,p.name,p.brand,i.unit_type,i.available_qty,
        i.reserved_qty,i.incoming_qty,i.selling_price_paise,i.mrp_paise,i.version,
        i.reorder_point_qty,i.is_listed FROM public.store_inventory i
        JOIN public.products p ON p.id=i.product_id WHERE i.store_id=:store
        AND (:q='' OR strpos(lower(p.name),lower(:q))>0 OR strpos(lower(p.brand),lower(:q))>0 OR p.sku_code=:q)
        ORDER BY p.name,i.id LIMIT :limit OFFSET :offset""",store=store_id,limit=limit,offset=offset,q=q.strip())

@router.get('/admin/users')
def users(limit:int=Query(100,ge=1,le=200),offset:int=Query(0,ge=0),user:User=Depends(current_user),db:Session=Depends(get_db)):
    require(user,'admin')
    return rows(db,"""SELECT id,full_name,email,role,is_active,is_synthetic,approval_status
        FROM public.users ORDER BY created_at_utc DESC,id LIMIT :limit OFFSET :offset""",limit=limit,offset=offset)

@router.get('/admin/access-requests')
def access_requests(limit:int=Query(100,ge=1,le=200),offset:int=Query(0,ge=0),user:User=Depends(current_user),db:Session=Depends(get_db)):
    require(user,'admin')
    return rows(db,"""SELECT id,full_name,email,role AS requested_role,approval_requested_at_utc
        FROM public.users WHERE approval_status='pending'
        ORDER BY approval_requested_at_utc,id LIMIT :limit OFFSET :offset""",limit=limit,offset=offset)

class AccessDecision(BaseModel):
    decision:Literal['approve','reject']

@router.post('/admin/access-requests/{request_id}/decision')
def decide_access_request(request_id:UUID,payload:AccessDecision,user:User=Depends(current_user),db:Session=Depends(get_db)):
    require(user,'admin')
    def operation():
        applicant=db.scalar(select(User).where(User.id==request_id).with_for_update())
        if applicant is None:raise CommerceError(404,'Access request not found')
        if applicant.approval_status!='pending':raise CommerceError(409,'Access request has already been reviewed')
        if applicant.role not in ('owner','delivery_partner','admin'):
            raise CommerceError(409,'Access request has an invalid role')
        if applicant.id==user.id:raise CommerceError(409,'Administrators cannot approve their own access')
        approved=payload.decision=='approve'
        applicant.approval_status='approved' if approved else 'rejected'
        applicant.is_active=approved
        applicant.approval_decided_at_utc=datetime.now(timezone.utc)
        applicant.approval_decided_by_user_id=user.id
        applicant.updated_at_utc=datetime.now(timezone.utc)
        return {'id':str(applicant.id),'role':applicant.role,
            'status':applicant.approval_status,'is_active':applicant.is_active}
    return transact(db,operation)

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

# Stage 13 portal endpoints: all reads and writes are role scoped.
from uuid import uuid4
from pydantic import Field,field_validator,model_validator
from app.core.security import hash_password

class AddressInput(BaseModel):
    label:str=Field(min_length=1,max_length=40)
    address:str=Field(min_length=5,max_length=500)
    latitude:float=Field(ge=-90,le=90,allow_inf_nan=False)
    longitude:float=Field(ge=-180,le=180,allow_inf_nan=False)
    @field_validator('label','address')
    @classmethod
    def clean(cls,v):
        if not v.strip():raise ValueError('Required field')
        return v.strip()
    @model_validator(mode='after')
    def validate_address(self):
        if len(self.address)<5:raise ValueError('Address required')
        return self

@router.get('/customer/addresses')
def addresses(user:User=Depends(current_user),db:Session=Depends(get_db)):
    require(user,'customer')
    return rows(db,"SELECT id,label,address,latitude,longitude FROM public.customer_addresses WHERE customer_id=:id ORDER BY created_at,id",id=user.id)

@router.post('/customer/addresses')
def save_address(payload:AddressInput,user:User=Depends(current_user),db:Session=Depends(get_db)):
    require(user,'customer')
    def operation():
        db.execute(text('SELECT id FROM public.users WHERE id=:id FOR UPDATE'),{'id':user.id})
        count=db.execute(text('SELECT count(*) FROM public.customer_addresses WHERE customer_id=:id'),{'id':user.id}).scalar_one()
        if count>=10:raise CommerceError(409,'Address limit reached')
        return dict(db.execute(text("""INSERT INTO public.customer_addresses(customer_id,label,address,latitude,longitude)
           VALUES(:customer,:label,:address,:latitude,:longitude) RETURNING id,label,address,latitude,longitude"""),
           {'customer':user.id,**payload.model_dump()}).mappings().one())
    return transact(db,operation)

@router.delete('/customer/addresses/{address_id}')
def delete_address(address_id:UUID,user:User=Depends(current_user),db:Session=Depends(get_db)):
    require(user,'customer')
    def operation():
        result=db.execute(text('DELETE FROM public.customer_addresses WHERE customer_id=:customer AND id=:id RETURNING id'),
          {'customer':user.id,'id':address_id}).scalar_one_or_none()
        if result is None:raise CommerceError(404,'Address not found')
        return {'deleted':True}
    return transact(db,operation)

def store_scope(db,user,store_id,lock=False):
    require(user,'owner','admin')
    result=db.execute(text('SELECT * FROM public.stores WHERE id=:id AND (:admin OR owner_id=:owner)'+(' FOR UPDATE' if lock else '')),
        {'id':store_id,'admin':user.role=='admin','owner':user.id}).mappings().one_or_none()
    if result is None:raise CommerceError(404,'Store not found')
    return result

class StoreInput(AddressInput):
    name:str=Field(min_length=1,max_length=180)
    city:str=Field(min_length=1,max_length=100)
    state:str=Field(min_length=1,max_length=100)
    pincode:str=Field(pattern=r'^[0-9]{6}$')
    label:str='store'
    @field_validator('name','city','state')
    @classmethod
    def clean_name(cls,v):
        if not v.strip():raise ValueError('Required field')
        return v.strip()

@router.post('/merchant/stores')
def create_store(payload:StoreInput,user:User=Depends(current_user),db:Session=Depends(get_db)):
    require(user,'owner')
    def operation():
        db.execute(text('SELECT id FROM public.users WHERE id=:id FOR UPDATE'),{'id':user.id})
        if db.execute(text('SELECT count(*) FROM public.stores WHERE owner_id=:id'),{'id':user.id}).scalar_one()>=10:
            raise CommerceError(409,'Store limit reached')
        values=payload.model_dump(exclude={'label'})
        return dict(db.execute(text("""INSERT INTO public.stores(owner_id,store_code,name,address,city,state,pincode,latitude,longitude,is_verified,is_synthetic)
          VALUES(:owner,:code,:name,:address,:city,:state,:pincode,:latitude,:longitude,false,:synthetic)
          RETURNING id,name,city,is_verified"""),{**values,'owner':user.id,'code':uuid4().hex,'synthetic':user.is_synthetic}).mappings().one())
    return transact(db,operation)

@router.get('/merchant/stores/{store_id}/unlisted-products')
def unlisted_products(store_id:UUID,q:str=Query('',max_length=120),user:User=Depends(current_user),db:Session=Depends(get_db)):
    try:store_scope(db,user,store_id)
    except CommerceError as e:raise HTTPException(e.code,e.message) from e
    return rows(db,"""SELECT p.id,p.name,p.brand,p.unit_type,p.mrp_paise,p.default_cost_paise FROM public.products p
      WHERE (strpos(lower(p.name),lower(:q))>0 OR strpos(lower(p.brand),lower(:q))>0 OR p.sku_code=:q OR p.barcode=:q OR :q='')
      AND NOT EXISTS(SELECT 1 FROM public.store_inventory i WHERE i.store_id=:store AND i.product_id=p.id)
      ORDER BY p.name,p.id LIMIT 50""",q=q.strip(),store=store_id)

class ListingInput(BaseModel):
    product_id:UUID
    selling_price_paise:int=Field(gt=0,le=100000000)
    cost_price_paise:int=Field(ge=0,le=100000000)

def valid_listing_price(price,cost,mrp,markup):
    return 0<=cost<=price<=mrp and price*10000>=cost*(10000+markup)

@router.post('/merchant/stores/{store_id}/inventory')
def create_listing(store_id:UUID,payload:ListingInput,user:User=Depends(current_user),db:Session=Depends(get_db)):
    def operation():
        store=store_scope(db,user,store_id,True)
        p=db.execute(text('SELECT id,unit_type,mrp_paise,is_synthetic FROM public.products WHERE id=:id'),{'id':payload.product_id}).mappings().one_or_none()
        if p is None:raise CommerceError(404,'Product not found')
        if bool(p['is_synthetic'])!=bool(store['is_synthetic']):raise CommerceError(422,'Do not mix synthetic and real listings')
        if not valid_listing_price(payload.selling_price_paise,payload.cost_price_paise,p['mrp_paise'],store['default_min_margin_bps']):
            raise CommerceError(422,'Price violates MRP, cost or minimum markup')
        found=db.execute(text("""INSERT INTO public.store_inventory(store_id,product_id,unit_type,available_qty,reserved_qty,
           selling_price_paise,cost_price_paise,mrp_paise,min_margin_bps)
           VALUES(:store,:product,:unit,0,0,:price,:cost,:mrp,:margin)
           ON CONFLICT(store_id,product_id) DO NOTHING RETURNING id"""),
           {'store':store_id,'product':payload.product_id,'unit':p['unit_type'],'price':payload.selling_price_paise,'cost':payload.cost_price_paise,
            'mrp':p['mrp_paise'],'margin':store['default_min_margin_bps']}).scalar_one_or_none()
        if found is None:raise CommerceError(409,'Listing already exists')
        return {'id':str(found),'notice':'Listing has zero stock; use verified receipt to add batches'}
    return transact(db,operation)

@router.get('/merchant/stores/{store_id}/analytics')
def analytics(store_id:UUID,user:User=Depends(current_user),db:Session=Depends(get_db)):
    try:store_scope(db,user,store_id)
    except CommerceError as e:raise HTTPException(e.code,e.message) from e
    series=rows(db,"""WITH days AS (SELECT generate_series((now() AT TIME ZONE 'Asia/Kolkata')::date-29,
       (now() AT TIME ZONE 'Asia/Kolkata')::date,interval '1 day')::date AS day),
      totals AS (SELECT (sold_at_utc AT TIME ZONE 'Asia/Kolkata')::date AS day,
        sum(total_revenue_paise) AS revenue_paise,
        sum(total_revenue_paise-quantity*unit_cost_paise) AS gross_profit_paise,
        count(*) FILTER(WHERE is_synthetic) AS synthetic_rows,count(*) AS sale_rows
        FROM public.sales WHERE store_id=:id AND sold_at_utc<=now()
        AND sold_at_utc>=((now() AT TIME ZONE 'Asia/Kolkata')::date-29)::timestamp AT TIME ZONE 'Asia/Kolkata'
        GROUP BY 1)
      SELECT days.day,COALESCE(t.revenue_paise,0) AS revenue_paise,COALESCE(t.gross_profit_paise,0) AS gross_profit_paise,
      COALESCE(t.synthetic_rows,0) AS synthetic_rows,COALESCE(t.sale_rows,0) AS sale_rows FROM days LEFT JOIN totals t USING(day) ORDER BY day""",id=store_id)
    return {'days':series,'basis':'Recorded sales, estimated gross profit before other expenses; zero means no recorded sales, not verified zero demand.'}

@router.get('/rider/profile')
def rider_profile(user:User=Depends(current_user),db:Session=Depends(get_db)):
    require(user,'delivery_partner')
    result=rows(db,'SELECT latitude,longitude,capacity_kg,available,updated_at FROM public.commerce_riders WHERE user_id=:id',id=user.id)
    return {'profile':result[0] if result else None}

@router.get('/rider/history')
def rider_history(user:User=Depends(current_user),db:Session=Depends(get_db)):
    require(user,'delivery_partner')
    return rows(db,"""SELECT h.id,h.order_id,h.status,h.assigned_at,h.ended_at
      FROM public.delivery_assignment_history h WHERE h.rider_id=:id ORDER BY h.assigned_at DESC LIMIT 50""",id=user.id)

@router.get('/admin/overview')
def overview(user:User=Depends(current_user),db:Session=Depends(get_db)):
    require(user,'admin')
    return rows(db,"""SELECT (SELECT count(*) FROM public.users) AS users,
      (SELECT count(*) FROM public.stores) AS stores,
      (SELECT count(*) FROM public.stores WHERE is_verified) AS verified_stores,
      (SELECT count(*) FROM public.commerce_orders) AS orders,
      (SELECT count(*) FROM public.commerce_riders WHERE available AND updated_at>=now()-interval '30 minutes') AS fresh_available_profiles""")[0]

class Provision(BaseModel):
    email:str=Field(min_length=3,max_length=255)
    full_name:str=Field(min_length=1,max_length=160)
    password:str=Field(min_length=12,max_length=72)
    role:Literal['owner','delivery_partner']
    @field_validator('email')
    @classmethod
    def email_value(cls,v):
        v=v.strip().lower()
        if v.count('@')!=1 or any(c.isspace() for c in v) or not all(v.split('@')):raise ValueError('Invalid email')
        return v
    @field_validator('full_name')
    @classmethod
    def name_value(cls,v):
        if not v.strip():raise ValueError('Name required')
        return v.strip()

@router.post('/admin/provision')
def provision(payload:Provision,user:User=Depends(current_user),db:Session=Depends(get_db)):
    require(user,'admin')
    def operation():
        try:hashed=hash_password(payload.password)
        except ValueError as e:raise CommerceError(422,str(e)) from e
        rid=db.execute(text("""INSERT INTO public.users(email,full_name,password_hash,role,is_active,is_synthetic)
          VALUES(:email,:name,:hash,:role,true,:synthetic) ON CONFLICT(email) DO NOTHING RETURNING id"""),
          {'email':payload.email,'name':payload.full_name,'hash':hashed,'role':payload.role,'synthetic':user.is_synthetic}).scalar_one_or_none()
        if rid is None:raise CommerceError(409,'Account email already exists')
        return {'id':str(rid),'role':payload.role}
    return transact(db,operation)
