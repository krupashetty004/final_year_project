"""Transactional merchandise reservation. available_qty is on-hand including reserved.

Caller supplies authenticated identities; this service never relies on API-role RLS.
No payment or delivery assignment is simulated. All operations run within caller
session and require its explicit commit or rollback.
"""
import hashlib,json,uuid
from datetime import datetime,timedelta,timezone
from decimal import Decimal,ROUND_CEILING
from zoneinfo import ZoneInfo
from sqlalchemy import text
from sqlalchemy.orm import Session
from .contracts import CheckoutRequest

class CommerceError(Exception):
    def __init__(self,code,message):self.code=code;self.message=message;super().__init__(message)


def _fingerprint(request):
    lines=sorted((str(x.inventory_id),str(x.quantity.normalize()),x.expected_unit_price_paise) for x in request.items)
    return hashlib.sha256(json.dumps(lines,separators=(',',':')).encode()).hexdigest()


def checkout(db:Session,customer_id:uuid.UUID,request:CheckoutRequest):
    digest=_fingerprint(request); order_id=uuid.uuid4(); now=datetime.now(timezone.utc)
    inserted=db.execute(text('''INSERT INTO public.commerce_orders(id,customer_id,idempotency_key,request_hash,status,payment_method,total_paise,expires_at)
      VALUES (:id,:customer,:key,:hash,'reserved','COD',0,:expires) ON CONFLICT(customer_id,idempotency_key) DO NOTHING RETURNING id'''),
      {'id':order_id,'customer':customer_id,'key':request.idempotency_key,'hash':digest,'expires':now+timedelta(minutes=15)}).scalar_one_or_none()
    if inserted is None:
        existing=db.execute(text('SELECT id,request_hash,status,total_paise,expires_at FROM public.commerce_orders WHERE customer_id=:customer AND idempotency_key=:key'),{'customer':customer_id,'key':request.idempotency_key}).mappings().one()
        if existing['request_hash']!=digest: raise CommerceError(409,'Idempotency key was used for a different basket')
        return {'order_id':str(existing['id']),'status':existing['status'],'merchandise_total_paise':existing['total_paise'],'expires_at':existing['expires_at'].isoformat(),'replayed':True}
    total=0; store_ids=set()
    for item in sorted(request.items,key=lambda x:str(x.inventory_id)):
        inv=db.execute(text('''SELECT i.*,s.is_verified FROM public.store_inventory i JOIN public.stores s ON s.id=i.store_id
          WHERE i.id=:id FOR UPDATE OF i'''),{'id':item.inventory_id}).mappings().one_or_none()
        if inv is None or not inv['is_listed'] or not inv['is_verified']: raise CommerceError(409,'Inventory unavailable')
        store_ids.add(inv['store_id'])
        if len(store_ids)>10:raise CommerceError(422,'At most ten stores per order')
        if inv['selling_price_paise']!=item.expected_unit_price_paise: raise CommerceError(409,'Price changed; review basket')
        if inv['unit_type'] in ('pcs','pack') and item.quantity!=item.quantity.to_integral_value(): raise CommerceError(422,'Packaged item quantity must be whole')
        if inv['available_qty']-inv['reserved_qty']<item.quantity: raise CommerceError(409,'Insufficient stock')
        batches=db.execute(text('''SELECT id,remaining_qty,expiry_date FROM public.stock_batches
          WHERE store_inventory_id=:id AND status IN ('active','expiring_soon') AND remaining_qty>0
          AND (expiry_date IS NULL OR expiry_date >= :today)
          ORDER BY expiry_date ASC NULLS LAST,id FOR UPDATE'''),{'id':item.inventory_id,'today':now.astimezone(ZoneInfo('Asia/Kolkata')).date()}).mappings().all()
        left=item.quantity; allocations=[]
        for batch in batches:
            reserved=db.execute(text("SELECT COALESCE(SUM(quantity),0) FROM public.commerce_batch_reservations WHERE batch_id=:id AND status='reserved'"),{'id':batch['id']}).scalar_one()
            free=max(Decimal(0),batch['remaining_qty']-reserved); take=min(left,free)
            if take>0: allocations.append((batch['id'],take)); left-=take
            if left<=0: break
        if left>0: raise CommerceError(409,'Insufficient unexpired batch stock')
        item_id=uuid.uuid4(); line=int((item.quantity*inv['selling_price_paise']).to_integral_value(rounding=ROUND_CEILING));total+=line
        if line>2147483647: raise CommerceError(422,'Line total exceeds supported sales amount')
        if total>2147483647: raise CommerceError(422,'Order total exceeds supported sales amount')
        db.execute(text('''INSERT INTO public.commerce_order_items(id,order_id,inventory_id,store_id,product_id,quantity,unit_type,unit_price_paise,total_paise,status)
          VALUES(:id,:order,:inv,:store,:product,:qty,:unit,:price,:total,'reserved')'''),{'id':item_id,'order':order_id,'inv':item.inventory_id,'store':inv['store_id'],'product':inv['product_id'],'qty':item.quantity,'unit':inv['unit_type'],'price':inv['selling_price_paise'],'total':line})
        for batch_id,qty in allocations:
            db.execute(text("INSERT INTO public.commerce_batch_reservations(id,order_item_id,batch_id,quantity,status) VALUES(:id,:item,:batch,:qty,'reserved')"),{'id':uuid.uuid4(),'item':item_id,'batch':batch_id,'qty':qty})
        db.execute(text('UPDATE public.store_inventory SET reserved_qty=reserved_qty+:qty,version=version+1,updated_at_utc=now() WHERE id=:id'),{'qty':item.quantity,'id':item.inventory_id})
    db.execute(text('UPDATE public.commerce_orders SET total_paise=:total WHERE id=:id'),{'total':total,'id':order_id})
    return {'order_id':str(order_id),'status':'reserved','merchandise_total_paise':total,'expires_at':(now+timedelta(minutes=15)).isoformat(),'replayed':False,'notice':'COD pending; delivery cost and assignment are not included.'}


