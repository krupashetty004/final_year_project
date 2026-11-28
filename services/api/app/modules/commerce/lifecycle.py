"""Authorized, transaction-scoped COD fulfillment.

Delivery fees are an explicit demo tariff, not a road-distance quote. Rider
capacity is checked against an operator-verified load. Cash is acknowledged
by the rider and customer, not verified by a payment gateway.
"""
import json
import math
from decimal import Decimal
from datetime import datetime,timezone
from zoneinfo import ZoneInfo
from uuid import UUID
from sqlalchemy import text
from app.modules.delivery.dispatch import rank_routes
from app.core.config import get_settings
from app.modules.shopping.snapshot import distance_km
from .service import CommerceError
from .return_policy import return_mode
from .refund_policy import damage_scope,writeoff_quantities
from .refund_balance import refund_balance
from .partial_damage import damage_quantity,split_return
from app.modules.delivery.batch_lock import lock_group,guard as batch_guard

def one(db, sql, **params):
    return db.execute(text(sql), params).mappings().one_or_none()

def rows(db, sql, **params):
    return db.execute(text(sql), params).mappings().all()

def run(db, sql, **params):
    return db.execute(text(sql), params)

def order_lock(db, order_id, customer_id=None):
    order = one(db, """SELECT * FROM public.commerce_orders WHERE id=:id
        AND (CAST(:customer AS uuid) IS NULL OR customer_id=CAST(:customer AS uuid))
        FOR UPDATE""", id=order_id, customer=customer_id)
    if order is None:
        raise CommerceError(404, 'Order not found')
    return order

def delivery_lock(db, order_id):
    delivery = one(db, "SELECT * FROM public.commerce_deliveries WHERE order_id=:id FOR UPDATE", id=order_id)
    if delivery is None:
        raise CommerceError(404, 'Delivery not found')
    lock_group(db,delivery)
    return delivery

def notify(db, user_id, order_id, event):
    run(db, """INSERT INTO public.commerce_notifications(user_id,order_id,event)
        VALUES(:user,:order,:event) ON CONFLICT(user_id,order_id,event) DO NOTHING""",
        user=user_id, order=order_id, event=event)

def tariff(store_locations, lat, lon):
    if not -90 <= lat <= 90 or not -180 <= lon <= 180 or not store_locations:
        raise CommerceError(422, 'Invalid delivery location')
    fee = 0
    for s in store_locations:
        km = distance_km(s['latitude'], s['longitude'], lat, lon)
        if not math.isfinite(km) or km > 5:
            raise CommerceError(409, 'A store is outside the 5 km demo delivery radius')
        fee += 2000 + round(km * 500)
    return fee

def stores_for_order(db, order_id):
    return rows(db, """SELECT DISTINCT s.id,s.latitude,s.longitude,s.owner_id
        FROM public.commerce_order_items i JOIN public.stores s ON s.id=i.store_id
        WHERE i.order_id=:id ORDER BY s.id""", id=order_id)

def quote(db, customer_id, order_id, lat, lon):
    order = order_lock(db, order_id, customer_id)
    if order['status'] not in ('reserved','prepared'):
        raise CommerceError(409, 'Order cannot be quoted in this state')
    if order['status']=='reserved' and order['expires_at']<=datetime.now(timezone.utc):
        raise CommerceError(409,'Reservation expired; review order history')
    existing = one(db, 'SELECT * FROM public.commerce_deliveries WHERE order_id=:id', id=order_id)
    if existing:
        raise CommerceError(409, 'Delivery already confirmed')
    fee = tariff(stores_for_order(db, order_id), lat, lon)
    budget=order['approved_budget_paise']
    if budget is not None and order['total_paise']+fee>budget:
        raise CommerceError(409,'Delivery would exceed the approved shopping budget. Choose the original location or cancel and build a new basket.')
    return {'order_id':str(order_id),'delivery_fee_paise':fee,
            'merchandise_total_paise':order['total_paise'],
            'payable_paise':order['total_paise']+fee,'approved_budget_paise':budget,
            'basis':'Demo per-store tariff: 2000 paise + 500 paise/km straight-line, max 5 km'}

