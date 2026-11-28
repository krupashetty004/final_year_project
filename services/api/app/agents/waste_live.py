"""Bounded, read-only merchant waste scenarios. No physical stock changes."""
from collections import defaultdict
from datetime import datetime,timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo
from sqlalchemy import text
from .waste_projection import scenarios

def report(db,store_id):
    today=datetime.now(ZoneInfo('Asia/Kolkata')).date()
    # One statement keeps listing, reservation and sales evidence in the same snapshot.
    rows=db.execute(text("""WITH candidates AS (
      SELECT i.id,i.product_id,i.unit_type,i.available_qty,i.reserved_qty,p.name,
        min(b.expiry_date) AS next_expiry
      FROM public.store_inventory i JOIN public.products p ON p.id=i.product_id
      JOIN public.stock_batches b ON b.store_inventory_id=i.id
      WHERE i.store_id=:store AND b.remaining_qty>0 AND b.status IN ('active','expiring_soon')
      AND b.expiry_date BETWEEN :today AND :end
      GROUP BY i.id,p.name ORDER BY next_expiry,i.id LIMIT 101
    ), sales AS (
      SELECT c.id,COALESCE(sum(s.quantity),0) AS observed_qty,
       count(DISTINCT (s.sold_at_utc AT TIME ZONE 'Asia/Kolkata')::date) AS observed_days,
       COALESCE(bool_or(s.unit_type<>c.unit_type),false) AS incompatible
      FROM candidates c LEFT JOIN public.sales s ON s.store_id=:store AND s.product_id=c.product_id
       AND s.sold_at_utc>=CAST(:start AS date)::timestamp AT TIME ZONE 'Asia/Kolkata'
       AND s.sold_at_utc<CAST(:today AS date)::timestamp AT TIME ZONE 'Asia/Kolkata'
      GROUP BY c.id
    ), selected AS (SELECT * FROM candidates ORDER BY next_expiry,id LIMIT 100)
    SELECT c.*,s.observed_qty,s.observed_days,s.incompatible,
      (SELECT count(*) FROM candidates)>100 AS truncated,
      b.id AS batch_id,b.remaining_qty,b.expiry_date,b.status,b.cost_price_paise,b.created_at_utc,
      COALESCE((SELECT sum(r.quantity) FROM public.commerce_batch_reservations r
       WHERE r.batch_id=b.id AND r.status='reserved'),0) AS held
    FROM selected c JOIN sales s ON s.id=c.id JOIN public.stock_batches b ON b.store_inventory_id=c.id
    ORDER BY c.next_expiry,c.id,b.id LIMIT 10001"""),{'store':store_id,'today':today,'start':today-timedelta(days=28),'end':today+timedelta(days=6)}).mappings().all()
    notice='Seven days including today; 0.5x/1x/1.5x observed 28-day sales rate, not a confidence interval. Unknown stockouts; no incoming stock or reservation release assumed. No automatic actions.'
    if len(rows)>10000:return {'status':'batch_limit','items':[],'truncated':True,'notice':notice}
    grouped=defaultdict(list)
    for r in rows:grouped[r['id']].append(r)
    items=[]
    for key,group in grouped.items():
        r=group[0]
        batches=[{**dict(b),'id':b['batch_id']} for b in group]
        if (r['incompatible'] or sum(b['remaining_qty'] for b in batches)!=r['available_qty']
            or sum(b['held'] for b in batches)!=r['reserved_qty'] or any(b['held']>b['remaining_qty'] for b in batches)):
            result={'status':'ledger_review_required'}
        else:
            result=scenarios(batches,r['observed_qty'],r['observed_days'],today)
        items.append({'id':str(key),'name':r['name'],'unit_type':r['unit_type'],'next_expiry':r['next_expiry'].isoformat(),**result})
    return {'status':'ok','items':items,'truncated':bool(rows and rows[0]['truncated']),'notice':notice}
