"""Owner-scoped live merchant intelligence and explicit pricing approval.

Recommendations use actual observed sales and deterministic rules, not learned
elasticity. Version and current policy are revalidated inside the write transaction.
"""
import json
import uuid
from datetime import datetime,timedelta,timezone
from decimal import Decimal,ROUND_CEILING
from statistics import pstdev,median
from app.modules.shopping.snapshot import distance_km
from time import monotonic
from zoneinfo import ZoneInfo
from sqlalchemy import text
from app.agents.merchant_workflow import MerchantSnapshot,analyze
from app.modules.commerce.service import CommerceError
from app.modules.forecasting.history import observed_history
from .rounding import rounded_price
from app.modules.inventory.ledger import verified_free

def row(db,sql,**params):
    return db.execute(text(sql),params).mappings().one_or_none()

def run(db,sql,**params):
    return db.execute(text(sql),params)

def authorized_inventory(db,user,inventory_id,lock=False):
    inv=row(db,"""SELECT i.*,s.owner_id,su.lead_time_days FROM public.store_inventory i
       JOIN public.stores s ON s.id=i.store_id LEFT JOIN public.suppliers su ON su.id=i.supplier_id
       WHERE i.id=:id AND (:admin OR s.owner_id=:owner)"""+(' FOR UPDATE OF i' if lock else ''),
       id=inventory_id,admin=user.role=='admin',owner=user.id)
    if user.role not in ('owner','admin') or inv is None: raise CommerceError(404,'Inventory not found')
    return inv

def competitor_signal(db,inv):
    # Latest verified observation per other verified nearby store.
    # Keep synthetic and real data separate; require two distinct competitors.
    candidates=run(db,"""SELECT DISTINCT ON (c.competitor_store_id)
      c.selling_price_paise, other.latitude,other.longitude, own.latitude AS own_lat,own.longitude AS own_lon
      FROM public.competitor_prices c JOIN public.stores other ON other.id=c.competitor_store_id
      JOIN public.stores own ON own.id=:store
      WHERE c.product_id=:product AND other.id<>own.id AND c.is_verified AND other.is_verified
      AND c.is_synthetic=own.is_synthetic AND other.is_synthetic=own.is_synthetic
      AND c.observed_at_utc BETWEEN now()-interval '7 days' AND now()
      ORDER BY c.competitor_store_id,c.observed_at_utc DESC,c.id DESC LIMIT 501""",
      store=inv['store_id'],product=inv['product_id']).mappings().all()
    if len(candidates)>500:return None,0
    prices=[c['selling_price_paise'] for c in candidates
      if distance_km(c['own_lat'],c['own_lon'],c['latitude'],c['longitude'])<=5]
    return (int(median(prices)) if len(prices)>=2 else None),len(prices)

