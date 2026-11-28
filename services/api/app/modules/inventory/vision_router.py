"""Authorized vision gateway and persistent review endpoints."""
from uuid import UUID
from typing import Literal
from pydantic import BaseModel,Field,model_validator
from fastapi.responses import Response
from app.modules.commerce.router import transact
from app.modules.commerce.service import CommerceError
from . import vision_review as review_service
from threading import BoundedSemaphore
import httpx
from fastapi import APIRouter,Depends,HTTPException,Request
from sqlalchemy import text
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool
from app.core.config import get_settings
from app.database.session import get_db
from app.models.entities import User
from app.modules.auth.router import current_user
from .vision_matching import FeatureResponse,match_live
from .review_metrics import summarize_reviews

router=APIRouter(prefix='/merchant/vision',tags=['inventory vision'])
slot=BoundedSemaphore(1)
MAX_BYTES=8*1024*1024

def authorize(db,user,store_id):
    if user.role not in ('owner','admin'):raise HTTPException(403,'Merchant role required')
    found=db.execute(text("""SELECT id FROM public.stores WHERE id=:id AND (:admin OR owner_id=:owner)"""),
        {'id':store_id,'admin':user.role=='admin','owner':user.id}).scalar_one_or_none()
    if found is None:raise HTTPException(404,'Store not found')

def worker_call(data,content_type,endpoint='/internal/features'):
    if not slot.acquire(blocking=False):raise HTTPException(429,'Vision service busy')
    try:
        url=get_settings().VISION_SERVICE_URL.rstrip('/')+endpoint
        with httpx.Client(timeout=httpx.Timeout(180.,connect=5.),follow_redirects=False,trust_env=False) as client:
            with client.stream('POST',url,content=data,headers={'Content-Type':content_type}) as response:
                if response.status_code!=200:
                    code=response.status_code if response.status_code in (413,415,422,429,503) else 503
                    raise HTTPException(code,'Local vision worker could not process the image')
                result=bytearray()
                for chunk in response.iter_bytes():
                    if len(result)+len(chunk)>2*1024*1024:raise HTTPException(502,'Vision result too large')
                    result.extend(chunk)
        return FeatureResponse.model_validate_json(bytes(result))
    except httpx.HTTPError as e:raise HTTPException(503,'Local vision service unavailable; use manual inventory') from e
    except ValueError as e:raise HTTPException(502,'Vision service returned invalid features') from e
    finally:slot.release()

async def read_upload(request):
    content_type=request.headers.get('content-type','').split(';')[0]
    if content_type not in ('image/jpeg','image/png','image/webp'):raise HTTPException(415,'JPEG, PNG or WebP required')
    data=bytearray()
    async for chunk in request.stream():
        if len(data)+len(chunk)>MAX_BYTES:raise HTTPException(413,'Image exceeds 8 MiB')
        data.extend(chunk)
    if not data:raise HTTPException(422,'Empty image')
    return bytes(data),content_type

class Review(BaseModel):
    action:Literal['confirmed','corrected','rejected']
    product_id:UUID|None=None
    notes:str=Field(default='',max_length=500)
    @model_validator(mode='after')
    def check(self):
        if (self.action=='rejected')!=(self.product_id is None):
            raise ValueError('Select a product unless rejecting')
        if self.action=='corrected' and not self.notes.strip():
            raise ValueError('Correction reason required')
        return self

@router.post('/stores/{store_id}/scan')
async def scan(store_id:UUID,request:Request,retain_preview:bool=False,user:User=Depends(current_user),db:Session=Depends(get_db)):
    authorize(db,user,store_id)
    data,content_type=await read_upload(request)
    features=await run_in_threadpool(worker_call,data,content_type)
    authorize(db,user,store_id)
    def operation():
        try:result=match_live(db,store_id,features)
        except ValueError as e:raise CommerceError(422,str(e)) from e
        return review_service.persist_scan(db,user,store_id,data,features,result,retain_preview)
    return transact(db,operation)

@router.get('/stores/{store_id}/products')
def products(store_id:UUID,user:User=Depends(current_user),db:Session=Depends(get_db)):
    authorize(db,user,store_id)
    return [dict(r) for r in db.execute(text("""SELECT p.id,p.name,p.brand,p.unit_type,i.id AS inventory_id
      FROM public.store_inventory i JOIN public.products p ON p.id=i.product_id
      WHERE i.store_id=:store ORDER BY p.name LIMIT 5000"""),{'store':store_id}).mappings().all()]

@router.get('/stores/{store_id}/scans')
def scans(store_id:UUID,user:User=Depends(current_user),db:Session=Depends(get_db)):
    authorize(db,user,store_id)
    return [dict(r) for r in db.execute(text("""SELECT u.id,u.status,u.detected_count,u.created_at_utc,
      a.preview IS NOT NULL AS preview_retained FROM public.inventory_image_uploads u
      JOIN public.vision_scan_assets a ON a.upload_id=u.id WHERE u.store_id=:store
      ORDER BY u.created_at_utc DESC LIMIT 100"""),{'store':store_id}).mappings().all()]

@router.get('/stores/{store_id}/scans/{upload_id}')
def details(store_id:UUID,upload_id:UUID,user:User=Depends(current_user),db:Session=Depends(get_db)):
    authorize(db,user,store_id)
    return transact(db,lambda:review_service.details(db,store_id,upload_id))