def cancel(db:Session,customer_id:uuid.UUID,order_id:uuid.UUID):
    order=db.execute(text('SELECT * FROM public.commerce_orders WHERE id=:id AND customer_id=:customer FOR UPDATE'),{'id':order_id,'customer':customer_id}).mappings().one_or_none()
    if order is None: raise CommerceError(404,'Order not found')
    if order['status']=='cancelled': return {'order_id':str(order_id),'status':'cancelled'}
    if db.execute(text("SELECT to_regclass('public.delivery_batches')")).scalar_one() is not None:
        from app.modules.delivery.batch_lock import lock_group
        delivery=db.execute(text("SELECT * FROM public.commerce_deliveries WHERE order_id=:id FOR UPDATE"),{'id':order_id}).mappings().one_or_none()
        lock_group(db,delivery)
    items=db.execute(text('SELECT * FROM public.commerce_order_items WHERE order_id=:id ORDER BY inventory_id FOR UPDATE'),{'id':order_id}).mappings().all()
    if order['status'] not in ('reserved','prepared') or any(x['status'] not in ('reserved','prepared') for x in items): raise CommerceError(409,'Order cannot be cancelled in its current state')
    for item in items:
        updated=db.execute(text('UPDATE public.store_inventory SET reserved_qty=reserved_qty-:qty,version=version+1,updated_at_utc=now() WHERE id=:id AND reserved_qty>=:qty RETURNING id'),{'qty':item['quantity'],'id':item['inventory_id']}).scalar_one_or_none()
        if updated is None: raise CommerceError(409,'Reservation state conflict')
        db.execute(text("UPDATE public.commerce_batch_reservations SET status='released' WHERE order_item_id=:id AND status='reserved'"),{'id':item['id']})
    db.execute(text("UPDATE public.commerce_order_items SET status='cancelled' WHERE order_id=:id"),{'id':order_id})
    db.execute(text("UPDATE public.commerce_orders SET status='cancelled' WHERE id=:id"),{'id':order_id})
    # Migration 0004 adds delivery/payment state; retain rollback-test compatibility with 0003.
    if db.execute(text("SELECT to_regclass('public.commerce_deliveries')")).scalar_one() is not None:
        delivery=db.execute(text("SELECT rider_id FROM public.commerce_deliveries WHERE order_id=:id FOR UPDATE"),{'id':order_id}).mappings().one_or_none()
        db.execute(text("UPDATE public.commerce_deliveries SET status='cancelled',updated_at=now() WHERE order_id=:id"),{'id':order_id})
        db.execute(text("UPDATE public.commerce_payments SET status='cancelled' WHERE order_id=:id"),{'id':order_id})
        if db.execute(text("SELECT to_regclass('public.delivery_assignment_history')")).scalar_one() is not None:
            db.execute(text("""UPDATE public.delivery_assignment_history SET status='cancelled',ended_at=now(),
                release_reason='Customer cancellation' WHERE order_id=:id AND status IN ('assigned','accepted')"""),{'id':order_id})
        from .lifecycle import notify
        notify(db,customer_id,order_id,'cancelled')
        if delivery and delivery['rider_id']: notify(db,delivery['rider_id'],order_id,'cancelled')
        owners=db.execute(text("SELECT DISTINCT s.owner_id FROM public.stores s JOIN public.commerce_order_items i ON i.store_id=s.id WHERE i.order_id=:id"),{'id':order_id}).scalars().all()
        for owner in owners: notify(db,owner,order_id,'cancelled')
    return {'order_id':str(order_id),'status':'cancelled'}


