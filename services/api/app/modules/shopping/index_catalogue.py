"""Explicit local indexing command. No model download or automatic catalogue changes."""
import argparse
import hashlib
from sqlalchemy import text
from app.database.session import SessionLocal
from .text_encoder import encode,literal
from .discovery import DOCUMENT

def index(limit):
    count=0;after=None
    while count<limit:
        with SessionLocal() as db:
            rows=db.execute(text(f"""SELECT p.id,{DOCUMENT} AS document FROM public.products p
              WHERE (CAST(:after AS uuid) IS NULL OR p.id>CAST(:after AS uuid)) ORDER BY p.id LIMIT :limit"""),
              {'after':str(after) if after else None,'limit':min(16,limit-count)}).mappings().all()
            if not rows:break
            vectors,model=encode([r['document'] for r in rows])
            for r,v in zip(rows,vectors):
                db.execute(text("""INSERT INTO public.catalogue_text_embeddings(product_id,model_fingerprint,source_hash,embedding)
                  VALUES(:id,:model,:hash,CAST(:vector AS public.vector))
                  ON CONFLICT(product_id,model_fingerprint) DO UPDATE SET source_hash=excluded.source_hash,
                   embedding=excluded.embedding,updated_at=now()"""),{'id':r['id'],'model':model,
                   'hash':hashlib.sha256(r['document'].encode()).hexdigest(),'vector':literal(v)})
            db.commit();count+=len(rows);after=rows[-1]['id']
    return count

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--limit',type=int,default=10000);p.add_argument('--apply',action='store_true');args=p.parse_args()
    if not args.apply or not 1<=args.limit<=100000:raise SystemExit('Specify --apply and a valid limit to write catalogue vectors')
    print('Indexed rows:',index(args.limit))
