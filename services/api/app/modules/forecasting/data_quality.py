"""Read-only observed-sales quality summary; never infer historical stockouts."""
from collections import defaultdict
from datetime import datetime, timezone
from decimal import Decimal


def audit_sales(records, inventory):
    """Return aggregate quality evidence without exporting IDs or customer data."""
    listings={(r['store_id'],r['product_id']):r['unit_type'] for r in inventory}
    groups=defaultdict(lambda:{'days':set(),'prices':set()})
    invalid=defaultdict(int)
    count=0
    for row in records:
        count+=1
        key=(row['store_id'],row['product_id'])
        if key not in listings:invalid['missing_listing']+=1;continue
        if row['unit_type']!=listings[key]:invalid['unit_mismatch']+=1;continue
        try:
            when=datetime.fromisoformat(str(row['sold_at_utc']).replace('Z','+00:00'))
            qty=Decimal(str(row['quantity']));price=Decimal(str(row['unit_selling_price_paise']))
            if when.tzinfo is None or not qty.is_finite() or qty<=0 or not price.is_finite() or price<=0 or price!=price.to_integral_value():
                raise ValueError('invalid sales observation')
        except (ValueError,ArithmeticError,TypeError):invalid['invalid_observation']+=1;continue
        g=groups[key];g['days'].add(when.astimezone(timezone.utc).date());g['prices'].add(int(price))
    spans=[(max(g['days'])-min(g['days'])).days+1-len(g['days']) for g in groups.values()]
    return {'sales_rows':count,'inventory_listings':len(listings),'observed_series':len(groups),
        'listings_without_sales':len(listings)-len(groups),'series_with_price_variation':sum(len(g['prices'])>1 for g in groups.values()),
        'missing_days_within_observed_span':sum(spans),'invalid_rows':dict(invalid),
        'stockout_status':'unknown; missing sales days are not proven zero demand'}
