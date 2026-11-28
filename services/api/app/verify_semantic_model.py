"""Actual CPU embedding model + pgvector + application index and discovery smoke.

Run only on a fresh disposable loopback retail_connect_model_test database.
The small hand-authored fixture is not an independent retail relevance dataset.
"""
import json
import os
from pathlib import Path
from time import monotonic
from uuid import uuid4
from sqlalchemy import text
from app.database.session import engine,SessionLocal
from app.modules.shopping.index_catalogue import index
from app.modules.shopping.discovery import DOCUMENT,lexical,semantic,discover,rrf
from app.modules.shopping.retrieval_metrics import metrics
from app.modules.shopping.text_encoder import encode
from app.acquire_semantic_model import MODEL,REVISION

PRODUCTS=[
 ('rice','Basmati rice','Grains','kg',['rice','chawal','ಅಕ್ಕಿ','బియ్యం']),
 ('milk','Whole cow milk','Dairy','l',['milk','doodh','ಹಾಲು','పాలు']),
 ('oil','Sunflower cooking oil','Cooking oil','l',['oil','tel','ಎಣ್ಣೆ','నూనె']),
 ('dal','Toor dal','Pulses','kg',['dal','lentils','ಬೇಳೆ','పప్పు']),
 ('salt','Iodized table salt','Seasonings','kg',['salt','namak','ಉಪ್ಪು','ఉప్పు']),
 ('tea','Black tea leaves','Beverages','pack',['tea','chai','ಚಹಾ','టీ']),
 ('soap','Bath soap','Personal care','pcs',['soap','sabun','ಸಾಬೂನು','సబ్బు']),
 ('sugar','White cane sugar','Sweeteners','kg',['sugar','cheeni','ಸಕ್ಕರೆ','చక్కెర'])]
# Authored fixture labels fixed in source before evaluation; native-language relevance
# and generalization are not independently validated. Kannada/Telugu exploratory.
QUERIES=[
 ('en','aromatic grain for biryani','rice'),('en','milk','milk'),
 ('hi','चावल','rice'),('hi','खाने का तेल','oil'),
 ('kn','ಅಕ್ಕಿ','rice'),('kn','ಹಾಲು','milk'),
 ('te','పప్పు','dal'),('te','చక్కెర','sugar'),
 ('mixed','akki for dinner','rice'),('mixed','chai leaves','tea')]

