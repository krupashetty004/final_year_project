"""Grounded hybrid search, explicit personalization and nearby recommendation baseline."""
import json
import hashlib
import re
from collections import defaultdict
from sqlalchemy import text
from pydantic import BaseModel,Field,field_validator
from app.modules.shopping.live import offers
from app.modules.language.intent import ALIASES,bounded,normalize
from .text_encoder import encode,literal,EncoderUnavailable

class Preferences(BaseModel):
    personalized:bool=False
    favorite_categories:list[str]=Field(default_factory=list,max_length=10)
    favorite_brands:list[str]=Field(default_factory=list,max_length=10)
    @field_validator('favorite_categories','favorite_brands')
    @classmethod
    def clean(cls,v):
        return list(dict.fromkeys(s.strip()[:100] for s in v if s.strip()))
    def stored(self):
        return self.model_dump() if self.personalized else Preferences().model_dump()

def preferences(db,customer_id):
    row=db.execute(text("""SELECT personalized,favorite_categories,favorite_brands
       FROM public.shopping_preferences WHERE customer_id=:id"""),{'id':customer_id}).mappings().one_or_none()
    return Preferences.model_validate(dict(row)) if row else Preferences()

def save_preferences(db,customer_id,p):
    data=p.stored()
    db.execute(text("""INSERT INTO public.shopping_preferences(customer_id,personalized,favorite_categories,favorite_brands)
       VALUES(:id,:enabled,CAST(:categories AS jsonb),CAST(:brands AS jsonb))
       ON CONFLICT(customer_id) DO UPDATE SET personalized=excluded.personalized,
       favorite_categories=excluded.favorite_categories,favorite_brands=excluded.favorite_brands,updated_at=now()"""),
       {'id':customer_id,'enabled':data['personalized'],'categories':json.dumps(data['favorite_categories']),
        'brands':json.dumps(data['favorite_brands'])})
    return data

FIELDS='p.id,p.name,p.brand,p.category,p.unit_type,p.pack_size_value,p.pack_size_unit'
ELIGIBLE="""EXISTS(SELECT 1 FROM public.store_inventory i JOIN public.stores s ON s.id=i.store_id
    WHERE i.product_id=p.id AND i.is_listed AND s.is_verified)"""
# Canonical names, catalogue aliases and actual product metadata; index source hash detects stale metadata.
DOCUMENT="""concat_ws(' | ',p.name,p.brand,p.category,p.subcategory,p.variant,p.unit_type,
   p.pack_size_value::text,p.pack_size_unit,COALESCE((SELECT string_agg(a.alias_text,' | ' ORDER BY a.id)
    FROM public.product_aliases a WHERE a.product_id=p.id),''))"""

def expand_query(q):
    q=normalize(q.strip())
    # Discovery is read-only; expand whole regional alias phrases in longer
    # queries without changing order quantities, brands or approvals.
    # Extra transliterations are retrieval hints, not grammar authorizations.
    aliases={**ALIASES,'tea':[*ALIASES['tea'],'chai'],'oil':[*ALIASES['oil'],'tel']}
    found=[]
    for canonical,values in aliases.items():
        for alias in dict.fromkeys([canonical,*values]):
            a=normalize(alias)
            if any(bounded(q,*m.span()) for m in re.finditer(re.escape(a),q)):
                found.append(canonical)
                break
    return list(dict.fromkeys([q,*found[:10]]))

def lexical(db,q,limit):
    variants=expand_query(q)
    rows=db.execute(text(f"""SELECT {FIELDS},
      CASE WHEN lower(p.name)=ANY(CAST(:variants AS text[])) THEN 10
      WHEN EXISTS(SELECT 1 FROM public.product_aliases a WHERE a.product_id=p.id
       AND lower(a.alias_text)=ANY(CAST(:variants AS text[]))) THEN 9
      WHEN lower(p.name) LIKE :prefix ESCAPE '!' THEN 7 ELSE 3 END AS lexical_score
      FROM public.products p WHERE {ELIGIBLE} AND (:empty OR EXISTS(
       SELECT 1 FROM unnest(CAST(:variants AS text[])) AS v(value)
       WHERE strpos(lower(p.name),v.value)>0 OR strpos(lower(p.brand),v.value)>0
       OR strpos(lower(p.category),v.value)>0
       OR to_tsvector('simple',concat_ws(' ',p.name,p.brand,p.category,p.subcategory))
         @@ plainto_tsquery('simple',v.value)
       OR EXISTS(SELECT 1 FROM public.product_aliases a WHERE a.product_id=p.id AND strpos(lower(a.alias_text),v.value)>0)))
       ORDER BY lexical_score DESC,p.name,p.id LIMIT :limit"""),
       {'variants':variants,'empty':not q.strip(),'prefix':variants[0].replace('!','!!').replace('%','!%').replace('_','!_')+'%','limit':limit}).mappings().all()
    return [dict(r) for r in rows]