def confirm_quote(db, customer_id, order_id, payload):
    order = order_lock(db, order_id, customer_id)
    existing = one(db, 'SELECT * FROM public.commerce_deliveries WHERE order_id=:id', id=order_id)
    if existing:
        if (existing['address'],existing['latitude'],existing['longitude'],existing['fee_paise']) != (payload.address,payload.latitude,payload.longitude,payload.expected_fee_paise):
            raise CommerceError(409,'Delivery already confirmed with different details')
        if order['status']=='cancelled':
            raise CommerceError(409,'Order cancelled')
        return {'order_id':str(order_id),'status':existing['status'],'replayed':True}
    q = quote(db, customer_id, order_id, payload.latitude, payload.longitude)
    if q['delivery_fee_paise'] != payload.expected_fee_paise:
        raise CommerceError(409,'Delivery fee changed; review quote')
    run(db, """INSERT INTO public.commerce_deliveries(order_id,address,latitude,longitude,fee_paise,status)
        VALUES(:id,:address,:lat,:lon,:fee,'awaiting_assignment')""", id=order_id,
        address=payload.address,lat=payload.latitude,lon=payload.longitude,fee=q['delivery_fee_paise'])
    run(db, """INSERT INTO public.commerce_payments(order_id,amount_paise,status)
        VALUES(:id,:amount,'pending')""",id=order_id,amount=q['payable_paise'])
    for s in stores_for_order(db,order_id):
        run(db,'INSERT INTO public.commerce_pickups(order_id,store_id) VALUES(:id,:store)',id=order_id,store=s['id'])
        notify(db,s['owner_id'],order_id,'delivery_confirmed')
    notify(db,customer_id,order_id,'delivery_confirmed')
    return {**q,'status':'awaiting_assignment','replayed':False}

def update_rider(db, user_id, payload):
    run(db, """INSERT INTO public.commerce_riders(user_id,latitude,longitude,capacity_kg,available)
        VALUES(:id,:lat,:lon,:capacity,:available)
        ON CONFLICT(user_id) DO UPDATE SET latitude=excluded.latitude,longitude=excluded.longitude,
        capacity_kg=excluded.capacity_kg,available=excluded.available,updated_at=now()""",
        id=user_id,lat=payload.latitude,lon=payload.longitude,capacity=payload.capacity_kg,available=payload.available)
    return {'rider_id':str(user_id),'available':payload.available}

def assign(db, order_id, load_kg, max_route_minutes=None):
    order = order_lock(db, order_id)
    delivery = delivery_lock(db, order_id)
    if order['status']!='prepared' or delivery['status']!='awaiting_assignment':
        raise CommerceError(409,'All stores must be prepared and delivery awaiting assignment')
    stops = stores_for_order(db,order_id)
    if not 1 <= len(stops) <= 10:
        raise CommerceError(409,'Delivery supports one to ten pickup stores')
    eligible = rows(db, """SELECT r.*,(SELECT count(*) FROM public.delivery_assignment_history h
          WHERE h.rider_id=r.user_id AND h.assigned_at>=now()-interval '24 hours') AS recent_assignments
        FROM public.commerce_riders r JOIN public.users u ON u.id=r.user_id
        WHERE u.is_active AND u.role='delivery_partner' AND r.available AND r.capacity_kg>=:load
        AND r.updated_at>=now()-interval '30 minutes'
        AND NOT EXISTS(SELECT 1 FROM public.commerce_deliveries d WHERE d.rider_id=r.user_id
          AND d.status IN ('assigned','accepted','picking_up','picked_up','arrived'))
        AND NOT EXISTS(SELECT 1 FROM public.delivery_assignment_history h WHERE h.order_id=:order
          AND h.rider_id=r.user_id AND h.status IN ('declined','released'))
        ORDER BY ((r.latitude-:lat)*(r.latitude-:lat)+(r.longitude-:lon)*(r.longitude-:lon)),r.user_id
        LIMIT 30 FOR UPDATE OF r SKIP LOCKED""",load=load_kg,order=order_id,
        lat=stops[0]['latitude'],lon=stops[0]['longitude'])
    for _,_,_,r,route in rank_routes(eligible,stops,delivery,get_settings().OSRM_BASE_URL,max_route_minutes):
        busy=one(db,"""SELECT order_id FROM public.commerce_deliveries WHERE rider_id=:id
            AND status IN ('assigned','accepted','picking_up','picked_up','arrived') LIMIT 1""",id=r['user_id'])
        if busy:continue
        run(db,"""UPDATE public.commerce_deliveries SET rider_id=:rider,load_kg=:load,
            route=CAST(:route AS jsonb),status='assigned',updated_at=now() WHERE order_id=:id""",
            rider=r['user_id'],load=load_kg,route=json.dumps(route),id=order_id)
        run(db,"""INSERT INTO public.delivery_assignment_history(order_id,rider_id,status,route)
            VALUES(:id,:rider,'assigned',CAST(:route AS jsonb))""",id=order_id,rider=r['user_id'],route=json.dumps(route))
        notify(db,r['user_id'],order_id,'rider_assigned')
        notify(db,order['customer_id'],order_id,'rider_assigned')
        return {'order_id':str(order_id),'rider_id':str(r['user_id']),'status':'assigned','route':route}
    raise CommerceError(409,'No eligible available rider or feasible route')

