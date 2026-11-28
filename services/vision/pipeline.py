"""Inference components. Models are loaded only from explicitly configured local paths.

Shelf detections represent visible objects, not sellable stock counts. The COCO
checkpoint is a generic detector and is not an exact SKU recognizer.
"""
from functools import lru_cache
from pathlib import Path
import json
import os
from io import BytesIO
from PIL import Image, UnidentifiedImageError
import re
import subprocess
import shutil
from threading import Lock
import cv2
import numpy as np


class ModelUnavailable(RuntimeError): pass

_NET_LOCK = Lock()


def decode_image(content: bytes):
    if len(content) > 8*1024*1024: raise ValueError('image exceeds 8 MiB')
    try:
        with Image.open(BytesIO(content)) as header:
            if header.format not in ('JPEG','PNG','WEBP') or header.width * header.height > 16_000_000:
                raise ValueError('invalid image dimensions or format')
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as e:
        raise ValueError('invalid image') from e
    array = np.frombuffer(content, dtype=np.uint8)
    image = cv2.imdecode(array, cv2.IMREAD_COLOR)
    if image is None or image.ndim != 3: raise ValueError('invalid image')
    h,w=image.shape[:2]
    if h*w > 16_000_000 or min(h,w)<8: raise ValueError('invalid image dimensions')
    return image


@lru_cache(maxsize=1)
def detector():
    path=os.getenv('VISION_YOLO_WEIGHTS','')
    if not path or not Path(path).is_file(): raise ModelUnavailable('VISION_YOLO_WEIGHTS must point to a local YOLO checkpoint')
    if path.lower().endswith('.onnx'):
        return cv2.dnn.readNetFromONNX(path)
    try:
        from ultralytics import YOLO
        return YOLO(path)
    except ImportError as e: raise ModelUnavailable('ultralytics and its runtime are not installed') from e


@lru_cache(maxsize=1)
def ocr_reader():
    try:
        import easyocr
        folder=os.getenv('EASYOCR_MODEL_STORAGE_DIRECTORY','')
        if not folder: raise ModelUnavailable('EASYOCR_MODEL_STORAGE_DIRECTORY must point to local weights')
        return easyocr.Reader(['en'],gpu=False,model_storage_directory=folder,download_enabled=False,verbose=False)
    except ImportError as e: raise ModelUnavailable('EasyOCR is not installed') from e


@lru_cache(maxsize=1)
def clip_model():
    folder=os.getenv('VISION_CLIP_MODEL_DIR','')
    if not folder or not Path(folder).is_dir(): raise ModelUnavailable('VISION_CLIP_MODEL_DIR must point to local CLIP weights')
    try:
        from transformers import CLIPModel, CLIPProcessor
        import torch
        model=CLIPModel.from_pretrained(folder,local_files_only=True).eval()
        processor=CLIPProcessor.from_pretrained(folder,local_files_only=True)
        return model,processor,torch
    except ImportError as e: raise ModelUnavailable('CLIP dependencies are not installed') from e


@lru_cache(maxsize=1)
def clip_onnx():
    path=os.getenv('VISION_CLIP_ONNX','')
    if not path or not Path(path).is_file(): raise ModelUnavailable('VISION_CLIP_ONNX must point to local weights')
    try:
        import onnxruntime as ort
        return ort.InferenceSession(path,providers=['CPUExecutionProvider'])
    except ImportError as e: raise ModelUnavailable('onnxruntime is not installed') from e


def visual_embedding(crop):
    if os.getenv('VISION_CLIP_ONNX'):
        from PIL import Image
        im=Image.fromarray(cv2.cvtColor(crop,cv2.COLOR_BGR2RGB))
        width,height=im.size; ratio=224/min(width,height)
        im=im.resize((round(width*ratio),round(height*ratio)),resample=Image.Resampling.BICUBIC)
        x=(im.width-224)//2; y=(im.height-224)//2
        rgb=np.asarray(im.crop((x,y,x+224,y+224)),dtype=np.float32)/255.0
        rgb=(rgb-np.array([0.48145466,0.4578275,0.40821073],dtype=np.float32))/np.array([0.26862954,0.26130258,0.27577711],dtype=np.float32)
        tensor=np.transpose(rgb,(2,0,1))[None,:,:,:]
        session=clip_onnx()
        outputs=session.get_outputs()
        projected=next((o.name for o in outputs if o.name=='image_embeds'),None)
        # Existing local exported encoders expose a single projected output.
        # Reject ambiguous multi-output models rather than using hidden states.
        if projected is None:
            if len(outputs)!=1:raise ValueError('CLIP projected image output unavailable')
            projected=outputs[0].name
        vector=np.asarray(session.run([projected],{session.get_inputs()[0].name:tensor})[0]).reshape(-1).astype(float)
        if vector.shape != (512,): raise ValueError('CLIP output must be 512-dimensional')
        norm=np.linalg.norm(vector)
        if not np.isfinite(norm) or norm==0: raise ValueError('invalid visual embedding')
        return vector/norm
    model,processor,torch=clip_model()
    from PIL import Image
    inputs=processor(images=Image.fromarray(cv2.cvtColor(crop,cv2.COLOR_BGR2RGB)),return_tensors='pt')
    with torch.inference_mode(): vector=model.get_image_features(**inputs)
    vector=vector.cpu().numpy().reshape(-1).astype(float)
    norm=np.linalg.norm(vector)
    if not np.isfinite(norm) or norm==0: raise ValueError('invalid visual embedding')
    return vector/norm


