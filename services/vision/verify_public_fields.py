"""Bounded external academic pilots; no source images or transcripts are redistributed."""
import argparse
import csv
import hashlib
import io
import json
import os
import random
from collections import defaultdict
from pathlib import Path
from time import monotonic
from urllib.parse import quote
from urllib.request import Request,urlopen

GROCERY='marcusklasson/GroceryStoreDataset'
REV='fc80ba90f803d79d0383df52c5a4ac5de99ff6fc'
IAM='Teklia/IAM-line'
SEED=32


def fetch(relative,limit=8*1024*1024):
    url=f'https://raw.githubusercontent.com/{GROCERY}/{REV}/dataset/'+quote(relative,safe='/')
    with urlopen(Request(url,headers={'User-Agent':'RetailConnect academic pilot'}),timeout=45) as r:
        data=r.read(limit+1)
    if not data or len(data)>limit:raise ValueError('Public file exceeds pilot bound')
    return data


def sha(data):
    return hashlib.sha256(data).hexdigest()


def handwriting(root):
    from huggingface_hub import dataset_info,hf_hub_download
    import pyarrow.parquet as pq
    from fastapi.testclient import TestClient
    from PIL import Image
    from main import app
    from app.modules.language.public_metrics import normalize_text,edit_distance
    ref='refs/convert/parquet'
    revision=dataset_info(IAM,revision=ref,token=False).sha
    if not revision or len(revision)!=40:raise ValueError('Immutable handwriting shard revision unavailable')
    path=Path(hf_hub_download(IAM,'default/test/0000.parquet',repo_type='dataset',revision=revision,token=False,cache_dir=root/'hf-cache'))
    if path.stat().st_size>120*1024*1024:raise ValueError('Handwriting shard exceeds pilot bound')
    table=pq.read_table(path,columns=['image','text'])
    indices=list(range(table.num_rows));random.Random(SEED).shuffle(indices)
    samples=[];seen=set();counts={'words':0,'word_errors':0,'chars':0,'char_errors':0,'failures':0}
    client=TestClient(app)
    for i in indices:
        row=table.slice(i,1).to_pylist()[0];text=normalize_text(row['text'])
        raw=row['image']['bytes']
        if not raw or not text or sha(raw) in seen:continue
        digest=sha(raw);seen.add(digest)
        with Image.open(io.BytesIO(raw)) as img:
            out=io.BytesIO();img.convert('RGB').save(out,format='PNG');data=out.getvalue()
        started=monotonic()
        r=client.post('/internal/list-ocr?language=en',content=data,headers={'Content-Type':'image/png'})
        elapsed=monotonic()-started
        if r.status_code not in (200,422):raise RuntimeError('OCR runtime unavailable: '+str(r.status_code))
        hyp=normalize_text(r.json()['text']) if r.status_code==200 else ''
        a,b=text.replace(' ',''),hyp.replace(' ','')
        counts['words']+=len(text.split());counts['word_errors']+=edit_distance(text.split(),hyp.split())
        counts['chars']+=len(a);counts['char_errors']+=edit_distance(a,b);counts['failures']+=int(r.status_code!=200)
        samples.append({'row_index':i,'image_sha256':digest,'seconds':elapsed})
        if len(samples)==32:break
    if len(samples)!=32:raise ValueError('Insufficient distinct handwriting samples')
    with path.open('rb') as f:shard=hashlib.file_digest(f,'sha256').hexdigest()
    return {'scope':'General English handwritten lines, not multilingual grocery-list accuracy; no project training. Upstream pretraining overlap unknown.','source':IAM,'source_revision':revision,'source_split':'test','shard_sha256':shard,
      'terms':'Original IAM non-commercial research only: https://fki.tic.heia-fr.ch/databases/iam-handwriting-database','seed':SEED,
      'model':'Tesseract English through actual list OCR HTTP route','sample_count':len(samples),'samples':samples,
      **counts,'wer':counts['word_errors']/counts['words'],'cer_no_spaces':counts['char_errors']/counts['chars'],
      'mean_latency_s':sum(x['seconds'] for x in samples)/len(samples)}