def expire_stale(db:Session,limit:int=50,customer_id:uuid.UUID|None=None):
    """Expire only fully unprepared orders, using locks to avoid duplicate release."""
    rows=db.execute(text("""SELECT o.id,o.customer_id FROM public.commerce_orders o
      WHERE o.status='reserved' AND o.expires_at<=now()
      AND (CAST(:customer AS uuid) IS NULL OR o.customer_id=CAST(:customer AS uuid))
      AND NOT EXISTS (SELECT 1 FROM public.commerce_order_items i WHERE i.order_id=o.id AND i.status<>'reserved')
      ORDER BY o.expires_at FOR UPDATE OF o SKIP LOCKED LIMIT :limit"""),{'limit':limit,'customer':customer_id}).mappings().all()
    for row in rows: cancel(db,row['customer_id'],row['id'])
    return len(rows)


def prepare_store(db:Session,user_id:uuid.UUID,role:str,order_id:uuid.UUID,store_id:uuid.UUID):
    store=db.execute(text('SELECT owner_id FROM public.stores WHERE id=:id'),{'id':store_id}).mappings().one_or_none()
    if store is None or (role!='admin' and (role!='owner' or store['owner_id']!=user_id)): raise CommerceError(404,'Store not found')
    order=db.execute(text('SELECT * FROM public.commerce_orders WHERE id=:id FOR UPDATE'),{'id':order_id}).mappings().one_or_none()
    if order is None: raise CommerceError(404,'Order not found')
    items=db.execute(text('SELECT * FROM public.commerce_order_items WHERE order_id=:order AND store_id=:store ORDER BY inventory_id FOR UPDATE'),{'order':order_id,'store':store_id}).mappings().all()
    if not items: raise CommerceError(404,'Store fulfillment not found')
    if all(x['status']=='prepared' for x in items): return {'order_id':str(order_id),'store_id':str(store_id),'status':'prepared','replayed':True}
    already_prepared=db.execute(text("SELECT EXISTS (SELECT 1 FROM public.commerce_order_items WHERE order_id=:id AND status='prepared')"),{'id':order_id}).scalar_one()
    if order['status']!='reserved' or (order['expires_at']<=datetime.now(timezone.utc) and not already_prepared) or any(x['status']!='reserved' for x in items): raise CommerceError(409,'Order is no longer eligible for preparation')
    for item in items:
        db.execute(text('SELECT id FROM public.store_inventory WHERE id=:id FOR UPDATE'),{'id':item['inventory_id']}).scalar_one()
        allocations=db.execute(text("""SELECT r.quantity,b.remaining_qty,b.expiry_date,b.status
          FROM public.commerce_batch_reservations r JOIN public.stock_batches b ON b.id=r.batch_id
          WHERE r.order_item_id=:item AND r.status='reserved' ORDER BY b.id FOR UPDATE OF b,r"""),{'item':item['id']}).mappings().all()
        if sum((a['quantity'] for a in allocations),Decimal(0))!=item['quantity']: raise CommerceError(409,'Batch reservation state conflict')
        for a in allocations:
            if a['status'] not in ('active','expiring_soon') or a['remaining_qty']<a['quantity'] or (a['expiry_date'] and a['expiry_date']<datetime.now(ZoneInfo('Asia/Kolkata')).date()): raise CommerceError(409,'A reserved batch is expired or unavailable')
        # Preparation does not constitute payment, delivery or a completed sale.
        db.execute(text("UPDATE public.commerce_order_items SET status='prepared' WHERE id=:id"),{'id':item['id']})
    pending=db.execute(text("SELECT count(*) FROM public.commerce_order_items WHERE order_id=:id AND status<>'prepared'"),{'id':order_id}).scalar_one()
    if pending==0: db.execute(text("UPDATE public.commerce_orders SET status='prepared' WHERE id=:id"),{'id':order_id})
    return {'order_id':str(order_id),'store_id':str(store_id),'status':'prepared','replayed':False,'notice':'Merchant preparation only; delivery and payment are not completed.'}