def read_packaging_text(crop):
    """Run an explicitly configured or PATH-resolved Tesseract binary, no temp files."""
    executable=os.getenv('VISION_TESSERACT') or shutil.which('tesseract')
    if not executable or not Path(executable).is_file():
        raise ModelUnavailable('Tesseract executable is unavailable')
    ok,encoded=cv2.imencode('.png',crop)
    if not ok: raise ValueError('cannot encode crop')
    try:
        result=subprocess.run([executable,'stdin','stdout','-l','eng','--psm','11'],input=encoded.tobytes(),capture_output=True,timeout=20,check=True)
    except (OSError,subprocess.SubprocessError) as e:
        raise ModelUnavailable('Tesseract inference failed') from e
    return [line.strip() for line in result.stdout.decode('utf-8',errors='replace').splitlines() if line.strip()]


def barcode(crop):
    reader=cv2.barcode.BarcodeDetector()
    try:
        ok,decoded,types,_=reader.detectAndDecodeWithType(crop)
        return [{'value':value,'type':kind} for value,kind in zip(decoded,types) if value] if ok else []
    except cv2.error: return []


def tokens(text): return set(re.findall(r'[a-z0-9]+',text.lower()))


def rank_candidates(catalogue, text='', barcodes=(), embedding=None, top_k=5, threshold=.45):
    """Weighted heuristic scores, not calibrated probabilities; never updates stock."""
    scores=[]; query=tokens(text); codes=set(barcodes)
    for item in catalogue:
        barcode_match=bool(item.get('barcode') and item['barcode'] in codes)
        item_tokens=tokens(' '.join([item.get('name',''),item.get('brand',''),*item.get('aliases',[])]))
        text_score=len(query & item_tokens)/len(query | item_tokens) if query and item_tokens else 0.0
        visual=0.0
        if embedding is not None and item.get('embedding') is not None:
            ref=np.asarray(item['embedding'],dtype=float)
            if ref.shape != embedding.shape: raise ValueError('reference embedding dimension mismatch')
            norm=np.linalg.norm(ref)
            if norm and np.isfinite(norm): visual=max(0.,float(np.dot(embedding,ref/norm)))
        score=1.0 if barcode_match else .5*text_score+.5*visual
        if score>0: scores.append({'product_id':item['id'],'name':item['name'],'score':round(score,4),'barcode_match':barcode_match,'text_score':round(text_score,4),'visual_score':round(visual,4)})
    scores.sort(key=lambda x:(-x['score'],x['product_id']))
    best=scores[:top_k]
    return {'candidates':best,'unknown':not best or best[0]['score']<threshold,'requires_merchant_confirmation':True}


def load_catalogue(path):
    data=json.loads(Path(path).read_text(encoding='utf-8'))
    if not isinstance(data,list): raise ValueError('catalogue must be a list')
    return data


def detect(image):
    model=detector()
    if isinstance(model, cv2.dnn.Net):
        h,w=image.shape[:2]; scale=min(640/w,480/h)
        nw,nh=int(round(w*scale)),int(round(h*scale))
        resized=cv2.resize(image,(nw,nh)); left=(640-nw)//2; top=(480-nh)//2
        canvas=np.full((480,640,3),114,dtype=np.uint8); canvas[top:top+nh,left:left+nw]=resized
        blob=cv2.dnn.blobFromImage(canvas,1/255.0,(640,480),swapRB=True,crop=False)
        with _NET_LOCK:
            model.setInput(blob); raw=model.forward()
        if raw.ndim!=3 or raw.shape[1]!=84: raise ValueError('unsupported ONNX output shape')
        candidates=raw[0].T; boxes=[]; scores=[]; classes=[]
        for row in candidates:
            cls=int(np.argmax(row[4:])); score=float(row[4+cls])
            if score<.25: continue
            cx,cy,bw,bh=row[:4]; x1=max(0,int((cx-bw/2-left)/scale)); y1=max(0,int((cy-bh/2-top)/scale))
            x2=min(w,int((cx+bw/2-left)/scale)); y2=min(h,int((cy+bh/2-top)/scale))
            if x2>x1 and y2>y1: boxes.append([x1,y1,x2-x1,y2-y1]); scores.append(score); classes.append(cls)
        if not boxes: return []
        selected=cv2.dnn.NMSBoxesBatched(boxes,scores,classes,.25,.45)
        out=[]
        for idx in np.asarray(selected).reshape(-1)[:50]:
            x,y,bw,bh=boxes[int(idx)]; out.append({'box':[x,y,x+bw,y+bh],'detector_confidence':scores[int(idx)],'detector_class':classes[int(idx)]})
        return out
    result=model.predict(source=image,conf=.25,device='cpu',verbose=False,max_det=50)[0]
    h,w=image.shape[:2]; detections=[]
    for box in result.boxes:
        x1,y1,x2,y2=map(int,box.xyxy[0].tolist()); x1=max(0,x1); y1=max(0,y1); x2=min(w,x2); y2=min(h,y2)
        if x2>x1 and y2>y1:
            detections.append({'box':[x1,y1,x2,y2],'detector_confidence':float(box.conf[0]),'detector_class':int(box.cls[0])})
    return detections
