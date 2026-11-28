"""One reproducible synthetic snapshot scenario; no real delivery claims."""
import json,sqlite3,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]; sys.path.insert(0,str(ROOT/'services/api'))
from app.modules.shopping.snapshot import offers_from_snapshot
from app.modules.shopping.basket import BasketRequest,BasketItem,optimize_basket
from app.modules.shopping.recommend import recommend

db=ROOT/'database/retail_connect.sqlite'
with sqlite3.connect(db.as_uri()+'?mode=ro',uri=True) as c:
    lat,lon=c.execute('select latitude,longitude from stores where is_verified=1 order by store_code limit 1').fetchone()
    products=c.execute('select p.id,p.unit_type from products p join store_inventory i on p.id=i.product_id join stores s on s.id=i.store_id where s.is_verified=1 and i.is_listed=1 and i.available_qty-i.reserved_qty>=1 group by p.id having count(distinct i.store_id)>=2 order by count(distinct i.store_id) desc,p.id limit 30').fetchall()
selected=[]
for pid,unit in products:
    offers=offers_from_snapshot(db,[pid],lat,lon,5)
    if len(offers)>=2: selected.append((pid,unit))
    if len(selected)==3:break
if len(selected)<3: raise RuntimeError('not enough comparable products')
items=[BasketItem(product_id=p,unit_type=u,quantity_milli=1000) for p,u in selected]
offers=offers_from_snapshot(db,[p for p,_ in selected],lat,lon,5)
solutions={strategy:optimize_basket(BasketRequest(items=items,offers=offers,strategy=strategy)) for strategy in ('cheapest','fastest','balanced','single_store')}
# Greedy chooses the least item price independently, then charges each used store once.
greedy=[]
for i in items:
 choices=[o for o in offers if o.product_id==i.product_id and o.unit_type==i.unit_type and o.available_milli>=i.quantity_milli]
 greedy.append(min(choices,key=lambda o:(o.unit_price_paise,o.store_id)))
greedy_total=sum(o.unit_price_paise for o in greedy)+sum(next(o.delivery_paise for o in greedy if o.store_id==s) for s in {o.store_id for o in greedy})
nearest_candidates=[]
for store in sorted({o.store_id for o in offers}):
    subset=[o for o in offers if o.store_id==store]
    if all(any(o.product_id==i.product_id and o.unit_type==i.unit_type and o.available_milli>=i.quantity_milli for o in subset) for i in items):
        nearest_candidates.append((subset[0].eta_minutes,store,subset))
nearest=None
if nearest_candidates:
    _,store,subset=min(nearest_candidates,key=lambda x:(x[0],x[1]))
    nearest={'store_id':store,'total_paise':sum(next(o.unit_price_paise for o in subset if o.product_id==i.product_id) for i in items)+subset[0].delivery_paise}
report={'nearest_store_baseline':nearest,'dataset':'synthetic SQLite snapshot','scenario':'one fixed customer location at first verified store; 3 products each one unit; nearby radius 5 km','products':selected,'offer_count':len(offers),'delivery_assumption':'straight-line 2000 paise plus 500 paise/km, ETA assumes 15 km/h plus 10 minutes; simulated','strategies':solutions,'greedy_total_paise':greedy_total,'recommendation_smoke':recommend(db,query='rice',preferred_categories=['Rice and grains'],limit=3),'limitations':['one synthetic scenario, not general performance','snapshot stock and prices require authoritative revalidation','expiry batches and multi-stop routing not checked','recommendations based on synthetic interactions']}
path=ROOT/'ml/experiments/shopping_snapshot.json';path.write_text(json.dumps(report,indent=2),encoding='utf-8'); print(json.dumps({'offers':len(offers),'costs':{k:v.get('total_paise') for k,v in solutions.items()},'greedy':greedy_total,'recommendation_count':len(report['recommendation_smoke'])},indent=2))
