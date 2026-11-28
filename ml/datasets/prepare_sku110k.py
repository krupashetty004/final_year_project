"""Convert already acquired SKU-110K CSV annotations to YOLO labels.

Run on a fresh extracted dataset directory. No download, deletion, image copying,
or synthetic annotations. Retains official train/val/test splits.
"""
import argparse,csv
from pathlib import Path
from collections import defaultdict
from PIL import Image

def convert(root):
    root=Path(root).resolve(); seen={}; results={}
    if (root/'labels').exists() or any((root/f'{s}.txt').exists() for s in ('train','val','test')) or (root/'dataset.yaml').exists():
        raise FileExistsError('output files already exist; use a fresh extracted dataset directory')
    for split in ('train','val','test'):
        source=root/'annotations'/f'annotations_{split}.csv'; records=defaultdict(list)
        with source.open(newline='',encoding='utf-8') as f:
            for row in csv.reader(f):
                if len(row)!=8: raise ValueError(f'invalid annotation row in {source}')
                name,x1,y1,x2,y2,_,w,h=row
                if Path(name).name!=name: raise ValueError('unsafe image path')
                x1,y1,x2,y2,w,h=map(float,(x1,y1,x2,y2,w,h))
                if not (w>0 and h>0 and 0<=x1<x2<=w and 0<=y1<y2<=h): raise ValueError(f'invalid box: {name}')
                records[name].append(f'0 {(x1+x2)/(2*w):.8f} {(y1+y2)/(2*h):.8f} {(x2-x1)/w:.8f} {(y2-y1)/h:.8f}')
        for name in records:
            if name in seen: raise ValueError(f'image appears in multiple splits: {name}')
            seen[name]=split
            image=root/'images'/name
            with Image.open(image) as im: im.verify()
        labels=root/'labels'; labels.mkdir(exist_ok=True)
        for name,boxes in records.items(): (labels/(Path(name).stem+'.txt')).write_text('\n'.join(boxes)+'\n',encoding='utf-8')
        (root/f'{split}.txt').write_text(''.join(f'./images/{name}\n' for name in sorted(records)),encoding='utf-8')
        results[split]={'images':len(records),'boxes':sum(map(len,records.values()))}
    (root/'dataset.yaml').write_text(f'path: {root.as_posix()}\ntrain: train.txt\nval: val.txt\ntest: test.txt\nnames:\n  0: object\n',encoding='utf-8')
    print(results)

if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('dataset_root'); convert(p.parse_args().dataset_root)