def release_assignment(db,order_id,reason,actor_id=None):
    order=order_lock(db,order_id)
    delivery=delivery_lock(db,order_id)
    if order['status']!='prepared' or delivery['status'] not in ('assigned','accepted'):
        raise CommerceError(409,'Release only before physical pickup')
    if actor_id is not None and delivery['rider_id']!=actor_id:
        raise CommerceError(404,'Delivery not found')
    if one(db,'SELECT store_id FROM public.commerce_pickups WHERE order_id=:id AND collected_at IS NOT NULL LIMIT 1',id=order_id):
        raise CommerceError(409,'Physical pickup already recorded; incident handling required')
    batch_guard(db,delivery,'release')
    status='declined' if actor_id else 'released'
    # Backfill audit for a pre-0008 active assignment if necessary.
    existing=one(db,"SELECT id FROM public.delivery_assignment_history WHERE order_id=:id AND status IN ('assigned','accepted') FOR UPDATE",id=order_id)
    if existing:
        run(db,"UPDATE public.delivery_assignment_history SET status=:status,ended_at=now(),release_reason=:reason WHERE id=:id",id=existing['id'],status=status,reason=reason)
    else:
        run(db,"""INSERT INTO public.delivery_assignment_history(order_id,rider_id,status,route,ended_at,release_reason)
          VALUES(:id,:rider,:status,CAST(:route AS jsonb),now(),:reason)""",id=order_id,rider=delivery['rider_id'],
          status=status,route=json.dumps(delivery['route'] or {}),reason=reason)
    run(db,"UPDATE public.commerce_deliveries SET rider_id=NULL,route=NULL,load_kg=NULL,batch_id=NULL,status='awaiting_assignment',updated_at=now() WHERE order_id=:id",id=order_id)
    run(db,'UPDATE public.commerce_riders SET available=false WHERE user_id=:id',id=delivery['rider_id'])
    notify(db,order['customer_id'],order_id,'rider_reassignment_needed')
    notify(db,delivery['rider_id'],order_id,'assignment_released')
    return {'status':'awaiting_assignment'}

def report_incident(db,user,order_id,payload):
    order=order_lock(db,order_id)
    delivery=delivery_lock(db,order_id)
    if user.role!='admin' and (user.role!='delivery_partner' or delivery['rider_id']!=user.id):
        raise CommerceError(404,'Delivery not found')
    prior=one(db,'SELECT * FROM public.delivery_incidents WHERE id=:id',id=payload.incident_id)
    if prior:
        if prior['actor_id']==user.id and prior['order_id']==order_id and prior['reason']==payload.reason:
            return {'reported':True,'replayed':True}
        raise CommerceError(409,'Incident identifier already used')
    if delivery['status'] not in ('assigned','accepted','picking_up','picked_up','arrived'):
        raise CommerceError(409,'Delivery is not active')
    found=run(db,"""INSERT INTO public.delivery_incidents(id,order_id,actor_id,stage,reason)
        VALUES(:id,:order,:actor,:stage,:reason) ON CONFLICT(id) DO NOTHING RETURNING id""",
        id=payload.incident_id,order=order_id,actor=user.id,stage=delivery['status'],reason=payload.reason).scalar_one_or_none()
    if not found:raise CommerceError(409,'Incident identifier already used')
    for admin in rows(db,"SELECT id FROM public.users WHERE role='admin' AND is_active"):
        notify(db,admin['id'],order_id,'delivery_incident_reported')
    return {'reported':True,'replayed':False,'notice':'No custody, payment or stock change; administrator review required'}

