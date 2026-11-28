"""Export a read-only development catalogue; no private customer data."""
import json,sqlite3,sys
from pathlib import Path
root=Path(__file__).resolve().parents[2]
output=Path(sys.argv[1]) if len(sys.argv)>1 else root/'ml/artifacts/vision/catalogue.json'
with sqlite3.connect(f'file:{(root/"database/retail_connect.sqlite").as_posix()}?mode=ro',uri=True) as c:
    rows=c.execute('SELECT id,name,brand,barcode FROM products ORDER BY id').fetchall()
    aliases=c.execute('SELECT product_id,alias_text FROM product_aliases ORDER BY product_id,alias_text').fetchall()
by_id={id:{'id':id,'name':name,'brand':brand,'barcode':barcode,'aliases':[]} for id,name,brand,barcode in rows}
for id,alias in aliases:
    if id in by_id: by_id[id]['aliases'].append(alias)
output.parent.mkdir(parents=True,exist_ok=True)
output.write_text(json.dumps(list(by_id.values()),ensure_ascii=False),encoding='utf-8')
print(f'Exported {len(by_id)} synthetic catalogue entries to {output}')
