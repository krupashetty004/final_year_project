"""Research-only generic object + CLIP smoke. No weights or fixture images committed."""
import argparse
import hashlib
import json
import os
from pathlib import Path
from time import monotonic
import urllib.request

YOLO_URL='https://github.com/ultralytics/assets/releases/download/v8.3.0/yolov8n.pt'
CLIP_REPO='Xenova/clip-vit-base-patch32'
CLIP_FILE='onnx/vision_model.onnx'

def digest(path):
    with Path(path).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def acquire(root):
    from huggingface_hub import model_info,hf_hub_download
    # Explicit acquisition from upstream only. YOLOv8 research use under AGPL-3.0;
    # review license obligations before distribution or deployment.
    root.mkdir(parents=True,exist_ok=False)
    yolo=root/'yolov8n.pt'
    urllib.request.urlretrieve(YOLO_URL,yolo)
    revision=model_info(CLIP_REPO,token=False).sha
    if not revision or len(revision)!=40:raise RuntimeError('Immutable CLIP revision unavailable')
    clip=Path(hf_hub_download(CLIP_REPO,CLIP_FILE,revision=revision,local_dir=root,token=False))
    provenance={'yolo_url':YOLO_URL,'yolo_sha256':digest(yolo),'clip_repo':CLIP_REPO,'clip_revision':revision,'clip_sha256':digest(clip)}
    (root/'provenance.json').write_text(json.dumps(provenance,indent=2))
    print(json.dumps(provenance))

def verify(root):
    os.environ['HF_HUB_OFFLINE']='1'
    os.environ['VISION_YOLO_WEIGHTS']=str(root/'yolov8n.pt')
    os.environ['VISION_CLIP_ONNX']=str(root/CLIP_FILE)
    os.environ['YOLO_CONFIG_DIR']=str(root/'ultralytics-config')
    os.environ['YOLO_AUTOINSTALL']='false'
    from skimage import data
    import numpy as np
    import cv2
    from fastapi.testclient import TestClient
    from pipeline import detector
    from main import app
    provenance=json.loads((root/'provenance.json').read_text())
    assert digest(root/'yolov8n.pt')==provenance['yolo_sha256']
    assert digest(root/CLIP_FILE)==provenance['clip_sha256']
    client=TestClient(app)
    def image_bytes(rgb):
        ok,encoded=cv2.imencode('.png',cv2.cvtColor(rgb,cv2.COLOR_RGB2BGR))
        assert ok
        return encoded.tobytes()
    source=image_bytes(data.coffee())
    headers={'Content-Type':'image/png'}
    t=monotonic()
    response=client.post('/internal/features',content=source,headers=headers)
    assert response.status_code==200,response.text[:400]
    scanned=response.json()
    assert scanned['detector_count']>0 and scanned['detections'],'No generic object found'
    for d in scanned['detections']:
        assert len(d['embedding'])==512 and np.isfinite(d['embedding']).all()
        assert abs(np.linalg.norm(d['embedding'])-1)<.001
        assert d['embedding_model']==provenance['clip_sha256']
        assert all(0<=v<=1 for v in d['bbox'])
        assert d['bbox'][0]<d['bbox'][2] and d['bbox'][1]<d['bbox'][3]
    scan_ms=round((monotonic()-t)*1000,2)
    def ref(content):
        r=client.post('/internal/reference',content=content,headers=headers)
        assert r.status_code==200,r.text[:400]
        d=r.json()['detections'][0]
        assert d['embedding_model']==provenance['clip_sha256']
        return np.asarray(d['embedding'])
    first=ref(source);again=ref(source)
    other=ref(image_bytes(np.repeat(data.camera()[:,:,None],3,axis=2)))
    same=float(first@again);different=float(first@other)
    assert same>.999 and same>different
    names=detector().names
    report={'scope':'Generic COCO detection and same-image CLIP integration smoke, not SKU recognition or independent accuracy evaluation',
        'fixture':'scikit-image data.coffee and data.camera','provenance':provenance,
        'detector_count':scanned['detector_count'],'classes':[names[d['detector_class']] for d in scanned['detections']],
        'scan_ms':scan_ms,'embedding_dimension':512,'same_image_cosine':same,'different_image_cosine':different}
    (root/'visual-report.json').write_text(json.dumps(report,indent=2)+'\n')
    print('Verified real generic detector crops and CLIP ONNX embeddings through vision HTTP handlers.')
    print(json.dumps(report))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--work-dir',required=True,type=Path);p.add_argument('--acquire',action='store_true');a=p.parse_args()
    (acquire if a.acquire else verify)(a.work_dir.resolve())
