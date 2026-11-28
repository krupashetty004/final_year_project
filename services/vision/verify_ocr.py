"""Real Tesseract OCR and image decoding through local vision HTTP handlers.
Printed synthetic fixture, not SKU detector, handwritten OCR or CLIP accuracy evidence.
"""
import json
import os
from pathlib import Path
from time import monotonic
import base64
import cv2
import numpy as np
from fastapi.testclient import TestClient
from main import app

def image(lines):
    canvas=np.full((len(lines)*110+80,1000,3),255,dtype=np.uint8)
    for i,line in enumerate(lines):
        cv2.putText(canvas,line,(40,100+i*110),cv2.FONT_HERSHEY_SIMPLEX,2,(0,0,0),3,cv2.LINE_AA)
    ok,encoded=cv2.imencode('.png',canvas)
    assert ok
    return encoded.tobytes()

def main():
    # Explicitly test OCR-only mode, no weights or detector faked.
    os.environ.pop('VISION_CLIP_ONNX',None)
    os.environ.pop('VISION_YOLO_WEIGHTS',None)
    client=TestClient(app)
    headers={'Content-Type':'image/png'}
    start=monotonic()
    r=client.post('/internal/reference',content=image(['BASMATI RICE','1 KG']),headers=headers)
    assert r.status_code==200,r.text
    doc=r.json();assert len(doc['detections'])==1
    d=doc['detections'][0]
    assert 'RICE' in d['ocr_text'].upper()
    assert d['embedding'] is None and d['embedding_model'] is None
    assert d['bbox']==[0,0,1,1]
    assert len(base64.b64decode(doc['preview_b64']))<=400000
    reference_ms=round((monotonic()-start)*1000,2)
    start=monotonic()
    r=client.post('/internal/list-ocr?language=en',content=image(['2 kg rice','1 litre oil']),headers=headers)
    assert r.status_code==200,r.text
    recognized=r.json()['text']
    assert 'rice' in recognized.lower() and 'oil' in recognized.lower()
    list_ms=round((monotonic()-start)*1000,2)
    assert client.post('/internal/reference',content=b'not an image',headers=headers).status_code==422
    assert client.post('/internal/reference',content=b'x',headers={'Content-Type':'text/plain'}).status_code==415
    assert client.post('/internal/features',content=image(['RICE']),headers=headers).status_code==503
    report={'scope':'Synthetic printed English image fixture, actual Tesseract OCR, not SKU recognition or handwriting evaluation',
      'packaging_text':d['ocr_text'],'list_text':recognized,'reference_latency_ms':reference_ms,
      'list_latency_ms':list_ms,'missing_detector_status':503,'embedding_available':False}
    Path(os.environ['VISION_REPORT_PATH']).write_text(json.dumps(report,indent=2)+'\n')
    print('Verified actual OCR worker reference and list routes, sanitized preview, malformed input and missing-model behavior.')
    print(json.dumps(report))
if __name__=='__main__':main()