def main():
    assert engine.url.host in ('localhost','127.0.0.1','::1') and engine.url.database=='retail_connect_model_test'
    assert os.environ.get('HF_HUB_OFFLINE')=='1'
    owner,customer,store=uuid4(),uuid4(),uuid4()
    ids={}
    with engine.begin() as c:
        assert c.execute(text('SELECT count(*) FROM public.products')).scalar_one()==0
        for uid,role in [(owner,'owner'),(customer,'customer')]:
            c.execute(text("INSERT INTO public.users(id,email,password_hash,full_name,role,is_synthetic) VALUES(:id,:email,'disabled','Fixture',:role,true)"),
                      {'id':uid,'email':uid.hex+'@example.invalid','role':role})
        c.execute(text("""INSERT INTO public.stores(id,owner_id,store_code,name,address,city,state,pincode,latitude,longitude,is_verified,is_synthetic)
          VALUES(:id,:owner,'MODEL-FIXTURE','Fixture store','Fixture','Test','Test','000000',12,77,true,true)"""),{'id':store,'owner':owner})
        for key,name,category,unit,aliases in PRODUCTS:
            pid,inv,batch=uuid4(),uuid4(),uuid4();ids[key]=str(pid)
            c.execute(text("""INSERT INTO public.products(id,sku_code,name,brand,category,unit_type,pack_size_value,pack_size_unit,mrp_paise,default_cost_paise,expiry_category,is_synthetic)
               VALUES(:id,:sku,:name,'Fixture',:category,:unit,1,:unit,10000,6000,'grocery',true)"""),
               {'id':pid,'sku':key,'name':name,'category':category,'unit':unit})
            for alias,language in zip(aliases,('en','hi','kn','te')):
                c.execute(text("INSERT INTO public.product_aliases(product_id,alias_text,language_code) VALUES(:id,:alias,:lang)"),
                          {'id':pid,'alias':alias,'lang':language})
            c.execute(text("""INSERT INTO public.store_inventory(id,store_id,product_id,available_qty,reserved_qty,unit_type,selling_price_paise,cost_price_paise,mrp_paise)
                VALUES(:id,:store,:pid,5,0,:unit,9000,6000,10000)"""),{'id':inv,'store':store,'pid':pid,'unit':unit})
            c.execute(text("""INSERT INTO public.stock_batches(id,store_inventory_id,store_id,product_id,batch_code,initial_qty,remaining_qty,cost_price_paise,expiry_date)
                VALUES(:id,:inv,:store,:pid,'fixture',5,5,6000,current_date+30)"""),{'id':batch,'inv':inv,'store':store,'pid':pid})
    started=monotonic()
    assert index(len(PRODUCTS))==len(PRODUCTS)
    index_ms=round((monotonic()-started)*1000,2)
    vectors,fingerprint=encode(['rice','milk'])
    assert len(vectors)==2 and all(len(v)==384 for v in vectors) and len(fingerprint)==64
    with SessionLocal() as db:
        assert db.execute(text('SELECT count(*) FROM public.catalogue_text_embeddings WHERE model_fingerprint=:f'),{'f':fingerprint}).scalar_one()==len(PRODUCTS)
        document=db.execute(text(f'SELECT {DOCUMENT} FROM public.products p WHERE p.id=:id'),{'id':ids['rice']}).scalar_one()
        # The actual indexed document should be retrieved by its own embedding.
        same=semantic(db,document,8)
        assert same and str(same[0]['id'])==ids['rice'] and same[0]['similarity']>.99
        available=discover(db,customer,'milk',12,77,12000,8)
        assert available['mode']=='hybrid' and available['items']
        assert all(r['single_unit_total_paise']<=12000 for r in available['items'])
        assert not discover(db,customer,'milk',12,77,100,8)['items']
        assert not discover(db,customer,'milk',40,77,None,8)['items']
        rows=[]
        for language,query,key in QUERIES:
            t=monotonic()
            lex=lexical(db,query,8);sem=semantic(db,query,8);hybrid=rrf(lex,sem)
            relevant={ids[key]}
            rows.append({'language':language,'query':query,'expected_fixture_sku':key,
              'lexical':metrics([str(r['id']) for r in lex],relevant,3),
              'semantic':metrics([str(r['id']) for r in sem],relevant,3),
              'hybrid':metrics([str(r['id']) for r,_ in hybrid],relevant,3),
              'combined_query_ms':round((monotonic()-t)*1000,2)})
        db.execute(text("UPDATE public.products SET variant='changed fixture document' WHERE id=:id"),{'id':ids['rice']});db.commit()
        assert ids['rice'] not in {str(r['id']) for r in semantic(db,document,8)},'Stale embedding was used'
    assert index(len(PRODUCTS))==len(PRODUCTS)
    with SessionLocal() as db:
        fresh=db.execute(text(f'SELECT {DOCUMENT} FROM public.products p WHERE p.id=:id'),{'id':ids['rice']}).scalar_one()
        assert str(semantic(db,fresh,8)[0]['id'])==ids['rice']
    report={'model':MODEL,'revision':REVISION,'artifact_fingerprint':fingerprint,'dimension':384,
       'index_ms':index_ms,'fixture_products':len(PRODUCTS),'queries':rows,
       'scope':'Synthetic hand-authored integration fixture; not independent relevance evaluation',
       'limitations':['No real customer queries','Kannada/Telugu not explicitly listed by model card; exploratory only','No acceptance threshold for cross-language relevance','No model training or hosted indexing']}
    output=Path(os.environ['MODEL_REPORT_PATH'])
    output.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('Verified actual local encoder, pgvector index, hybrid retrieval, budget/location filters, stale-vector exclusion and reindex.')
    print(json.dumps(report,ensure_ascii=False))
if __name__=='__main__':main()
