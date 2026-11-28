"""Scheduled recommendations and alerts. No automatic price or stock mutations."""
import json
from decimal import Decimal,ROUND_CEILING
from datetime import datetime,timedelta,timezone
from types import SimpleNamespace
from zoneinfo import ZoneInfo
from sqlalchemy import text
from app.modules.pricing.merchant_live import recommend
from app.modules.commerce.service import CommerceError,expire_stale

def run(db,sql,**params):return db.execute(text(sql),params)
def dump(value):return json.dumps(value,default=str,ensure_ascii=False)

def alert(db,kind,severity,detail,day,*,store=None,inventory=None,order=None):
    subject=inventory or order
    key=f'{kind}:{subject}:{day.isoformat()}'
    return run(db,"""INSERT INTO public.proactive_alerts(store_id,inventory_id,order_id,kind,severity,dedupe_key,detail)
       VALUES(:store,:inv,:order,:kind,:severity,:key,CAST(:detail AS jsonb))
       ON CONFLICT(dedupe_key) DO UPDATE SET detail=excluded.detail,severity=excluded.severity
       WHERE public.proactive_alerts.acknowledged_at IS NULL RETURNING id""",store=store,inv=inventory,order=order,
       kind=kind,severity=severity,key=key,detail=dump(detail)).scalar_one_or_none()

def stock_flags(inv,batches):
    flags=[]
    free=Decimal(inv['available_qty'])-Decimal(inv['reserved_qty'])
    sellable=min(free,Decimal(batches['sellable']))
    if sellable<=0 or sellable<Decimal(inv['reorder_point_qty']):
        flags.append(('low_stock','warning',{'sellable':str(max(Decimal(0),sellable)),
            'reorder_point':str(inv['reorder_point_qty']),'unit':inv['unit_type']}))
    if Decimal(batches['expired'])>0:
        flags.append(('expired_stock','critical',{'quantity':str(batches['expired']),'unit':inv['unit_type'],
            'advice':'Isolate expired stock; verify physical quantities. Do not sell.'}))
    if Decimal(batches['expiring'])>0:
        flags.append(('expiry_risk','warning',{'quantity':str(batches['expiring']),'unit':inv['unit_type'],
            'advice':'Prioritize FEFO and review constrained clearance recommendations before expiry.'}))
    if (Decimal(inv['available_qty'])!=Decimal(batches['total']) or
        Decimal(inv['reserved_qty'])!=Decimal(batches['reserved']) or batches['overreserved']):
        flags.append(('inventory_discrepancy','critical',{'on_hand':str(inv['available_qty']),
            'batch_total':str(batches['total']),'reserved':str(inv['reserved_qty']),
            'batch_reserved':str(batches['reserved']),'advice':'Audit inventory and reservations; no automatic correction.'}))
    return flags

BATCH_SQL="""WITH batch AS (
  SELECT b.remaining_qty,b.expiry_date,b.status,COALESCE((SELECT sum(r.quantity)
    FROM public.commerce_batch_reservations r WHERE r.batch_id=b.id AND r.status='reserved'),0) AS held
  FROM public.stock_batches b WHERE b.store_inventory_id=:id)
  SELECT COALESCE(sum(remaining_qty),0) AS total,COALESCE(sum(held),0) AS reserved,
    COALESCE(sum(GREATEST(remaining_qty-held,0)) FILTER (WHERE status IN ('active','expiring_soon')
      AND (expiry_date IS NULL OR expiry_date>=:today)),0) AS sellable,
    COALESCE(sum(remaining_qty) FILTER (WHERE expiry_date<:today OR status='expired'),0) AS expired,
    COALESCE(sum(remaining_qty) FILTER (WHERE expiry_date BETWEEN :today AND :soon
      AND status IN ('active','expiring_soon')),0) AS expiring,
    COALESCE(bool_or(held>remaining_qty),false) AS overreserved FROM batch"""