def rider_action(db, rider_id, order_id, action, store_id=None, cash_paise=None):
    order=order_lock(db,order_id)
    delivery=delivery_lock(db,order_id)
    if delivery['rider_id']!=rider_id:
        raise CommerceError(404,'Delivery not found')
    state=delivery['status']
    if action=='accept':
        if state=='accepted': return {'status':state,'replayed':True}
        if state!='assigned' or order['status']!='prepared': raise CommerceError(409,'Cannot accept delivery')
        next_state='accepted'
        run(db,"UPDATE public.delivery_assignment_history SET status='accepted',accepted_at=now() WHERE order_id=:id AND status='assigned'",id=order_id)
    elif action=='decline':
        return release_assignment(db,order_id,'Rider declined before pickup',rider_id)
    elif action=='pickup':
        if state not in ('accepted','picking_up','picked_up') or order['status'] not in ('prepared','picking_up','picked_up'):
            raise CommerceError(409,'Cannot collect pickup')
        pickup=one(db,'SELECT * FROM public.commerce_pickups WHERE order_id=:id AND store_id=:store FOR UPDATE',id=order_id,store=store_id)
        if pickup is None: raise CommerceError(404,'Pickup not found')
        if pickup['collected_at']: return {'status':state,'replayed':True}
        batch_guard(db,delivery,'pickup')
        # Serialize with stock receipt/sale and other reservation mutations.
        rows(db,"""SELECT v.id FROM public.store_inventory v JOIN public.commerce_order_items i
          ON i.inventory_id=v.id WHERE i.order_id=:id AND i.store_id=:store
          ORDER BY v.id FOR UPDATE OF v""",id=order_id,store=store_id)
        rows(db,"""SELECT b.id FROM public.stock_batches b JOIN public.commerce_batch_reservations r ON r.batch_id=b.id
          JOIN public.commerce_order_items i ON i.id=r.order_item_id
          WHERE i.order_id=:id AND i.store_id=:store ORDER BY b.id FOR UPDATE OF b,r""",id=order_id,store=store_id)
        # Expired or depleted reserved stock must not be handed to a rider.
        bad=one(db,"""SELECT r.id FROM public.commerce_batch_reservations r
          JOIN public.commerce_order_items i ON i.id=r.order_item_id
          JOIN public.stock_batches b ON b.id=r.batch_id
          WHERE i.order_id=:id AND i.store_id=:store AND
          (r.status<>'reserved' OR b.status NOT IN ('active','expiring_soon')
           OR b.remaining_qty<r.quantity OR b.expiry_date < :today) LIMIT 1""",
          id=order_id,store=store_id,today=datetime.now(ZoneInfo('Asia/Kolkata')).date())
        if bad: raise CommerceError(409,'Reserved batch unavailable; contact merchant')
        run(db,'UPDATE public.commerce_pickups SET collected_at=now() WHERE order_id=:id AND store_id=:store',id=order_id,store=store_id)
        remaining=run(db,'SELECT count(*) FROM public.commerce_pickups WHERE order_id=:id AND collected_at IS NULL',id=order_id).scalar_one()
        next_state='picking_up' if remaining else 'picked_up'
        run(db,'UPDATE public.commerce_orders SET status=:status WHERE id=:id',status=next_state,id=order_id)
    elif action=='arrive':
        if state=='arrived':
            p=one(db,'SELECT amount_paise FROM public.commerce_payments WHERE order_id=:id',id=order_id)
            if cash_paise!=p['amount_paise']: raise CommerceError(409,'Cash amount differs')
            return {'status':state,'replayed':True}
        if state!='picked_up' or order['status']!='picked_up': raise CommerceError(409,'All pickups must be collected')
        batch_guard(db,delivery,'arrive')
        payment=one(db,'SELECT * FROM public.commerce_payments WHERE order_id=:id FOR UPDATE',id=order_id)
        if payment['status']!='pending' or payment['amount_paise']!=cash_paise:
            raise CommerceError(409,'COD amount must match confirmed total')
        run(db,"UPDATE public.commerce_payments SET status='cash_reported' WHERE order_id=:id",id=order_id)
        next_state='arrived'
        run(db,"UPDATE public.delivery_assignment_history SET status='arrived',arrived_at=now() WHERE order_id=:id AND status='accepted'",id=order_id)
    else:
        raise CommerceError(422,'Unsupported action')
    run(db,'UPDATE public.commerce_deliveries SET status=:status,updated_at=now() WHERE order_id=:id',status=next_state,id=order_id)
    notify(db,order['customer_id'],order_id,next_state)
    return {'order_id':str(order_id),'status':next_state,'replayed':False}

