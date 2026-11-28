"""Read-only synthetic development adapter; never use for live checkout."""
import math,sqlite3
from decimal import Decimal, ROUND_FLOOR
from pathlib import Path
from .basket import Offer

def distance_km(lat1,lon1,lat2,lon2):
    radius=6371.0; p1,p2=map(math.radians,(lat1,lat2)); dp=math.radians(lat2-lat1); dl=math.radians(lon2-lon1)
    a=math.sin(dp/2)**2+math.cos(p1)*math.cos(p2)*math.sin(dl/2)**2
    return 2*radius*math.asin(min(1,math.sqrt(a)))

def offers_from_snapshot(db_path, product_ids, latitude,longitude,radius_km=5):
    if not -90<=latitude<=90 or not -180<=longitude<=180 or radius_km<=0: raise ValueError('invalid location')
    if not product_ids: return []
    sql='''SELECT i.store_id,i.product_id,i.unit_type,i.available_qty,i.reserved_qty,i.selling_price_paise,s.latitude,s.longitude
      FROM store_inventory i JOIN stores s ON i.store_id=s.id WHERE s.is_verified=1 AND i.is_listed=1
      AND i.product_id IN ('''+','.join('?' for _ in product_ids)+')'
    uri=Path(db_path).resolve().as_uri()+'?mode=ro'
    with sqlite3.connect(uri,uri=True) as c: rows=c.execute(sql,tuple(product_ids)).fetchall()
    results=[]
    for store,product,unit,available,reserved,price,lat,lon in rows:
        dist=distance_km(latitude,longitude,lat,lon)
        if dist > radius_km: continue
        # Illustrative straight-line estimate; no road network or actual rider cost.
        fee=2000+round(dist*500); eta=10+math.ceil(dist/15*60)
        sellable=max(Decimal(0),Decimal(str(available))-Decimal(str(reserved)))
        milli=int((sellable*1000).to_integral_value(rounding=ROUND_FLOOR))
        results.append(Offer(store_id=store,product_id=product,unit_type=unit,available_milli=milli,unit_price_paise=price,delivery_paise=fee,eta_minutes=eta))
    return results