def analyze_one(db,inv):
    today=datetime.now(ZoneInfo('Asia/Kolkata')).date()
    batches=run(db,BATCH_SQL,id=inv['id'],today=today,soon=today+timedelta(days=7)).mappings().one()
    flags=stock_flags(inv,batches)
    for kind,severity,detail in flags:
        alert(db,kind,severity,detail,today,store=inv['store_id'],inventory=inv['id'])
    if any(kind=='inventory_discrepancy' for kind,_,_ in flags):
        return 'partial',{'flags':[x[0] for x in flags],'analysis':'blocked by discrepancy'}
    # Do not generate repeated daily price proposals or duplicate active proposals.
    pending=run(db,"""SELECT p.id,p.current_price_paise,p.recommended_price_paise FROM public.pricing_recommendations p
      JOIN public.agent_runs a ON a.id=p.agent_run_id
      WHERE p.store_id=:store AND p.product_id=:product AND p.status='pending'
      AND a.input_payload->>'inventory_version'=:version
      AND (p.created_at_utc AT TIME ZONE 'Asia/Kolkata')::date=:today
      ORDER BY p.created_at_utc DESC LIMIT 1""",store=inv['store_id'],product=inv['product_id'],
      version=str(inv['version']),today=today).mappings().one_or_none()
    if pending:
        alert(db,'pricing_review','info',{'recommendation_id':str(pending['id']),'current_price_paise':pending['current_price_paise'],'proposed_price_paise':pending['recommended_price_paise'],'inventory_version':inv['version'],
            'advice':'Review existing proposal; current rules and stock must be revalidated on approval.'},
            today,store=inv['store_id'],inventory=inv['id'])
        return 'checked',{'flags':[x[0] for x in flags],'analysis':'existing pending proposal'}
    # Any recommendation, including a rejected one, suppresses further automatic generation today.
    already=run(db,"""SELECT EXISTS(SELECT 1 FROM public.pricing_recommendations WHERE store_id=:store
      AND product_id=:product AND (created_at_utc AT TIME ZONE 'Asia/Kolkata')::date=:today)""",
      store=inv['store_id'],product=inv['product_id'],today=today).scalar_one()
    if already:return 'checked',{'flags':[x[0] for x in flags],'analysis':'daily proposal already generated'}
    try:
        with db.begin_nested():
            # The store owner is resolved from database, never supplied by a caller.
            result=recommend(db,SimpleNamespace(id=inv['owner_id'],role='owner'),inv['id'])
    except CommerceError as e:
        if e.code not in (409,422):raise
        return 'partial',{'flags':[x[0] for x in flags],'analysis':'insufficient or inconsistent sales inputs'}
    inventory=result['inventory']
    if Decimal(inventory['order_quantity'])>0:
        alert(db,'replenishment_review','warning',{'quantity':inventory['order_quantity'],
            'unit':inv['unit_type'],'reorder_point':inventory['reorder_point'],'agent_run_id':result['agent_run_id'],
            'advice':'Review supplier pack size and physical stock before ordering. No supplier order placed.'},
            today,store=inv['store_id'],inventory=inv['id'])
    if result['recommendation_id']:
        alert(db,'pricing_review','info',{'recommendation_id':result['recommendation_id'],
            'inventory_version':result['inventory_version'],'current_price_paise':inv['selling_price_paise'],'proposed_price_paise':result['rounded_price_paise'],
            'advice':'Price proposal only; explicit merchant approval and revalidation required.'},
            today,store=inv['store_id'],inventory=inv['id'])
    return 'checked',{'flags':[x[0] for x in flags],'analysis':'forecast and constrained pricing generated',
        'agent_run_id':result['agent_run_id']}

def check_next(db):
    # Fair queue: new listings first, then earliest due. Lock same inventory row as checkout.
    inv=run(db,"""SELECT i.*,s.owner_id FROM public.store_inventory i JOIN public.stores s ON s.id=i.store_id
      JOIN public.users u ON u.id=s.owner_id LEFT JOIN public.proactive_inventory_checks c ON c.inventory_id=i.id
      WHERE s.is_verified AND u.is_active AND u.role='owner'
      AND (c.next_check_at IS NULL OR c.next_check_at<=now())
      ORDER BY c.next_check_at NULLS FIRST,i.id LIMIT 1 FOR UPDATE OF i SKIP LOCKED""").mappings().one_or_none()
    if inv is None:return None
    try:
        with db.begin_nested():
            outcome,detail=analyze_one(db,inv)
    except Exception:
        # No raw exception text or secrets stored; retry later, not in a tight loop.
        outcome,detail='failed',{'analysis':'check failed; inspect local service diagnostics'}
    hours=1 if outcome=='failed' else 6
    run(db,"""INSERT INTO public.proactive_inventory_checks(inventory_id,checked_at,next_check_at,outcome,detail)
      VALUES(:id,now(),now()+make_interval(hours=>:hours),:outcome,CAST(:detail AS jsonb))
      ON CONFLICT(inventory_id) DO UPDATE SET checked_at=excluded.checked_at,
      next_check_at=excluded.next_check_at,outcome=excluded.outcome,detail=excluded.detail""",
      id=inv['id'],hours=hours,outcome=outcome,detail=dump(detail))
    return outcome