def cancel_returned_order(db, user, order_id, payload):
    """Verified complete physical return before customer receipt.
    Release sellable holds; write off explicitly segregated whole damaged parcels.
    Cash-reported orders require exact physical cash-return attestation.
    All collected goods must be physically returned; missing goods remain manual.
    """
    if user.role!='admin':
        raise CommerceError(403,'Administrator role required')
    order=order_lock(db,order_id)
    delivery=delivery_lock(db,order_id)
    import hashlib
    partial={x.reservation_id:x.quantity for x in payload.damaged_quantities}
    try: damaged=damage_scope(payload.returned_store_ids,payload.damaged_store_ids,payload.all_goods_sellable or bool(partial),payload.damaged_goods_segregated and not partial)
    except ValueError as exc:raise CommerceError(422,str(exc)) from exc
    evidence=[str(payload.incident_id),sorted(map(str,payload.returned_store_ids)),payload.reason]
    # Preserve compatibility with earlier unpaid cancellation replay hashes.
    if not payload.no_cash_collected:evidence.append(payload.refunded_cash_paise)
    if damaged:evidence.append(sorted(map(str,damaged)))
    if partial:evidence.append(sorted((str(k),str(v.quantize(Decimal('.001')))) for k,v in partial.items()))
    fingerprint=hashlib.sha256(json.dumps(evidence).encode()).hexdigest()
    stage='returned_cancelled' if payload.no_cash_collected else 'cash_return_cancelled'
    if damaged or partial:stage='damage_return_cancelled' if payload.no_cash_collected else 'damage_cash_cancelled'
    cash_note='no cash' if payload.no_cash_collected else 'cash return attested '+str(payload.refunded_cash_paise)+' paise'
    event_reason='Verified return; '+cash_note+('; damaged parcels written off' if damaged or partial else '')+'; '+fingerprint+': '+payload.reason
    prior=one(db,'SELECT * FROM public.delivery_incidents WHERE id=:id',id=payload.resolution_id)
    if prior:
        if (prior['order_id']==order_id and prior['actor_id']==user.id and
            prior['stage']==stage and prior['reason']==event_reason and order['status']=='cancelled'):
            return {'status':'cancelled','replayed':True}
        raise CommerceError(409,'Resolution identifier already used')
    payment=one(db,'SELECT * FROM public.commerce_payments WHERE order_id=:id FOR UPDATE',id=order_id)
    try: return_mode(order['status'],delivery['status'],payment,payload.no_cash_collected,payload.refunded_cash_paise)
    except ValueError as exc: raise CommerceError(409,str(exc)) from exc
    incident=one(db,"SELECT id FROM public.delivery_incidents WHERE id=:id AND order_id=:order AND stage IN ('picking_up','picked_up','arrived')",id=payload.incident_id,order=order_id)
    if not incident:
        raise CommerceError(409,'A post-pickup incident report is required')
    pickups=rows(db,'SELECT store_id,collected_at FROM public.commerce_pickups WHERE order_id=:id ORDER BY store_id FOR UPDATE',id=order_id)
    collected={p['store_id'] for p in pickups if p['collected_at'] is not None}
    if not collected or collected!=set(payload.returned_store_ids) or len(payload.returned_store_ids)!=len(collected):
        raise CommerceError(409,'Every collected store parcel must be verified returned')
    items=rows(db,'SELECT * FROM public.commerce_order_items WHERE order_id=:id ORDER BY inventory_id FOR UPDATE',id=order_id)
    if not items or any(i['status']!='prepared' for i in items):
        raise CommerceError(409,'Unexpected item state')
    today=datetime.now(ZoneInfo('Asia/Kolkata')).date()
    matched=set()
    for item in items:
        inv=one(db,'SELECT * FROM public.store_inventory WHERE id=:id FOR UPDATE',id=item['inventory_id'])
        if not inv or inv['reserved_qty']<item['quantity'] or inv['available_qty']<item['quantity']:
            raise CommerceError(409,'Inventory reconciliation required')
        batches=rows(db,"""SELECT r.id,r.quantity,b.id AS batch_id,b.store_inventory_id,b.remaining_qty,b.status,b.expiry_date,
          COALESCE((SELECT sum(o.quantity) FROM public.commerce_batch_reservations o WHERE o.batch_id=b.id AND o.id<>r.id AND o.status='reserved'),0) AS other_held
          FROM public.commerce_batch_reservations r JOIN public.stock_batches b ON b.id=r.batch_id
          WHERE r.order_item_id=:id AND r.status='reserved' ORDER BY b.id FOR UPDATE OF b,r""",id=item['id'])
        if sum((b['quantity'] for b in batches),Decimal(0))!=item['quantity']:
            raise CommerceError(409,'Batch reconciliation required')
        written=Decimal(0)
        for b in batches:
            if b['id'] in partial:
                if item['store_id'] not in collected:raise CommerceError(409,'Damage is not from a collected parcel')
                matched.add(b['id'])
            try:
                d=damage_quantity(partial.get(b['id'],0),b['quantity'],item['unit_type'],whole=item['store_id'] in damaged)
                split_return(inv['available_qty'],inv['reserved_qty'],b['quantity'],d,b['remaining_qty'],b['other_held'])
            except ValueError as exc:raise CommerceError(409,str(exc)) from exc
            all_damaged=d==b['quantity']
            if (b['store_inventory_id']!=item['inventory_id']
                or b['status'] not in (('active','expiring_soon','expired') if all_damaged else ('active','expiring_soon'))
                or (not all_damaged and b['expiry_date'] and b['expiry_date']<today)):
                raise CommerceError(409,'Batch reconciliation required; sellable remainder must not be expired')
            if d:
                run(db,"""UPDATE public.stock_batches SET remaining_qty=remaining_qty-:qty,
                  status=CASE WHEN remaining_qty=:qty THEN 'depleted' ELSE status END WHERE id=:id""",qty=d,id=b['batch_id'])
            run(db,"""UPDATE public.commerce_batch_reservations SET status=:status,written_off_qty=:damage
              WHERE id=:id AND status='reserved'""",status='consumed' if all_damaged else 'released',damage=d,id=b['id'])
            written+=d
        run(db,"""UPDATE public.store_inventory SET available_qty=available_qty-:damage,reserved_qty=reserved_qty-:qty,
          version=version+1,updated_at_utc=now() WHERE id=:id""",damage=written,qty=item['quantity'],id=item['inventory_id'])
        if written:
            run(db,"""INSERT INTO public.commerce_inventory_events(inventory_id,order_item_id,event,quantity_delta)
              VALUES(:inv,:item,'ORDER_RETURN_WRITEOFF',:delta)""",inv=item['inventory_id'],item=item['id'],delta=-written)
    if matched!=set(partial):raise CommerceError(409,'Damage references an unrelated or inactive reservation')
    found=run(db,"""INSERT INTO public.delivery_incidents(id,order_id,actor_id,stage,reason)
      VALUES(:id,:order,:actor,:stage,:reason) ON CONFLICT(id) DO NOTHING RETURNING id""",
      id=payload.resolution_id,order=order_id,actor=user.id,stage=stage,reason=event_reason).scalar_one_or_none()
    if not found:raise CommerceError(409,'Resolution identifier already used')
    run(db,"UPDATE public.commerce_order_items SET status='cancelled' WHERE order_id=:id",id=order_id)
    run(db,"UPDATE public.commerce_orders SET status='cancelled' WHERE id=:id",id=order_id)
    run(db,"UPDATE public.commerce_deliveries SET status='cancelled',updated_at=now() WHERE order_id=:id",id=order_id)
    run(db,"UPDATE public.commerce_payments SET status='cancelled' WHERE order_id=:id",id=order_id)
    run(db,"UPDATE public.delivery_assignment_history SET status='cancelled',ended_at=now(),release_reason=:reason WHERE order_id=:id AND status IN ('accepted','arrived')",id=order_id,reason=event_reason)
    run(db,"UPDATE public.commerce_riders SET available=false WHERE user_id=:id",id=delivery['rider_id'])
    notify(db,order['customer_id'],order_id,stage)
    notify(db,delivery['rider_id'],order_id,stage)
    for s in stores_for_order(db,order_id):notify(db,s['owner_id'],order_id,stage)
    return {'status':'cancelled','replayed':False}


