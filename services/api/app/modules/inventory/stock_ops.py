"""Merchant stock receipt and offline sale, sharing inventory locks with checkout."""
import hashlib,json,uuid
from datetime import date,datetime
from decimal import Decimal,ROUND_CEILING
from zoneinfo import ZoneInfo
from sqlalchemy import text
from app.modules.commerce.service import CommerceError
from app.modules.commerce.lifecycle import split_revenue
from app.modules.pricing.merchant_live import authorized_inventory

def run(db,sql,**params):return db.execute(text(sql),params)

def mutate(db,user,inventory_id,payload,kind):
    inv=authorized_inventory(db,user,inventory_id,True)
    digest=hashlib.sha256(json.dumps({'inventory_id':str(inventory_id),'kind':kind,
        **payload.model_dump(mode='json')},sort_keys=True).encode()).hexdigest()
    old=run(db,'SELECT * FROM public.merchant_stock_operations WHERE id=:id',id=payload.operation_id).mappings().one_or_none()
    if old:
        if old['actor_id']!=user.id or old['request_hash']!=digest:
            raise CommerceError(409,'Operation identifier already used')
        return {'operation_id':str(payload.operation_id),'replayed':True,'detail':old['detail']}
    if inv['version']!=payload.expected_version:
        raise CommerceError(409,'Inventory changed; refresh before submitting')
    qty=payload.quantity
    if inv['unit_type'] in ('pcs','pack') and qty!=qty.to_integral_value():
        raise CommerceError(422,'Whole packaged quantities required')
    today=datetime.now(ZoneInfo('Asia/Kolkata')).date()
    if kind=='STOCK_ADDED':
        if payload.expiry_date and payload.expiry_date<today:
            raise CommerceError(422,'Cannot receive already expired stock')
        if payload.manufactured_date and (payload.manufactured_date>today or (payload.expiry_date and payload.manufactured_date>payload.expiry_date)):
            raise CommerceError(422,'Invalid manufacturing date')
        batch_id=uuid.uuid4()
        if inv['available_qty']+qty>Decimal('999999999.999'):
            raise CommerceError(422,'Stock exceeds supported quantity')
        run(db,"""INSERT INTO public.stock_batches(id,store_inventory_id,store_id,product_id,
           batch_code,initial_qty,remaining_qty,cost_price_paise,manufactured_date,expiry_date,status)
           VALUES(:id,:inv,:store,:product,:code,:qty,:qty,:cost,:mfg,:expiry,:status)""",
           id=batch_id,inv=inventory_id,store=inv['store_id'],product=inv['product_id'],code=payload.batch_code,
           qty=qty,cost=payload.cost_price_paise,mfg=payload.manufactured_date,expiry=payload.expiry_date,
           status='expiring_soon' if payload.expiry_date and (payload.expiry_date-today).days<=7 else 'active')
        delta=qty;detail={'batch_id':str(batch_id),'quantity':str(qty)}
    elif kind=='OFFLINE_SALE':
        if qty>inv['available_qty']-inv['reserved_qty']:
            raise CommerceError(409,'Insufficient unreserved stock')
        if payload.expected_unit_price_paise!=inv['selling_price_paise']:
            raise CommerceError(409,'Current price changed')
        batches=run(db,"""SELECT id,remaining_qty,cost_price_paise FROM public.stock_batches
          WHERE store_inventory_id=:id AND remaining_qty>0 AND status IN ('active','expiring_soon')
          AND (expiry_date IS NULL OR expiry_date>=:today)
          ORDER BY expiry_date NULLS LAST,id FOR UPDATE""",id=inventory_id,today=today).mappings().all()
        left=qty;allocations=[]
        for b in batches:
            reserved=run(db,"""SELECT COALESCE(sum(quantity),0) FROM public.commerce_batch_reservations
              WHERE batch_id=:id AND status='reserved'""",id=b['id']).scalar_one()
            take=min(left,max(Decimal(0),b['remaining_qty']-reserved))
            if take>0:allocations.append((b,take));left-=take
            if left==0:break
        if left:raise CommerceError(409,'Insufficient unexpired unreserved batch stock')
        total=int((qty*inv['selling_price_paise']).to_integral_value(rounding=ROUND_CEILING))
        if total>2147483647:raise CommerceError(422,'Sale exceeds supported amount')
        revenue=split_revenue(total,[a[1] for a in allocations])
        for (b,take),amount in zip(allocations,revenue):
            run(db,"""UPDATE public.stock_batches SET remaining_qty=remaining_qty-:qty,
               status=CASE WHEN remaining_qty=:qty THEN 'depleted' ELSE status END WHERE id=:id""",qty=take,id=b['id'])
            run(db,"""INSERT INTO public.sales(store_id,product_id,batch_id,sold_at_utc,quantity,
              unit_type,unit_selling_price_paise,unit_cost_paise,total_revenue_paise,is_synthetic)
              SELECT :store,:product,:batch,now(),:qty,:unit,:price,:cost,:amount,is_synthetic
              FROM public.stores WHERE id=:store""",store=inv['store_id'],product=inv['product_id'],
              batch=b['id'],qty=take,unit=inv['unit_type'],price=inv['selling_price_paise'],cost=b['cost_price_paise'],amount=amount)
        delta=-qty;detail={'quantity':str(qty),'revenue_paise':total,'batches':[str(a[0]['id']) for a in allocations]}
    else:raise CommerceError(422,'Unsupported operation')
    run(db,"""UPDATE public.store_inventory SET available_qty=available_qty+:delta,
       version=version+1,updated_at_utc=now() WHERE id=:id""",delta=delta,id=inventory_id)
    inserted=run(db,"""INSERT INTO public.merchant_stock_operations(id,inventory_id,actor_id,operation,quantity_delta,request_hash,detail)
       VALUES(:id,:inv,:actor,:kind,:delta,:hash,CAST(:detail AS jsonb)) ON CONFLICT(id) DO NOTHING RETURNING id""",
       id=payload.operation_id,inv=inventory_id,actor=user.id,kind=kind,delta=delta,hash=digest,
       detail=json.dumps(detail)).scalar_one_or_none()
    if inserted is None:raise CommerceError(409,'Operation identifier already used; transaction rolled back')
    return {'operation_id':str(payload.operation_id),'replayed':False,'detail':detail}