def cleanup_sessions(db,limit=100):
    # Includes clarification-only sessions without snapshots; keep audit and completed order links.
    return run(db,"""WITH due AS (SELECT id FROM public.shopping_agent_sessions WHERE expires_at<=now()
      AND (request_snapshot IS NOT NULL OR proposal_snapshot IS NOT NULL
        OR status IN ('customer_approval_required','clarification','unavailable'))
      ORDER BY expires_at,id LIMIT :limit FOR UPDATE SKIP LOCKED)
      UPDATE public.shopping_agent_sessions s SET request_snapshot=NULL,proposal_snapshot=NULL,
      status=CASE WHEN s.status IN ('customer_approval_required','clarification','unavailable') THEN 'expired' ELSE s.status END,
      updated_at=now() FROM due WHERE s.id=due.id""",limit=limit).rowcount

def delivery_alerts(db,limit=100):
    # Escalate only; an unrecorded physical pickup is possible. No automatic custody release.
    today=datetime.now(ZoneInfo('Asia/Kolkata')).date()
    rows=run(db,"""SELECT d.order_id,d.status,d.updated_at FROM public.commerce_deliveries d
      JOIN public.commerce_orders o ON o.id=d.order_id WHERE
      (o.status='prepared' AND d.status='awaiting_assignment' AND d.updated_at<now()-interval '10 minutes')
      OR (d.status='assigned' AND d.updated_at<now()-interval '10 minutes')
      OR (d.status='accepted' AND d.updated_at<now()-interval '30 minutes')
      OR (d.status IN ('picking_up','picked_up','arrived') AND d.updated_at<now()-interval '60 minutes')
      ORDER BY EXISTS(SELECT 1 FROM public.proactive_alerts a WHERE a.dedupe_key=(CASE WHEN d.status IN ('awaiting_assignment','assigned','accepted') THEN 'dispatch_review:' ELSE 'custody_review:' END)||d.order_id::text||':'||CAST(:today AS text)),d.updated_at,d.order_id LIMIT :limit""",limit=limit,today=today.isoformat()).mappings().all()
    for d in rows:
        pre=d['status'] in ('awaiting_assignment','assigned','accepted')
        alert(db,'dispatch_review' if pre else 'custody_review','warning' if pre else 'critical',
            {'stage':d['status'],'last_update':d['updated_at'],
             'advice':'Confirm physical custody before using admin release or dispatch.' if pre else 'Investigate delivery incident; preserve stock, payment and custody.'},
            today,order=d['order_id'])
    # Partly prepared reservations cannot safely auto-expire.
    partial=run(db,"""SELECT o.id FROM public.commerce_orders o WHERE o.expires_at<=now()
      AND o.status='reserved' AND EXISTS(SELECT 1 FROM public.commerce_order_items i
      WHERE i.order_id=o.id AND i.status='prepared') ORDER BY EXISTS(SELECT 1 FROM public.proactive_alerts a WHERE a.dedupe_key='partial_reservation_review:'||o.id::text||':'||CAST(:today AS text)),o.expires_at LIMIT :limit""",limit=limit,today=today.isoformat()).scalars().all()
    for oid in partial:alert(db,'partial_reservation_review','warning',{'advice':'Partly prepared reservation expired; verify merchant custody before cancellation.'},today,order=oid)
    return len(rows)+len(partial)

def tick(limit=25):
    from app.database.session import SessionLocal
    start=datetime.now(timezone.utc)
    counts={'checked':0,'partial':0,'failed':0,'sessions_cleaned':0,'reservations_expired':0,'delivery_candidates':0}
    for _ in range(limit):
        with SessionLocal.begin() as db:
            status=check_next(db)
        if status is None:break
        counts[status]+=1
    # One order per transaction to bound locks and rollback scope.
    for _ in range(25):
        with SessionLocal.begin() as db:n=expire_stale(db,limit=1)
        counts['reservations_expired']+=n
        if not n:break
    with SessionLocal.begin() as db:
        counts['sessions_cleaned']=cleanup_sessions(db)
        counts['delivery_candidates']=delivery_alerts(db)
        run(db,"""INSERT INTO public.proactive_worker_runs(started_at,status,counts)
           VALUES(:start,:status,CAST(:counts AS jsonb))""",start=start,
           status='partial' if counts['failed'] or counts['partial'] else 'completed',counts=dump(counts))
    return counts
