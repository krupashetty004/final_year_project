"""Live store-scoped catalogue retrieval and conservative multimodal fusion."""
import math
import re
import unicodedata
from collections import defaultdict
from uuid import UUID
from sqlalchemy import text
from pydantic import BaseModel,Field,model_validator
from typing import Any
from .pack_evidence import guarded_score

class Feature(BaseModel):
    bbox:list[float]=Field(min_length=4,max_length=4)
    detector_class:int|None=None
    detector_confidence:float|None=Field(default=None,ge=0,le=1,allow_inf_nan=False)
    ocr_text:str=Field(default='',max_length=2000)
    barcodes:list[str]=Field(default_factory=list,max_length=10)
    embedding:list[float]|None=None
    embedding_model:str|None=None
    warnings:list[str]=Field(default_factory=list,max_length=10)
    @model_validator(mode='after')
    def validate_feature(self):
        x1,y1,x2,y2=self.bbox
        if not (0<=x1<x2<=1 and 0<=y1<y2<=1):raise ValueError('Invalid normalized box')
        if self.embedding is not None:
            if len(self.embedding)!=512 or not all(math.isfinite(x) for x in self.embedding):
                raise ValueError('Expected finite 512-dimensional vector')
            norm=math.sqrt(sum(x*x for x in self.embedding))
            if not .99<=norm<=1.01 or not re.fullmatch('[a-f0-9]{64}',self.embedding_model or ''):
                raise ValueError('Invalid model fingerprint or vector norm')
        elif self.embedding_model is not None:raise ValueError('Missing embedding')
        if any(len(x)>64 for x in self.barcodes):raise ValueError('Barcode too long')
        return self

class FeatureResponse(BaseModel):
    width:int=Field(gt=0,le=16000000)
    height:int=Field(gt=0,le=16000000)
    detections:list[Feature]=Field(max_length=8)
    truncated:bool
    detector_count:int=Field(ge=0,le=50)
    detector_model:str|None=None
    preview_b64:str|None=Field(default=None,max_length=533336)

def tokens(value):
    # Include Indic combining marks, preserve digits for pack sizes.
    cleaned=''.join(c if c.isalnum() or unicodedata.category(c).startswith('M') else ' '
                    for c in unicodedata.normalize('NFKC',value).casefold())
    return set(cleaned.split())

def vector_literal(vector):
    return '['+','.join(format(x,'.9g') for x in vector)+']'

def fuse(catalogue,feature,visual,top_k=5):
    query=tokens(feature.ocr_text);codes=set(feature.barcodes)
    candidates=[]
    exact_ids={str(r['id']) for r in catalogue if r['barcode'] and r['barcode'] in codes}
    for r in catalogue:
        pid=str(r['id'])
        match=pid in exact_ids
        terms=tokens(' '.join([r['name'],r['brand'],r['aliases'] or '']))
        lexical=len(query&terms)/len(query|terms) if query and terms else 0.
        similarity=max(0.,min(1.,float(visual.get(pid,0.))))
        score=1. if match else .45*lexical+.55*similarity
        score,pack_conflict=guarded_score(score,match,feature.ocr_text,r['name'])
        if score>0:
            candidates.append({'product_id':pid,'name':r['name'],'brand':r['brand'],
                'unit_type':r['unit_type'],'inventory_id':str(r['inventory_id']),
                'score':round(score,5),'barcode_match':match,'pack_conflict':pack_conflict,'text_score':round(lexical,5),
                'visual_score':round(similarity,5)})
    candidates.sort(key=lambda c:(-c['score'],c['product_id']))
    best=candidates[:top_k]
    margin=best[0]['score']-best[1]['score'] if len(best)>1 else (best[0]['score'] if best else 0)
    # Exact duplicate barcodes and near ties stay unknown. Thresholds are uncalibrated.
    contradictory=any(c['barcode_match'] and c['pack_conflict'] for c in candidates)
    unknown=not best or len(exact_ids)>1 or contradictory or (bool(best) and best[0]['pack_conflict']) or (not exact_ids and (best[0]['score']<.55 or margin<.08))
    return {'bbox':feature.bbox,'detector_class':feature.detector_class,
        'detector_confidence':feature.detector_confidence,'ocr_text':feature.ocr_text,
        'barcodes':feature.barcodes,'candidates':best,'unknown':unknown,
        'requires_merchant_confirmation':True,'warnings':(feature.warnings+(['Explicit package-size conflict; verify physical SKU.'] if contradictory or any(c['pack_conflict'] for c in best) else []))[:11],
        'score_type':'uncalibrated heuristic, not probability'}

CATALOGUE_SQL="""SELECT p.id,p.name,p.brand,p.barcode,p.unit_type,i.id AS inventory_id,
    coalesce((SELECT string_agg(a.alias_text,' ' ORDER BY a.id) FROM public.product_aliases a
       WHERE a.product_id=p.id),'') AS aliases
    FROM public.store_inventory i JOIN public.products p ON p.id=i.product_id
    WHERE i.store_id=:store ORDER BY p.id LIMIT 5001"""

def match_live(db,store_id,response):
    catalogue=db.execute(text(CATALOGUE_SQL),{'store':store_id}).mappings().all()
    if len(catalogue)>5000:raise ValueError('Catalogue exceeds matching limit; narrow scope')
    detections=[]
    for feature in response.detections:
        visual={}
        if feature.embedding is not None:
            # Exact cosine search on small store catalogues. Filter model hash before similarity.
            rows=db.execute(text("""SELECT pi.product_id,MAX(1-(pi.embedding OPERATOR(public.<=>)
                CAST(:vector AS public.vector))) AS similarity
                FROM public.product_images pi JOIN public.store_inventory i ON i.product_id=pi.product_id
                WHERE i.store_id=:store AND (pi.store_id IS NULL OR pi.store_id=:store)
                AND pi.is_reference AND pi.embedding IS NOT NULL AND pi.embedding_model=:model
                GROUP BY pi.product_id ORDER BY similarity DESC,pi.product_id LIMIT 30"""),
                {'vector':vector_literal(feature.embedding),'store':store_id,'model':feature.embedding_model}).mappings().all()
            visual={str(r['product_id']):r['similarity'] for r in rows if r['similarity'] is not None and math.isfinite(r['similarity'])}
        detections.append(fuse(catalogue,feature,visual))
    return {'width':response.width,'height':response.height,'detections':detections,
        'truncated':response.truncated,'detector_count':response.detector_count,
        'catalogue_count':len(catalogue),'notice':'Visible generic detections are not physical inventory. No stock changes were made.'}
