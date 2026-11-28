"""Build an opt-in reference index from a labelled, licensed manifest.

Manifest rows: id, name, brand, image_path, licence, source. IDs must correspond
to the chosen catalogue; never assume public images match synthetic SKUs.
"""
import json,sys
from pathlib import Path
import cv2
from pipeline import visual_embedding

manifest=json.loads(Path(sys.argv[1]).read_text(encoding='utf-8'))
output=[]
for item in manifest:
    required=('id','name','brand','image_path','licence','source')
    if any(not item.get(k) for k in required): raise ValueError('manifest missing provenance or identity')
    image=cv2.imread(str(item['image_path']))
    if image is None: raise ValueError('cannot read reference image')
    output.append({'id':item['id'],'name':item['name'],'brand':item['brand'],'aliases':item.get('aliases',[]),'embedding':visual_embedding(image).tolist(),'source':item['source'],'licence':item['licence']})
Path(sys.argv[2]).write_text(json.dumps(output,ensure_ascii=False),encoding='utf-8')
print(f'Generated {len(output)} 512-dimensional reference embeddings')
