"""PostgreSQL catalogue and offers; the synthetic SQLite adapter is not used.

All values are derived from verified/listed stores and sellable FEFO batches.
Read-only snapshots are not a guarantee of availability at checkout.
"""
import math
from decimal import Decimal, ROUND_FLOOR
from uuid import UUID
from sqlalchemy import text
from app.modules.shopping.basket import Offer
from app.modules.shopping.snapshot import distance_km

OFFER_SQL = """SELECT i.id AS inventory_id,i.store_id,i.product_id,i.unit_type,
 i.selling_price_paise,i.mrp_paise,s.name AS store_name,s.latitude,s.longitude,photo.image_url,photo.image_is_illustrative,
 p.name AS product_name,p.brand AS product_brand,p.category AS product_category,
 LEAST(i.available_qty-i.reserved_qty,COALESCE(b.free_qty,0)) AS sellable_qty
 FROM public.store_inventory i JOIN public.stores s ON s.id=i.store_id
 JOIN public.products p ON p.id=i.product_id
 LEFT JOIN LATERAL (
    SELECT SUM(GREATEST(sb.remaining_qty-COALESCE((SELECT SUM(r.quantity)
      FROM public.commerce_batch_reservations r WHERE r.batch_id=sb.id AND r.status='reserved'),0),0)) AS free_qty
    FROM public.stock_batches sb WHERE sb.store_inventory_id=i.id
    AND sb.status IN ('active','expiring_soon')
    AND (sb.expiry_date IS NULL OR sb.expiry_date >= (now() AT TIME ZONE 'Asia/Kolkata')::date)
 ) b ON true
 LEFT JOIN LATERAL (
    SELECT image_url,embedding_model='demo-illustration' AS image_is_illustrative FROM public.product_images p
    WHERE p.store_id=i.store_id AND p.product_id=i.product_id
      AND NOT p.is_reference AND p.storage_path LIKE 'catalogue-local/%'
    ORDER BY p.created_at_utc DESC,p.id DESC LIMIT 1
 ) photo ON true
 WHERE s.is_verified AND i.is_listed AND i.product_id=ANY(CAST(:ids AS uuid[]))
 AND s.latitude BETWEEN :minlat AND :maxlat
 ORDER BY i.product_id,i.store_id LIMIT 10001"""

SEARCH_SQL = """SELECT p.id,p.name,p.brand,p.category,p.unit_type,p.pack_size_value,p.pack_size_unit,p.mrp_paise,
  photo.image_url AS image_path,photo.image_is_illustrative,
  (CASE WHEN lower(p.name)=lower(:query) THEN 10
        WHEN lower(p.name) LIKE lower(:prefix) ESCAPE '!' THEN 5
        ELSE 0 END
   + CASE WHEN EXISTS (SELECT 1 FROM public.product_aliases a
       WHERE a.product_id=p.id AND lower(a.alias_text)=lower(:query)) THEN 8 ELSE 0 END
   ) AS score
 FROM public.products p
 LEFT JOIN LATERAL (
    SELECT img.image_url,img.embedding_model='demo-illustration' AS image_is_illustrative
    FROM public.product_images img
    JOIN public.store_inventory listing ON listing.store_id=img.store_id AND listing.product_id=img.product_id
    JOIN public.stores store ON store.id=img.store_id
    WHERE img.product_id=p.id AND store.is_verified AND listing.is_listed
      AND NOT img.is_reference AND img.storage_path LIKE 'catalogue-local/%'
    ORDER BY img.created_at_utc DESC,img.id DESC LIMIT 1
 ) photo ON true
 WHERE ( :query='' OR strpos(lower(p.name),lower(:query))>0
  OR strpos(lower(p.brand),lower(:query))>0 OR strpos(lower(p.category),lower(:query))>0
  OR to_tsvector('simple',p.name || ' ' || p.brand || ' ' || p.category) @@ plainto_tsquery('simple',:query)
  OR EXISTS (SELECT 1 FROM public.product_aliases a WHERE a.product_id=p.id
    AND strpos(lower(a.alias_text),lower(:query))>0))
 AND EXISTS (SELECT 1 FROM public.store_inventory i JOIN public.stores s ON s.id=i.store_id
   WHERE i.product_id=p.id AND i.is_listed AND s.is_verified)
 ORDER BY score DESC,
  CASE WHEN :query='' THEN COALESCE((SELECT sum(sl.quantity) FROM public.sales sl
    WHERE sl.product_id=p.id AND sl.sold_at_utc>=now()-interval '90 days'),0) ELSE 0 END DESC,
  p.name,p.id LIMIT :limit"""

def catalogue(db, customer_id, query='', limit=25):
    prefix=query.replace('!','!!').replace('%','!%').replace('_','!_')+'%'
    rows=db.execute(text(SEARCH_SQL),{'query':query.strip(),'prefix':prefix,'limit':limit}).mappings().all()
    return [{**dict(r),'id':str(r['id']),'pack_size_value':str(r['pack_size_value'])} for r in rows]

def matching_products(db, customer_id, canonical, aliases, unit):
    names=list(dict.fromkeys([canonical,*aliases]))
    matches={}
    for name in names:
        for p in catalogue(db,customer_id,name,25):
            if p['unit_type']==unit:
                matches[p['id']]=p
    return list(matches.values())

def offers(db, ids, lat, lon, radius_km=5):
    if not ids: return [],{}
    values={'ids':[str(UUID(str(i))) for i in ids], 'minlat':lat-radius_km/110,
            'maxlat':lat+radius_km/110}
    rows=db.execute(text(OFFER_SQL),values).mappings().all()
    if len(rows)>10000: raise ValueError('Too many store offers; narrow the request')
    candidates=[]; details={}
    for r in rows:
        km=distance_km(lat,lon,r['latitude'],r['longitude'])
        if not math.isfinite(km) or km>radius_km: continue
        milli=int((max(Decimal(0),r['sellable_qty'])*1000).to_integral_value(rounding=ROUND_FLOOR))
        if milli<=0: continue
        o=Offer(store_id=str(r['store_id']),product_id=str(r['product_id']),unit_type=r['unit_type'],
            available_milli=min(milli,1000000000),unit_price_paise=r['selling_price_paise'],
            delivery_paise=2000+round(km*500),eta_minutes=10+math.ceil(km/15*60))
        candidates.append(o)
        details[(o.store_id,o.product_id)]={'inventory_id':str(r['inventory_id']),
          'store_name':r['store_name'],'store_id':o.store_id,'distance_km':round(km,3),
          'unit_price_paise':o.unit_price_paise,'mrp_paise':r.get('mrp_paise'),'image_path':r.get('image_url'),
          'image_is_illustrative':bool(r.get('image_is_illustrative')),
          'product_name':r.get('product_name'),'product_brand':r.get('product_brand'),
          'product_category':r.get('product_category')}
    if len(candidates)>1000: raise ValueError('Too many nearby offers; narrow the request')
    return candidates,details
