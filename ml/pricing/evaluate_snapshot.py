"""Evaluate pricing proposal feasibility on a read-only synthetic snapshot.

No counterfactual demand or profit is inferred from prices without variation.
"""
import json, sqlite3, sys
from collections import Counter
from datetime import date
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'services/api'))
from app.modules.pricing.engine import PricingInput, propose


def main():
    with sqlite3.connect(f'file:{(ROOT/"database/retail_connect.sqlite").as_posix()}?mode=ro',uri=True) as c:
        rows=c.execute('''SELECT i.cost_price_paise,i.selling_price_paise,i.mrp_paise,i.min_margin_bps,
            i.available_qty,i.reserved_qty,
            (SELECT sum(s.quantity)/28.0 FROM sales s WHERE s.store_id=i.store_id AND s.product_id=i.product_id
             AND s.sold_at_utc >= '2026-10-17' AND s.sold_at_utc < '2026-11-14') AS daily_sales,
            (SELECT min(b.expiry_date) FROM stock_batches b WHERE b.store_inventory_id=i.id AND b.remaining_qty>0 AND b.status='active') AS expiry
            FROM store_inventory i WHERE i.is_listed=1''').fetchall()
        series,variable=c.execute('SELECT count(*),sum(n>1) FROM (SELECT count(distinct unit_selling_price_paise) n FROM sales GROUP BY store_id,product_id)').fetchone()
    statuses=Counter(); reasons=Counter(); violations=0; changed=0
    asof=date(2026,11,13)
    for cost,current,mrp,margin,onhand,reserved,daily,expiry in rows:
        days=(date.fromisoformat(expiry)-asof).days if expiry else None
        try:
            x=PricingInput(cost_paise=cost,current_paise=current,mrp_paise=mrp,min_margin_bps=margin,sellable_qty=max(0,onhand-reserved),forecast_daily_qty=daily or 0,days_to_expiry=days)
            p=propose(x); statuses[p.status]+=1
            if p.status=='approval_required':
                changed+=1
                violations+=int(p.proposed_price_paise>mrp or p.proposed_price_paise*10000 < cost*(10000+margin) or abs(p.proposed_price_paise-current)*10000 > current*x.max_change_bps)
            for reason in p.explanation: reasons[reason]+=1
        except ValueError: statuses['invalid_input']+=1
    report={'source':'synthetic SQLite snapshot, read-only','as_of':str(asof),'daily_demand_proxy':'trailing 28-day observed sales mean, not a trained forecast','items':len(rows),'fixed_baseline':'retains current price; no counterfactual profit estimate','proposal_statuses':dict(statuses),'proposed_changes':changed,'constraint_violations_among_proposals':violations,'explanation_counts':dict(reasons),'price_variation':{'store_product_series':series,'series_with_multiple_prices':variable},'limitations':['snapshot-only feasibility, not simulated revenue or waste outcomes','historical stockouts unknown','per-store product sales have no price variation; demand response is not identifiable','approval and persistence not integrated']}
    out=ROOT/'ml/experiments/pricing_snapshot.json'; out.write_text(json.dumps(report,indent=2),encoding='utf-8'); print(json.dumps(report,indent=2))
if __name__=='__main__':main()
