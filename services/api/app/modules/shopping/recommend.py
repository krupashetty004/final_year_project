"""Read-only deterministic recommendation baseline for synthetic development."""
import sqlite3
from pathlib import Path

def recommend(db_path,query='',preferred_categories=(),limit=10):
    if not 1<=limit<=100: raise ValueError('invalid limit')
    uri=Path(db_path).resolve().as_uri()+'?mode=ro'
    with sqlite3.connect(uri,uri=True) as c:
        rows=c.execute('''SELECT p.id,p.name,p.brand,p.category,COUNT(DISTINCT s.id) popularity,
          GROUP_CONCAT(DISTINCT a.alias_text) aliases FROM products p
          LEFT JOIN (SELECT product_id,id FROM sales WHERE is_synthetic=1) s ON s.product_id=p.id
          LEFT JOIN product_aliases a ON a.product_id=p.id GROUP BY p.id''').fetchall()
    q=set(query.casefold().split()); scores=[]
    for id,name,brand,category,pop,aliases in rows:
        text=' '.join((name,brand,category,aliases or '')).casefold(); matches=sum(word in text for word in q)
        if q and matches==0: continue
        # popularity is a bounded tie-breaker; this is a lexical baseline, not embeddings.
        score=matches*10 + int(category in preferred_categories)*3 + min(pop,1000)/1000
        scores.append({'id':id,'name':name,'brand':brand,'category':category,'synthetic_sales_count':pop,'score':score})
    return sorted(scores,key=lambda x:(-x['score'],x['id']))[:limit]