def semantic(db,q,limit):
    vectors,fingerprint=encode([q])
    rows=db.execute(text(f"""SELECT {FIELDS},1-(e.embedding OPERATOR(public.<=>) CAST(:vector AS public.vector)) AS similarity
       FROM public.catalogue_text_embeddings e JOIN public.products p ON p.id=e.product_id
       WHERE e.model_fingerprint=:model AND {ELIGIBLE}
       AND e.source_hash=encode(sha256(convert_to({DOCUMENT},'UTF8')),'hex')
       ORDER BY e.embedding OPERATOR(public.<=>) CAST(:vector AS public.vector),p.id LIMIT :limit"""),
       {'vector':literal(vectors[0]),'model':fingerprint,'limit':limit}).mappings().all()
    # Uncalibrated retrieval floor; not a probability or guaranteed relevance.
    return [dict(r) for r in rows if r['similarity'] is not None and r['similarity']>=.35]

def rrf(lex,sem):
    combined={}
    scores=defaultdict(float)
    for weight,rows in ((1.,lex),(1.,sem)):
        for rank,r in enumerate(rows,1):
            pid=str(r['id']);combined.setdefault(pid,dict(r));scores[pid]+=weight/(60+rank)
    return [(combined[pid],scores[pid]) for pid in sorted(combined,key=lambda pid:(-scores[pid],pid))]

def public_product(row):
    return {k:(str(row[k]) if k in ('id','pack_size_value') else row[k])
       for k in ('id','name','brand','category','unit_type','pack_size_value','pack_size_unit')}

def discover(db,customer_id,q,lat,lon,budget,limit):
    prefs=preferences(db,customer_id)
    lex=lexical(db,q,100)
    sem=[];mode='lexical'
    if q.strip():
        try:
            sem=semantic(db,q,100)
            mode='hybrid' if sem else 'lexical_no_semantic_matches'
        except EncoderUnavailable:mode='lexical_fallback'
    ranked=rrf(lex,sem)
    # History only accessed for explicitly opted-in customers. No history changes price.
    repeat={};categories={};brands={}
    if prefs.personalized:
        history=db.execute(text("""SELECT h.product_id,p.category,p.brand,count(*) AS n
           FROM public.sales h JOIN public.products p ON p.id=h.product_id WHERE h.customer_id=:id
           AND h.sold_at_utc>=now()-interval '180 days' GROUP BY h.product_id,p.category,p.brand
           ORDER BY n DESC,h.product_id LIMIT 100"""),{'id':customer_id}).mappings().all()
        for h in history:
            repeat[str(h['product_id'])]=h['n']
            categories[h['category']]=categories.get(h['category'],0)+h['n']
            brands[h['brand']]=brands.get(h['brand'],0)+h['n']
    if not q.strip():
        # Popularity baseline: aggregate product sales counts only, no per-user identities.
        popularity=db.execute(text("""SELECT product_id,count(*) AS n FROM public.sales
          WHERE sold_at_utc>=now()-interval '90 days' GROUP BY product_id ORDER BY n DESC LIMIT 100""")).mappings().all()
        pop={str(r['product_id']):r['n'] for r in popularity}
        # Include the actual popular and repeat products in the recommendation pool.
        ids=list(dict.fromkeys([*pop,*repeat]))[:200]
        if ids:
            rows=db.execute(text(f"SELECT {FIELDS} FROM public.products p WHERE {ELIGIBLE} AND p.id=ANY(CAST(:ids AS uuid[]))"),{'ids':ids}).mappings().all()
            pool={str(r['id']):r for r,_ in ranked}
            pool.update({str(r['id']):dict(r) for r in rows})
            ranked=[(r,0.) for r in pool.values()]
    else:pop={}
    ids=[str(r['id']) for r,_ in ranked]
    available,facts=offers(db,ids,lat,lon)
    by_product=defaultdict(list)
    for o in available:
        # Quote exactly one catalogue selling unit, including estimated delivery.
        if o.available_milli<1000:continue
        total=o.unit_price_paise+o.delivery_paise
        if budget is not None and total>budget:continue
        by_product[o.product_id].append((total,o,facts[(o.store_id,o.product_id)]))
    result=[]
    for row,rank in ranked:
        pid=str(row['id'])
        if not by_product[pid]:continue
        total,o,fact=min(by_product[pid],key=lambda x:(x[0],x[1].store_id))
        reason='Relevant catalogue match' if q.strip() else 'Available nearby'
        boost=0.
        if not q.strip() and pop.get(pid):boost+=min(pop[pid],100)*.0001;reason='Popular in recent recorded sales'
        if prefs.personalized:
            if pid in repeat:boost+=.004;reason='Purchased before'
            if row['category'] in prefs.favorite_categories or row['brand'] in prefs.favorite_brands:
                boost+=.003;reason='Matches your saved preferences'
            elif row['category'] in categories or row['brand'] in brands:boost+=.001
        result.append({**public_product(row),'reason':reason,'store_name':fact['store_name'],
          'unit_price_paise':o.unit_price_paise,'delivery_estimate_paise':o.delivery_paise,
          'single_unit_total_paise':total,'distance_km':fact['distance_km'],'_rank':rank+boost})
    result.sort(key=lambda r:(-r['_rank'],r['single_unit_total_paise'],r['id']))
    for r in result:r.pop('_rank')
    return {'items':result[:limit],'mode':mode,'personalized':prefs.personalized,
      'notice':'Live sellable stock snapshot; one selling unit plus estimated delivery. No substitution or reservation; checkout revalidates.'}
