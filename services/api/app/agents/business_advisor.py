"""Read-only, store-scoped ledger reliability and expiry-cost advisor.

Ledger agreement is not a physical inventory accuracy score. Cost exposure
is a review estimate, not a realized loss, revenue or predicted savings.
"""
from datetime import datetime,timedelta
from zoneinfo import ZoneInfo
from sqlalchemy import text

SQL="""WITH batch AS (
 SELECT b.store_inventory_id,b.remaining_qty,b.expiry_date,b.status,b.cost_price_paise,
 COALESCE((SELECT sum(r.quantity) FROM public.commerce_batch_reservations r
   WHERE r.batch_id=b.id AND r.status='reserved'),0) AS held
 FROM public.stock_batches b JOIN public.store_inventory i ON i.id=b.store_inventory_id
 WHERE i.store_id=:store
), totals AS (
 SELECT store_inventory_id,sum(remaining_qty) AS on_hand,sum(held) AS reserved,
 bool_or(held>remaining_qty) AS overreserved,
 COALESCE(sum(GREATEST(remaining_qty-held,0)) FILTER (WHERE status IN ('active','expiring_soon')
 AND (expiry_date IS NULL OR expiry_date>=:today)),0) AS free,
 COALESCE(sum(remaining_qty*cost_price_paise) FILTER (WHERE status='expired' OR expiry_date<:today),0) AS expired_cost,
 COALESCE(sum(GREATEST(remaining_qty-held,0)*cost_price_paise) FILTER (
 WHERE status IN ('active','expiring_soon') AND expiry_date BETWEEN :today AND :soon),0) AS expiry_cost,
 COALESCE(sum(remaining_qty) FILTER (WHERE status='expired' OR expiry_date<:today),0) AS expired_qty,
 COALESCE(sum(GREATEST(remaining_qty-held,0)) FILTER (
 WHERE status IN ('active','expiring_soon') AND expiry_date BETWEEN :today AND :soon),0) AS expiry_qty
 ,min(expiry_date) FILTER (WHERE status IN ('active','expiring_soon') AND remaining_qty>held
 AND expiry_date BETWEEN :today AND :soon) AS next_expiry
 FROM batch GROUP BY store_inventory_id
), listing AS (
 SELECT i.id,p.name,i.unit_type,i.is_listed,
 GREATEST(LEAST(i.available_qty-i.reserved_qty,COALESCE(t.free,0)),0) AS free,
 i.reorder_point_qty,
 (i.available_qty=COALESCE(t.on_hand,0) AND i.reserved_qty=COALESCE(t.reserved,0)
 AND NOT COALESCE(t.overreserved,false)) AS consistent,
 COALESCE(t.expired_cost,0) AS expired_cost,COALESCE(t.expiry_cost,0) AS expiry_cost,
 COALESCE(t.expired_qty,0) AS expired_qty,COALESCE(t.expiry_qty,0) AS expiry_qty,t.next_expiry
 FROM public.store_inventory i JOIN public.products p ON p.id=i.product_id
 LEFT JOIN totals t ON t.store_inventory_id=i.id WHERE i.store_id=:store
), ranked AS (
 SELECT *,CASE WHEN NOT consistent THEN 1 WHEN expired_qty>0 THEN 2
 WHEN expiry_qty>0 THEN 3 WHEN is_listed AND (free<=0 OR free<reorder_point_qty) THEN 4 ELSE 5 END AS priority
 FROM listing
)
SELECT count(*) AS listings,count(*) FILTER(WHERE consistent) AS consistent_listings,
 count(*) FILTER(WHERE NOT consistent) AS discrepancies,
 count(*) FILTER(WHERE expired_qty>0) AS expired_listings,
 count(*) FILTER(WHERE expiry_qty>0) AS expiry_risk_listings,
 count(*) FILTER(WHERE is_listed AND (free<=0 OR free<reorder_point_qty)) AS low_stock_listings,
 round(COALESCE(sum(expired_cost),0)) AS expired_cost_paise,
 round(COALESCE(sum(expiry_cost),0)) AS expiry_cost_paise,
 COALESCE((SELECT jsonb_agg(to_jsonb(x) ORDER BY x.priority,x.next_expiry ASC NULLS LAST,x.expired_cost_paise+x.expiry_cost_paise DESC,x.id)
 FROM (SELECT id,name,unit_type,free,expired_qty,expiry_qty,round(expired_cost) AS expired_cost_paise,
 round(expiry_cost) AS expiry_cost_paise,next_expiry,priority FROM ranked WHERE priority<5
 ORDER BY priority,next_expiry ASC NULLS LAST,expired_cost+expiry_cost DESC,id LIMIT 20) x),'[]'::jsonb) AS actions
 FROM ranked"""

ADVICE={1:'Audit batch totals and reservations against physical inventory before any adjustment.',
        2:'Isolate expired units and verify custody; do not sell expired stock.',
        3:'Review FEFO and a constrained clearance proposal before expiry; no automatic price change.',
        4:'Review forecast, supplier pack size and current stock before replenishment.'}

def report(db,store_id):
    today=datetime.now(ZoneInfo('Asia/Kolkata')).date()
    data=dict(db.execute(text(SQL),{'store':store_id,'today':today,'soon':today+timedelta(days=7)}).mappings().one())
    data['ledger_agreement_pct']=round(100*data['consistent_listings']/data['listings'],2) if data['listings'] else None
    data['as_of_ist']=today.isoformat()
    for action in data['actions']:action['advice']=ADVICE[action['priority']]
    data['notice']='Ledger agreement only, not physical stock accuracy. Expiry cost exposure uses recorded batch cost, not realized losses or predicted savings. Quantities stay per SKU and unit. No action is executed automatically.'
    return data
