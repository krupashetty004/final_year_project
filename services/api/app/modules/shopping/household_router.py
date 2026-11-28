from typing import Literal
from uuid import UUID
import json
import httpx
from fastapi import APIRouter,Depends,HTTPException,Request
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool
from app.core.config import get_settings
from app.database.session import get_db
from app.models.entities import User
from app.modules.auth.router import current_user
from app.modules.commerce.router import transact
from app.modules.inventory.vision_router import read_upload,slot
from .household import repeat_suggestions,SavedList,save_list,lists,delete_list,RECIPES

router=APIRouter(prefix='/household',tags=['household shopping'])
def customer(user):
    if user.role!='customer':raise HTTPException(403,'Customer role required')

@router.get('/repeat')
def repeat(user:User=Depends(current_user),db:Session=Depends(get_db)):
    customer(user);return repeat_suggestions(db,user.id)

@router.get('/lists')
def get_lists(user:User=Depends(current_user),db:Session=Depends(get_db)):
    customer(user);return lists(db,user.id)

@router.post('/lists')
def create_list(payload:SavedList,user:User=Depends(current_user),db:Session=Depends(get_db)):
    customer(user);return transact(db,lambda:save_list(db,user.id,payload))

@router.delete('/lists/{list_id}')
def remove_list(list_id:UUID,user:User=Depends(current_user),db:Session=Depends(get_db)):
    customer(user);return transact(db,lambda:delete_list(db,user.id,list_id))

@router.get('/recipes')
def recipes(user:User=Depends(current_user)):
    customer(user);return [{'id':k,**v} for k,v in RECIPES.items()]

def list_ocr(data,content_type,language):
    if not slot.acquire(blocking=False):raise HTTPException(429,'Vision worker busy')
    try:
        with httpx.Client(timeout=httpx.Timeout(30.,connect=3.),follow_redirects=False,trust_env=False) as client:
            with client.stream('POST',get_settings().VISION_SERVICE_URL.rstrip('/')+'/internal/list-ocr',
                params={'language':language},content=data,headers={'Content-Type':content_type}) as r:
                if r.status_code!=200:raise HTTPException(503,'Local list OCR unavailable; type the list')
                out=bytearray()
                for chunk in r.iter_bytes():
                    if len(out)+len(chunk)>16000:raise HTTPException(502,'OCR result too large')
                    out.extend(chunk)
        v=json.loads(out)
        if not isinstance(v,dict) or not isinstance(v.get('text'),str) or not 0<len(v['text'])<=2000:
            raise HTTPException(422,'No usable list text recognized')
        return {'text':v['text'],'language':language,'requires_review':True}
    except (httpx.HTTPError,ValueError) as e:raise HTTPException(503,'Local list OCR unavailable') from e
    finally:slot.release()

@router.post('/list-ocr')
async def image_list(request:Request,language:Literal['en','kn','hi','te']='en',user:User=Depends(current_user)):
    customer(user)
    data,content_type=await read_upload(request)
    return await run_in_threadpool(list_ocr,data,content_type,language)
