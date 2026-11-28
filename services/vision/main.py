from datetime import datetime, timezone
import os
from pathlib import Path
from fastapi import FastAPI, File, HTTPException, UploadFile
from pydantic import BaseModel, Field
from pipeline import ModelUnavailable, barcode, decode_image, detect, load_catalogue, read_packaging_text, rank_candidates, visual_embedding

from live_features import router as live_features_router

app=FastAPI(title='AI Powered Retail Connect - Vision Service',version='0.2.0')

app.include_router(live_features_router)

class ReviewDecision(BaseModel):
    detection_id: str = Field(min_length=1,max_length=100)
    confirmed_product_id: str | None = Field(default=None,max_length=100)
    corrected: bool
    notes: str = Field(default='',max_length=500)

@app.get('/health')
def health():
    detector_path=os.getenv('VISION_YOLO_WEIGHTS','')
    return {'status':'ok','service':'retail-connect-vision','detector_configured':bool(detector_path and Path(detector_path).is_file()),'inference_verified':False,'timestamp_utc':datetime.now(timezone.utc)}

@app.post('/inference')
async def infer(file: UploadFile = File(...)):
    if file.content_type not in ('image/jpeg','image/png','image/webp'): raise HTTPException(415,'JPEG, PNG or WebP required')
    content=await file.read(8*1024*1024+1)
    try:
        image=decode_image(content); boxes=detect(image)
        catalogue_path=os.getenv('VISION_REFERENCE_CATALOGUE','')
        catalogue=load_catalogue(catalogue_path) if catalogue_path else []
        output=[]
        for box in boxes:
            x1,y1,x2,y2=box['box']; crop=image[y1:y2,x1:x2]; code=barcode(crop)
            ocr=[]; warnings=[]; vector=None
            try: ocr=read_packaging_text(crop)
            except ModelUnavailable as e: warnings.append(str(e))
            try: vector=visual_embedding(crop)
            except ModelUnavailable as e: warnings.append(str(e))
            threshold=float(os.getenv('VISION_MATCH_THRESHOLD','0.45')); top_k=int(os.getenv('VISION_TOP_K','5'))
            if not 0 <= threshold <= 1 or not 1 <= top_k <= 20: raise ValueError('invalid match configuration')
            match=rank_candidates(catalogue,' '.join(ocr),[c['value'] for c in code],vector,top_k,threshold)
            output.append({**box,'ocr_text':ocr,'barcodes':code,**match,'warnings':warnings})
        return {'detections':output,'notice':'Visible generic detections are not inventory counts. Merchant review is required.','catalogue_configured':bool(catalogue_path)}
    except ModelUnavailable as e: raise HTTPException(503,str(e)) from e
    except (ValueError, OSError) as e: raise HTTPException(422,'Invalid image or catalogue configuration') from e