def record_refund(db,user,order_id,payload,*,full_only=False):
    """Serialize refund attestations on the locked order/payment; no money movement."""
    if user.role!='admin':raise CommerceError(403,'Administrator role required')
    order=order_lock(db,order_id)
    delivery=delivery_lock(db,order_id)
    payment=one(db,'SELECT * FROM public.commerce_payments WHERE order_id=:id FOR UPDATE',id=order_id)
    total=int(run(db,'SELECT COALESCE(sum(amount_paise),0) FROM public.commerce_refunds WHERE order_id=:id',id=order_id).scalar_one())
    prior=one(db,'SELECT * FROM public.commerce_refunds WHERE resolution_id=:resolution',resolution=payload.resolution_id)
    if prior:
        if (payment and prior['order_id']==order_id and prior['actor_id']==user.id
            and prior['reason']==payload.reason and prior['amount_paise']==payload.refunded_cash_paise
            and (not full_only or prior['amount_paise']==payment['amount_paise'])
            and payment['status'] in ('partially_refunded','refunded')):
            return {'status':payment['status'],'amount_paise':prior['amount_paise'],'refunded_total_paise':total,
                'remaining_paise':payment['amount_paise']-total,'replayed':True,'restocked':False}
        raise CommerceError(409,'Resolution identifier already used')
    try:
        result=refund_balance(order['status'],delivery['status'],payment,total,payload.refunded_cash_paise,
            payload.cash_already_returned,full_only=full_only)
    except ValueError as exc:raise CommerceError(409,str(exc)) from exc
    found=run(db,"""INSERT INTO public.commerce_refunds(order_id,resolution_id,actor_id,amount_paise,reason)
      VALUES(:order,:resolution,:actor,:amount,:reason) ON CONFLICT DO NOTHING RETURNING order_id""",
      order=order_id,resolution=payload.resolution_id,actor=user.id,amount=result['amount_paise'],reason=payload.reason).scalar_one_or_none()
    if not found:raise CommerceError(409,'Refund resolution identifier already used')
    run(db,"UPDATE public.commerce_payments SET status=:status WHERE order_id=:id",id=order_id,status=result['status'])
    event='cod_refund_recorded' if result['status']=='refunded' else 'cod_partial_refund_recorded'
    notify(db,order['customer_id'],order_id,event)
    for s in stores_for_order(db,order_id):notify(db,s['owner_id'],order_id,event)
    return {**result,'replayed':False,'restocked':False}


