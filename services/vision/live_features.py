"""Internal feature extraction: local files only, no catalogue or database access."""
import base64
import hashlib
import cv2
import os
from functools import lru_cache
from pathlib import Path
from threading import BoundedSemaphore
import numpy as np
from fastapi import APIRouter,Request,HTTPException
from starlette.concurrency import run_in_threadpool
from pipeline import decode_image,detect,barcode,read_packaging_text,visual_embedding,ModelUnavailable

router=APIRouter()
slot=BoundedSemaphore(1)
MAX_BYTES=8*1024*1024
MAX_CROPS=8

@lru_cache(maxsize=1)
def fingerprint(path):
    # A model hash, rather than dimension alone, establishes embedding compatibility.
    with Path(path).open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()

def preview_jpeg(image):
    # Re-encode decoded pixels: no EXIF or original file metadata retained.
    h,w=image.shape[:2]; scale=min(1.,1200/max(h,w))
    img=cv2.resize(image,(max(1,round(w*scale)),max(1,round(h*scale)))) if scale<1 else image
    for quality in (80,60,40,20):
        ok,encoded=cv2.imencode('.jpg',img,[cv2.IMWRITE_JPEG_QUALITY,quality])
        if ok and len(encoded)<=400000:return base64.b64encode(encoded.tobytes()).decode('ascii')
    raise ValueError('Cannot encode bounded preview')

def features(data,reference=False):
    if not slot.acquire(blocking=False):raise HTTPException(429,'Vision worker busy')
    try:
        image=decode_image(data)
        h,w=image.shape[:2]
        boxes=[{'box':[0,0,w,h],'detector_class':None,'detector_confidence':None}] if reference else detect(image)
        result=[]
        for box in boxes[:MAX_CROPS]:
            x1,y1,x2,y2=box['box']
            crop=image[y1:y2,x1:x2]
            if crop.size==0:continue
            warnings=[];ocr=[];vector=None;model=None;codes=[]
            try:codes=barcode(crop)
            except Exception:warnings.append('Barcode decoder unavailable')
            try:ocr=read_packaging_text(crop)
            except (ModelUnavailable,ValueError):warnings.append('OCR unavailable for crop')
            # Only the fingerprinted ONNX encoder is enabled for live matching.
            path=os.getenv('VISION_CLIP_ONNX','')
            if path:
                try:
                    v=np.asarray(visual_embedding(crop),dtype=float)
                    if v.shape!=(512,) or not np.isfinite(v).all():raise ValueError('Invalid vector')
                    vector=v.tolist();model=fingerprint(path)
                except Exception:warnings.append('Visual embedding unavailable for crop')
            else:warnings.append('Configure local CLIP ONNX for visual retrieval')
            result.append({'bbox':[x1/w,y1/h,x2/w,y2/h],
                'detector_class':box['detector_class'],'detector_confidence':box['detector_confidence'],
                'ocr_text':' '.join(ocr)[:2000],'barcodes':[c['value'][:64] for c in codes[:10]],
                'embedding':vector,'embedding_model':model,'warnings':warnings})
        return {'width':w,'height':h,'detections':result,'truncated':len(boxes)>MAX_CROPS,
            'preview_b64':preview_jpeg(image),'detector_count':len(boxes),'detector_model':'configured local YOLO' if not reference else None}
    except ModelUnavailable as e:raise HTTPException(503,str(e)) from e
    except (ValueError,OSError) as e:raise HTTPException(422,'Invalid image or model configuration') from e
    finally:slot.release()

async def read_image(request):
    # Internal worker is not a public upload service. Bind to loopback for local demo.
    if request.headers.get('content-type','').split(';')[0] not in ('image/jpeg','image/png','image/webp'):
        raise HTTPException(415,'JPEG, PNG or WebP required')
    data=bytearray()
    async for chunk in request.stream():
        if len(data)+len(chunk)>MAX_BYTES:raise HTTPException(413,'Image exceeds 8 MiB')
        data.extend(chunk)
    if not data:raise HTTPException(422,'Empty image')
    return bytes(data)

@router.post('/internal/features')
async def extract(request:Request):
    return await run_in_threadpool(features,await read_image(request))

@router.post('/internal/reference')
async def reference(request:Request):
    return await run_in_threadpool(features,await read_image(request),True)

@router.post('/internal/list-ocr')
async def list_ocr(request:Request,language:str='en'):
    from typing import Any
    import shutil
    import subprocess
    langs={'en':'eng','kn':'kan+eng','hi':'hin+eng','te':'tel+eng'}
    if language not in langs:raise HTTPException(422,'Unsupported OCR language')
    data=await read_image(request)
    def recognize():
        if not slot.acquire(blocking=False):raise HTTPException(429,'Vision worker busy')
        try:
            image=decode_image(data)
            executable=os.getenv('VISION_TESSERACT') or shutil.which('tesseract')
            if not executable or not Path(executable).is_file():raise HTTPException(503,'Local Tesseract unavailable')
            gray=cv2.cvtColor(image,cv2.COLOR_BGR2GRAY)
            h,w=gray.shape;scale=min(1.,2400/max(h,w))
            if scale<1:gray=cv2.resize(gray,(max(1,round(w*scale)),max(1,round(h*scale))))
            ok,encoded=cv2.imencode('.png',gray)
            if not ok:raise HTTPException(422,'Invalid list image')
            r=subprocess.run([executable,'stdin','stdout','-l',langs[language],'--psm','6'],
                input=encoded.tobytes(),capture_output=True,timeout=20,check=True)
            result=r.stdout.decode('utf-8',errors='replace').strip()
            if not result or len(result)>2000:raise HTTPException(422,'No usable list text or list too long')
            return {'text':result}
        except (OSError,subprocess.SubprocessError):raise HTTPException(503,'OCR model or language pack unavailable')
        except ValueError:raise HTTPException(422,'Invalid image')
        finally:slot.release()
    return await run_in_threadpool(recognize)
