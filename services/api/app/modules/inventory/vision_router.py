"""Authenticated merchant vision gateway. Stage 6 is read-only."""
from uuid import UUID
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
                    if len(result)+len(chunk)>1024*1024:raise HTTPException(502,'Vision result too large')
                    result.extend(chunk)
        return FeatureResponse.model_validate_json(bytes(result))
    except httpx.HTTPError as e:raise HTTPException(503,'Local vision service unavailable; use manual inventory') from e
    except ValueError as e:raise HTTPException(502,'Vision service returned invalid features') from e
    finally:slot.release()

@router.post('/stores/{store_id}/scan')
async def scan(store_id:UUID,request:Request,user:User=Depends(current_user),db:Session=Depends(get_db)):
    authorize(db,user,store_id)
    content_type=request.headers.get('content-type','').split(';')[0]
    if content_type not in ('image/jpeg','image/png','image/webp'):raise HTTPException(415,'JPEG, PNG or WebP required')
    data=bytearray()
    async for chunk in request.stream():
        if len(data)+len(chunk)>MAX_BYTES:raise HTTPException(413,'Image exceeds 8 MiB')
        data.extend(chunk)
    if not data:raise HTTPException(422,'Empty image')
    response=await run_in_threadpool(worker_call,bytes(data),content_type)
    authorize(db,user,store_id)
    try:return match_live(db,store_id,response)
    except ValueError as e:raise HTTPException(422,str(e)) from e