def record_full_refund(db,user,order_id,payload):
    return record_refund(db,user,order_id,payload,full_only=True)


def split_revenue(total, quantities):
    """Allocate exact integer paise across FEFO batches using cumulative floor."""
    if not quantities or any(q<=0 for q in quantities) or total<0:
        raise ValueError('Invalid allocation')
    quantity=sum(quantities); cumulative=Decimal(0); previous=0; result=[]
    for q in quantities:
        cumulative+=q
        allocated=int(Decimal(total)*cumulative/quantity)
        result.append(allocated-previous); previous=allocated
    return result

def complete(db, customer_id, order_id):
    order=order_lock(db,order_id,customer_id)
    delivery=delivery_lock(db,order_id)
    if order['status']=='delivered' and delivery['status']=='delivered':
        payment=one(db,'SELECT status FROM public.commerce_payments WHERE order_id=:id',id=order_id)
        return {'order_id':str(order_id),'status':'delivered','payment_status':payment['status'],'replayed':True}
    if order['status']!='picked_up' or delivery['status']!='arrived':
        raise CommerceError(409,'Rider must report arrival and COD collection before customer confirmation')
    payment=one(db,'SELECT * FROM public.commerce_payments WHERE order_id=:id FOR UPDATE',id=order_id)
    if payment['status']!='cash_reported': raise CommerceError(409,'COD not reported')
    items=rows(db,"SELECT * FROM public.commerce_order_items WHERE order_id=:id ORDER BY inventory_id FOR UPDATE",id=order_id)
    today=datetime.now(ZoneInfo('Asia/Kolkata')).date()
    if not items or any(i['status']!='prepared' for i in items):
        raise CommerceError(409,'Order items not prepared')
    for i in items:
        inv=one(db,'SELECT * FROM public.store_inventory WHERE id=:id FOR UPDATE',id=i['inventory_id'])
        if not inv or inv['reserved_qty']<i['quantity'] or inv['available_qty']<i['quantity']:
            raise CommerceError(409,'Inventory reservation conflict')
        batches=rows(db,"""SELECT r.id AS reservation_id,r.quantity,b.id AS batch_id,b.remaining_qty,
          b.cost_price_paise,b.status,b.expiry_date,b.store_inventory_id
          FROM public.commerce_batch_reservations r JOIN public.stock_batches b ON b.id=r.batch_id
          WHERE r.order_item_id=:id AND r.status='reserved' ORDER BY b.id FOR UPDATE OF b,r""",id=i['id'])
        if sum((b['quantity'] for b in batches),Decimal(0))!=i['quantity']:
            raise CommerceError(409,'Batch reservation conflict')
        revenue=split_revenue(i['total_paise'],[b['quantity'] for b in batches])
        for b,amount in zip(batches,revenue):
            if (b['store_inventory_id']!=i['inventory_id'] or b['remaining_qty']<b['quantity']
                or b['status'] not in ('active','expiring_soon') or (b['expiry_date'] and b['expiry_date']<today)
                or amount>2147483647):
                raise CommerceError(409,'Batch unavailable or sale exceeds supported amount; manual resolution required')
            run(db,"""UPDATE public.stock_batches SET remaining_qty=remaining_qty-:qty,
                status=CASE WHEN remaining_qty=:qty THEN 'depleted' ELSE status END WHERE id=:id""",
                qty=b['quantity'],id=b['batch_id'])
            run(db,"UPDATE public.commerce_batch_reservations SET status='consumed' WHERE id=:id",id=b['reservation_id'])
            run(db,"""INSERT INTO public.sales(store_id,product_id,batch_id,customer_id,sold_at_utc,
                quantity,unit_type,unit_selling_price_paise,unit_cost_paise,total_revenue_paise,is_synthetic)
                SELECT :store,:product,:batch,:customer,now(),:qty,:unit,:price,:cost,:amount,
                (s.is_synthetic OR u.is_synthetic) FROM public.stores s,public.users u
                WHERE s.id=:store AND u.id=:customer""",
                store=i['store_id'],product=i['product_id'],batch=b['batch_id'],customer=customer_id,
                qty=b['quantity'],unit=i['unit_type'],price=i['unit_price_paise'],cost=b['cost_price_paise'],amount=amount)
        run(db,"""UPDATE public.store_inventory SET available_qty=available_qty-:qty,
            reserved_qty=reserved_qty-:qty,version=version+1,updated_at_utc=now() WHERE id=:id""",
            qty=i['quantity'],id=i['inventory_id'])
        run(db,"""INSERT INTO public.commerce_inventory_events(inventory_id,order_item_id,event,quantity_delta)
            VALUES(:inv,:item,'ORDER_FULFILLED',:delta)""",inv=i['inventory_id'],item=i['id'],delta=-i['quantity'])
    run(db,"UPDATE public.commerce_order_items SET status='delivered' WHERE order_id=:id",id=order_id)
    run(db,"UPDATE public.commerce_orders SET status='delivered' WHERE id=:id",id=order_id)
    run(db,"UPDATE public.commerce_deliveries SET status='delivered',updated_at=now() WHERE order_id=:id",id=order_id)
    run(db,"UPDATE public.commerce_payments SET status='collected',collected_at=now() WHERE order_id=:id",id=order_id)
    run(db,"UPDATE public.delivery_assignment_history SET status='delivered',ended_at=now() WHERE order_id=:id AND status='arrived'",id=order_id)
    notify(db,customer_id,order_id,'delivered')
    notify(db,delivery['rider_id'],order_id,'delivered')
    for s in stores_for_order(db,order_id): notify(db,s['owner_id'],order_id,'delivered')
    return {'order_id':str(order_id),'status':'delivered','payment_status':'collected','replayed':False}
