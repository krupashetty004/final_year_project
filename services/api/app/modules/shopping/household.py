"""Opt-in repeat purchase estimates, exact-SKU saved lists, curated recipe drafts."""
from datetime import date,timedelta,datetime
from statistics import median
from decimal import Decimal
from uuid import UUID,uuid4
from zoneinfo import ZoneInfo
import json
from pydantic import BaseModel,Field,model_validator
from sqlalchemy import text
from app.modules.shopping.discovery import preferences
from app.modules.shopping.live import catalogue
from app.modules.commerce.service import CommerceError

def run(db,sql,**params):return db.execute(text(sql),params)

def predict_cycle(days,today):
    days=sorted(set(days))
    if len(days)<3:return None
    gaps=[(b-a).days for a,b in zip(days,days[1:])]
    interval=round(median(gaps))
    if not 2<=interval<=90:return None
    # Suppress highly irregular or long-abandoned purchase patterns.
    if max(gaps)>3*interval or (today-days[-1]).days>3*interval:return None
    due=days[-1]+timedelta(days=interval)
    return {'interval_days':interval,'last_purchase':days[-1],'estimated_due':due,'observed_purchase_days':len(days)}

def repeat_suggestions(db,customer_id):
    if not preferences(db,customer_id).personalized:
        return {'enabled':False,'items':[]}
    today=datetime.now(ZoneInfo('Asia/Kolkata')).date()
    rows=run(db,"""WITH daily AS (
      SELECT product_id,(sold_at_utc AT TIME ZONE 'Asia/Kolkata')::date AS day,
        sum(quantity) AS qty,bool_or(is_synthetic) AS synthetic
      FROM public.sales WHERE customer_id=:id AND sold_at_utc>=now()-interval '180 days'
      AND sold_at_utc<=now() GROUP BY product_id,day)
      SELECT d.product_id,p.name,p.brand,p.category,p.unit_type,p.pack_size_value,p.pack_size_unit,
        array_agg(d.day ORDER BY d.day) AS days, percentile_cont(.5) WITHIN GROUP(ORDER BY d.qty::double precision) AS median_qty,
        bool_or(d.synthetic) AS synthetic FROM daily d JOIN public.products p ON p.id=d.product_id
      GROUP BY d.product_id,p.name,p.brand,p.category,p.unit_type,p.pack_size_value,p.pack_size_unit
      HAVING count(*)>=3 ORDER BY max(d.day) DESC,d.product_id LIMIT 100""",id=customer_id).mappings().all()
    out=[]
    for r in rows:
        cycle=predict_cycle(r['days'],today)
        if not cycle or cycle['estimated_due']>today+timedelta(days=7):continue
        qty=min(1000,max(.001,float(r['median_qty'])))
        if r['unit_type'] in ('pcs','pack'):qty=max(1,round(qty))
        out.append({**{k:r[k] for k in ('name','brand','category','unit_type','pack_size_unit')},
          'id':str(r['product_id']),'pack_size_value':str(r['pack_size_value']),
          'quantity':str(round(qty,3)),**cycle,'synthetic_history':r['synthetic']})
    out.sort(key=lambda x:(x['estimated_due'],x['id']))
    return {'enabled':True,'items':out[:20],'notice':'Median past purchase interval, not actual household consumption. Availability and price require a fresh basket.'}

class ListItem(BaseModel):
    product_id:UUID
    quantity_milli:int=Field(gt=0,le=1000000)
    unit_type:str=Field(pattern='^(kg|g|l|ml|pcs|pack)$')
    @model_validator(mode='after')
    def units(self):
        if self.unit_type in ('pcs','pack') and self.quantity_milli%1000:raise ValueError('Whole packages required')
        return self

class SavedList(BaseModel):
    name:str=Field(min_length=1,max_length=80)
    items:list[ListItem]=Field(min_length=1,max_length=30)
    @model_validator(mode='after')
    def distinct(self):
        self.name=self.name.strip()
        if not self.name or len({i.product_id for i in self.items})!=len(self.items):raise ValueError('Name and distinct exact products required')
        return self

def save_list(db,customer_id,payload):
    # Serialize list quota per customer, no cross-user list access.
    run(db,'SELECT id FROM public.users WHERE id=:id FOR UPDATE',id=customer_id)
    if run(db,'SELECT count(*) FROM public.customer_shopping_lists WHERE customer_id=:id',id=customer_id).scalar_one()>=30:
        raise CommerceError(409,'Saved-list limit reached')
    ids=[str(i.product_id) for i in payload.items]
    products=run(db,"SELECT id,unit_type FROM public.products WHERE id=ANY(CAST(:ids AS uuid[]))",ids=ids).mappings().all()
    units={r['id']:r['unit_type'] for r in products}
    if any(units.get(i.product_id)!=i.unit_type for i in payload.items):raise CommerceError(422,'Invalid catalogue product or unit')
    lid=uuid4()
    run(db,"""INSERT INTO public.customer_shopping_lists(id,customer_id,name,items)
      VALUES(:id,:customer,:name,CAST(:items AS jsonb))""",id=lid,customer=customer_id,name=payload.name,
      items=json.dumps([i.model_dump(mode='json') for i in payload.items]))
    return {'id':str(lid)}

def lists(db,customer_id):
    return [dict(r) for r in run(db,"""SELECT l.id,l.name,l.updated_at,
      (SELECT jsonb_agg(jsonb_build_object('product',jsonb_build_object('id',p.id,'name',p.name,'brand',p.brand,
      'category',p.category,'unit_type',p.unit_type,'pack_size_value',p.pack_size_value::text,'pack_size_unit',p.pack_size_unit),
      'quantity_milli',i.value->'quantity_milli') ORDER BY i.ordinality)
      FROM jsonb_array_elements(l.items) WITH ORDINALITY AS i(value,ordinality)
      JOIN public.products p ON p.id=CAST(i.value->>'product_id' AS uuid)
      WHERE p.unit_type=i.value->>'unit_type') AS items
      FROM public.customer_shopping_lists l WHERE l.customer_id=:id ORDER BY updated_at DESC LIMIT 30""",id=customer_id).mappings().all()]

def delete_list(db,customer_id,lid):
    if not run(db,'DELETE FROM public.customer_shopping_lists WHERE id=:id AND customer_id=:customer RETURNING id',id=lid,customer=customer_id).scalar_one_or_none():
        raise CommerceError(404,'List not found')
    return {'deleted':True}

# Editable ingredient suggestions, not generated facts or exact catalogue SKUs.
RECIPES={
 'rice_dal':{'name':'Rice and dal','text':'0.5 kg rice and 0.25 kg toor dal and 0.05 l oil','note':'Basic grocery draft for rice and dal; add seasoning and vegetables manually.'},
 'curd_rice':{'name':'Curd rice','text':'0.5 kg rice and 0.5 kg curd and 0.05 l oil','note':'Curd may be sold in packs; check units and choose exact products manually.'},
 'milk_tea':{'name':'Milk tea','text':'0.5 l milk and 0.1 kg tea and 0.1 kg sugar','note':'Shopping pack quantities, not a cooking formula. Adjust to household needs.'}
}