def snapshot(db,inv):
    end=datetime.now(timezone.utc).date()
    start=end-timedelta(days=90)
    sales=run(db,"""SELECT (sold_at_utc AT TIME ZONE 'UTC')::date AS day,unit_type,sum(quantity) AS qty
       FROM public.sales WHERE store_id=:store AND product_id=:product
       AND sold_at_utc>=CAST(:start AS date)::timestamp AT TIME ZONE 'UTC'
       AND sold_at_utc<CAST(:end AS date)::timestamp AT TIME ZONE 'UTC'
       GROUP BY 1,2""",store=inv['store_id'],product=inv['product_id'],start=start,end=end).mappings().all()
    if not sales: raise CommerceError(422,'Insufficient recorded sales history')
    daily=[0.0]*90
    for s in sales:
        if s['unit_type']!=inv['unit_type']: raise CommerceError(409,'Sales units conflict with inventory')
        daily[(s['day']-start).days]+=float(s['qty'])
    try: daily=observed_history(daily)
    except ValueError as exc: raise CommerceError(422,'Insufficient or invalid observed sales history') from exc
    today=datetime.now(ZoneInfo('Asia/Kolkata')).date()
    expiry=run(db,"""SELECT min(expiry_date) FROM public.stock_batches WHERE store_inventory_id=:id
       AND remaining_qty>0 AND status IN ('active','expiring_soon') AND expiry_date>=:today""",
       id=inv['id'],today=today).scalar_one()
    last=inv['last_price_changed_at_utc']
    changed=bool(last and last.astimezone(ZoneInfo('Asia/Kolkata')).date()==today)
    # Existing graph supports a 30-day lead horizon; do not silently truncate longer supplier leads.
    lead=inv['lead_time_days'] or 7
    if lead>30: raise CommerceError(422,'Supplier lead time exceeds supported 30-day horizon')
    # Reconcile all recorded quantities under the inventory lock before
    # generating or applying a recommendation. Never clamp away discrepancies.
    totals=run(db,"""WITH batch AS (
      SELECT b.*,COALESCE((SELECT sum(r.quantity) FROM public.commerce_batch_reservations r
        WHERE r.batch_id=b.id AND r.status='reserved'),0) AS held
      FROM public.stock_batches b WHERE b.store_inventory_id=:id)
      SELECT COALESCE(sum(remaining_qty),0) AS total,COALESCE(sum(held),0) AS reserved,
      COALESCE(sum(remaining_qty-held) FILTER (WHERE status IN ('active','expiring_soon')
        AND (expiry_date IS NULL OR expiry_date>=:today)),0) AS sellable,
      COALESCE(bool_or(held>remaining_qty OR held<0 OR remaining_qty<0),false) AS overreserved,
      COALESCE(bool_or(store_id<>:store OR product_id<>:product),false) AS mismatched
      FROM batch""",id=inv['id'],today=today,store=inv['store_id'],product=inv['product_id']).mappings().one()
    try: free=verified_free(inv,totals)
    except ValueError as exc: raise CommerceError(409,'Inventory ledger requires reconciliation before analysis or price approval') from exc
    competitive,_=competitor_signal(db,inv)
    return MerchantSnapshot(product_id=str(inv['product_id']),sales=daily,on_hand=free+inv['reserved_qty'],
       reserved=inv['reserved_qty'],incoming=inv['incoming_qty'],lead_days=lead,
       daily_error_std=Decimal(str(pstdev(v for v in daily if v is not None))),pack_size=inv['supplier_pack_size'],
       cost_paise=inv['cost_price_paise'],current_paise=inv['selling_price_paise'],mrp_paise=inv['mrp_paise'],
       min_margin_bps=inv['min_margin_bps'],days_to_expiry=(expiry-today).days if expiry else None,
       price_already_changed_today=changed,nearby_median_price_paise=competitive)

def recommend(db,user,inventory_id):
    start=monotonic()
    inv=authorized_inventory(db,user,inventory_id,True)
    s=snapshot(db,inv); result=analyze(s)
    proposal=result['pricing']; price=rounded_price(inv,proposal)
    rid=uuid.uuid4()
    payload={'inventory_id':str(inventory_id),'inventory_version':inv['version']}
    report={'trace':result['trace'],'inventory':result['inventory'],'pricing':proposal,
            'rounded_price_paise':price,'nearby_median_price_paise':s.nearby_median_price_paise,'limitations':['Observed sales; pre-first-sale days unknown, later absent sales treated as zero observed sales; stockouts unknown.',
            'Demand standard deviation is a safety-stock proxy, not validated forecast error.',
            'Default supplier lead time is seven days when missing.','Rule-based proposal; no learned price response. Competitor signal requires two verified exact-SKU stores within 5 km and observations from the last seven days.']}
    run(db,"""INSERT INTO public.agent_runs(id,agent_type,store_id,model_name,model_version,status,
       input_payload,output_payload,latency_ms,completed_at_utc)
       VALUES(:id,'smart_pricing',:store,:model,'live-v2','completed',
       CAST(:input AS jsonb),CAST(:output AS jsonb),:latency,now())""",
       id=rid,store=inv['store_id'],model=result['inventory']['forecast_model']+' + constrained pricing',input=json.dumps(payload),output=json.dumps(report),
       latency=min(2147483647,round((monotonic()-start)*1000)))
    recommendation=None
    if price is not None:
        recommendation=uuid.uuid4()
        margin=(price-inv['cost_price_paise'])*10000//price
        run(db,"""INSERT INTO public.pricing_recommendations(id,store_id,product_id,current_price_paise,
          mrp_paise,cost_price_paise,recommended_price_paise,expected_margin_bps,explanation,agent_run_id,nearby_median_price_paise)
          VALUES(:id,:store,:product,:current,:mrp,:cost,:price,:margin,:explanation,:agent,:nearby)""",
          id=recommendation,store=inv['store_id'],product=inv['product_id'],current=inv['selling_price_paise'],
          mrp=inv['mrp_paise'],cost=inv['cost_price_paise'],price=price,margin=margin,
          explanation='; '.join(proposal['explanation'])+'; direction-preserving constrained price rounding (whole rupees when feasible).',agent=rid,nearby=s.nearby_median_price_paise)
    return {**report,'forecast':result['forecast'],'agent_run_id':str(rid),'inventory_version':inv['version'],
      'recommendation_id':str(recommendation) if recommendation else None,'approval_required':price is not None}