def grocery(root):
    from huggingface_hub import hf_hub_download,model_info
    from pipeline import decode_image,visual_embedding,read_packaging_text,rank_candidates
    import numpy as np
    model='Xenova/clip-vit-base-patch32';revision=model_info(model,token=False).sha
    if not revision or len(revision)!=40:raise ValueError('Immutable model revision unavailable')
    weights=Path(hf_hub_download(model,'onnx/vision_model.onnx',revision=revision,token=False,cache_dir=root/'hf-cache'))
    os.environ['VISION_CLIP_ONNX']=str(weights)
    names={int(r['Class ID (int)']):r['Class Name (str)'].replace('-',' ') for r in csv.DictReader(io.StringIO(fetch('classes.csv').decode('utf-8-sig')))}
    def split(name):
        groups=defaultdict(list)
        for row in csv.reader(io.StringIO(fetch(name+'.txt').decode('utf-8-sig'))):
            if len(row)==3:
                path,label,_=row
                if not path.startswith(name+'/') or '..' in Path(path).parts:raise ValueError('Unexpected split path')
                groups[int(label)].append(path)
        return groups
    train,test=split('train'),split('test');rng=random.Random(SEED)
    classes=rng.sample(sorted(k for k in train.keys() & test.keys() if len(test[k])>=2),8)
    catalogue=[];queries=[];provenance=[];seen=set()
    def get(path,label,kind):
        raw=fetch(path);digest=sha(raw)
        if digest in seen:raise ValueError('Duplicate image across reference and test splits')
        seen.add(digest);provenance.append({'path':path,'label':label,'split':kind,'sha256':digest})
        return decode_image(raw)
    for k in classes:
        path=rng.choice(sorted(train[k]))
        v=visual_embedding(get(path,k,'reference'))
        catalogue.append({'id':str(k),'name':names[k],'embedding':v.tolist()})
        for path in rng.sample(sorted(test[k]),2):queries.append((k,path))
    counts={m:{'top1':0,'top5':0,'unknown':0} for m in ('visual_only','visual_ocr')}
    for k,path in queries:
        crop=get(path,k,'test');v=visual_embedding(crop);text=' '.join(read_packaging_text(crop))
        for mode,ocr in [('visual_only',''),('visual_ocr',text)]:
            result=rank_candidates(catalogue,ocr,(),v,5,.45)
            ranked=[r['product_id'] for r in result['candidates']]
            counts[mode]['top1']+=int(bool(ranked) and ranked[0]==str(k));counts[mode]['top5']+=int(str(k) in ranked);counts[mode]['unknown']+=int(result['unknown'])
    with weights.open('rb') as f:weight_sha=hashlib.file_digest(f,'sha256').hexdigest()
    return {'scope':'Eight-class closed-set whole-image grocery recognition pilot; one separate train image per class and two test images per class. Not shelf detection, Indian SKU accuracy or calibrated confidence. Repository MIT license; natural images only, no image redistribution.','source':GROCERY,'revision':REV,'model':model,'model_revision':revision,'model_sha256':weight_sha,'seed':SEED,'reference_count':len(catalogue),'test_count':len(queries),'images':provenance,
      'metrics':{m:{**c,'top1_rate':c['top1']/len(queries),'top5_rate':c['top5']/len(queries)} for m,c in counts.items()}}


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('mode',choices=('handwriting','grocery'));p.add_argument('--work-dir',type=Path,required=True);a=p.parse_args()
    root=a.work_dir.resolve();root.mkdir(parents=True,exist_ok=True)
    report=(handwriting if a.mode=='handwriting' else grocery)(root)
    (root/'report.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print('PUBLIC_FIELD_REPORT '+json.dumps(report))