@router.post('/stores/{store_id}/scans/{upload_id}/detections/{detection_id}/review')
def review(store_id:UUID,upload_id:UUID,detection_id:UUID,payload:Review,user:User=Depends(current_user),db:Session=Depends(get_db)):
    authorize(db,user,store_id)
    return transact(db,lambda:review_service.review(db,user,store_id,upload_id,detection_id,payload))

@router.get('/stores/{store_id}/scans/{upload_id}/preview')
def scan_preview(store_id:UUID,upload_id:UUID,user:User=Depends(current_user),db:Session=Depends(get_db)):
    authorize(db,user,store_id)
    data=db.execute(text("""SELECT a.preview FROM public.vision_scan_assets a JOIN public.inventory_image_uploads u
      ON u.id=a.upload_id WHERE u.store_id=:store AND u.id=:id"""),{'store':store_id,'id':upload_id}).scalar_one_or_none()
    if data is None:raise HTTPException(404,'No retained preview')
    return Response(bytes(data),media_type='image/jpeg',headers={'Cache-Control':'private, no-store'})

@router.delete('/stores/{store_id}/scans/{upload_id}/preview')
def remove_preview(store_id:UUID,upload_id:UUID,user:User=Depends(current_user),db:Session=Depends(get_db)):
    authorize(db,user,store_id)
    def operation():
        review_service.lock_store(db,store_id,user)
        found=db.execute(text("""UPDATE public.vision_scan_assets a SET preview=NULL,feedback_consent=false
          FROM public.inventory_image_uploads u WHERE a.upload_id=u.id AND u.id=:id AND u.store_id=:store
          RETURNING a.upload_id"""),{'id':upload_id,'store':store_id}).scalar_one_or_none()
        if not found:raise CommerceError(404,'Scan not found')
        return {'removed':True}
    return transact(db,operation)

@router.get('/stores/{store_id}/review-metrics')
def review_metrics(store_id:UUID,user:User=Depends(current_user),db:Session=Depends(get_db)):
    authorize(db,user,store_id)
    rows=db.execute(text("""SELECT d.owner_action,d.is_unknown,d.selected_product_id,d.top_matches_json,
      a.feedback_consent AND a.preview IS NOT NULL AS image_eligible
      FROM public.detected_products d JOIN public.inventory_image_uploads u ON u.id=d.upload_id
      JOIN public.vision_scan_assets a ON a.upload_id=u.id WHERE u.store_id=:store
      ORDER BY u.created_at_utc DESC,d.id LIMIT 1001"""),{'store':store_id}).mappings().all()
    return {**summarize_reviews(rows[:1000]),'truncated':len(rows)>1000,'scope':'Latest up to 1000 store regions'}

@router.get('/stores/{store_id}/feedback')
def feedback(store_id:UUID,user:User=Depends(current_user),db:Session=Depends(get_db)):
    authorize(db,user,store_id)
    # Reviewed ambiguous/corrected/rejected examples are queued; consent determines image eligibility.
    return [dict(r) for r in db.execute(text("""SELECT d.id,d.upload_id,d.owner_action,d.selected_product_id,
       d.is_unknown,d.reviewed_at_utc,d.top_matches_json,a.feedback_consent AND a.preview IS NOT NULL AS image_eligible,
       p.name AS selected_name FROM public.detected_products d JOIN public.inventory_image_uploads u ON u.id=d.upload_id
       JOIN public.vision_scan_assets a ON a.upload_id=u.id LEFT JOIN public.products p ON p.id=d.selected_product_id
       WHERE u.store_id=:store AND d.owner_action<>'pending' AND (d.is_unknown OR d.owner_action IN ('corrected','rejected'))
       ORDER BY d.reviewed_at_utc DESC LIMIT 100"""),{'store':store_id}).mappings().all()]

@router.post('/stores/{store_id}/references/{product_id}')
async def reference(store_id:UUID,product_id:UUID,request:Request,provenance:str,consent:bool=False,
                    user:User=Depends(current_user),db:Session=Depends(get_db)):
    authorize(db,user,store_id)
    if not consent or not 3<=len(provenance.strip())<=500:raise HTTPException(422,'Consent and provenance required')
    data,content_type=await read_upload(request)
    features=await run_in_threadpool(worker_call,data,content_type,'/internal/reference')
    return transact(db,lambda:review_service.register_reference(db,user,store_id,product_id,data,features,provenance.strip()))

@router.get('/stores/{store_id}/references')
def references(store_id:UUID,user:User=Depends(current_user),db:Session=Depends(get_db)):
    authorize(db,user,store_id)
    return [dict(r) for r in db.execute(text("""SELECT a.reference_id,p.product_id,p.embedding_model,a.provenance,
      a.created_at,c.name FROM public.vision_reference_assets a JOIN public.product_images p ON p.id=a.reference_id
      JOIN public.products c ON c.id=p.product_id WHERE a.store_id=:store ORDER BY a.created_at DESC LIMIT 100"""),{'store':store_id}).mappings().all()]

@router.delete('/stores/{store_id}/references/{reference_id}')
def remove_reference(store_id:UUID,reference_id:UUID,user:User=Depends(current_user),db:Session=Depends(get_db)):
    authorize(db,user,store_id)
    def operation():
        review_service.lock_store(db,store_id,user)
        found=db.execute(text("""DELETE FROM public.product_images p USING public.vision_reference_assets a
          WHERE a.reference_id=p.id AND a.store_id=:store AND p.store_id=:store AND p.id=:id RETURNING p.id"""),
          {'store':store_id,'id':reference_id}).scalar_one_or_none()
        if not found:raise CommerceError(404,'Reference not found')
        return {'removed':True}
    return transact(db,operation)