def decide(db,user,inventory_id,payload):
    inv=authorized_inventory(db,user,inventory_id,True)
    rec=row(db,"""SELECT p.*,a.input_payload FROM public.pricing_recommendations p
      JOIN public.agent_runs a ON a.id=p.agent_run_id
      WHERE p.id=:id AND p.store_id=:store AND p.product_id=:product FOR UPDATE OF p""",
      id=payload.recommendation_id,store=inv['store_id'],product=inv['product_id'])
    if not rec or rec['input_payload'].get('inventory_id')!=str(inventory_id): raise CommerceError(404,'Recommendation not found')
    desired='accepted' if payload.decision=='approve' else 'rejected'
    if rec['status']==desired: return {'status':desired,'price_paise':rec['owner_final_price_paise'],'replayed':True}
    if rec['status']!='pending': raise CommerceError(409,'Recommendation already decided')
    if payload.decision=='approve':
        if rec['created_at_utc'] < datetime.now(timezone.utc)-timedelta(hours=24):
            raise CommerceError(409,'Recommendation expired; regenerate before approval')
        if (inv['version']!=payload.expected_inventory_version or inv['version']!=rec['input_payload'].get('inventory_version')
            or inv['selling_price_paise']!=rec['current_price_paise'] or inv['cost_price_paise']!=rec['cost_price_paise']
            or inv['mrp_paise']!=rec['mrp_paise']): raise CommerceError(409,'Inventory or price changed; regenerate recommendation')
        s=snapshot(db,inv); fresh=rounded_price(inv,analyze(s)['pricing'])
        if fresh!=rec['recommended_price_paise']: raise CommerceError(409,'Proposal no longer satisfies current inputs; regenerate')
        price=fresh
        run(db,"""UPDATE public.store_inventory SET selling_price_paise=:price,version=version+1,
          last_price_changed_at_utc=now(),updated_at_utc=now() WHERE id=:id""",price=price,id=inventory_id)
        run(db,"""INSERT INTO public.price_history(store_id,product_id,old_price_paise,new_price_paise,mrp_paise,
          change_source,pricing_recommendation_id,changed_by_user_id)
          VALUES(:store,:product,:old,:new,:mrp,'pricing_agent_approved',:rec,:user)""",
          store=inv['store_id'],product=inv['product_id'],old=inv['selling_price_paise'],new=price,
          mrp=inv['mrp_paise'],rec=rec['id'],user=user.id)
    else: price=None
    run(db,"""UPDATE public.pricing_recommendations SET status=:status,owner_final_price_paise=:price,
      decided_at_utc=now() WHERE id=:id""",status=desired,price=price,id=rec['id'])
    run(db,"""INSERT INTO public.owner_approvals(store_id,user_id,entity_type,entity_id,decision,
      original_value_json,final_value_json,notes) VALUES(:store,:user,'pricing_recommendation',:rec,:decision,
      CAST(:original AS jsonb),CAST(:final AS jsonb),:notes)""",store=inv['store_id'],user=user.id,
      rec=rec['id'],decision=desired,original=json.dumps({'price_paise':rec['current_price_paise']}),
      final=json.dumps({'price_paise':price}),notes=payload.reason)
    return {'status':desired,'price_paise':price,'replayed':False}
