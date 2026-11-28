"""Authenticated speech and draft intent endpoints. Audio is not persisted."""
from time import monotonic
from threading import Lock
from typing import Literal
from fastapi import APIRouter,Depends,HTTPException,Request
from pydantic import BaseModel,Field
from starlette.concurrency import run_in_threadpool
from app.core.config import get_settings
from app.models.entities import User
from app.modules.auth.router import current_user
from .speech import MAX_BYTES,SpeechError,transcribe
from .intent import parse,parse_stock_command

router=APIRouter(prefix='/language',tags=['rural language'])
_lock=Lock()
_last={}

def rate_limit(user_id):
    now=monotonic()
    with _lock:
        for key,t in list(_last.items()):
            if now-t>60:del _last[key]
        if user_id in _last and now-_last[user_id]<5:raise HTTPException(429,'Wait five seconds before another speech request')
        if len(_last)>=10000 and user_id not in _last:raise HTTPException(429,'Speech request limit reached')
        _last[user_id]=now

class TextRequest(BaseModel):
    text:str=Field(min_length=1,max_length=2000)
    language:Literal['en','kn','hi','te']='en'

class StockDraft(BaseModel):
    text:str=Field(min_length=1,max_length=2000)
    unit:Literal['kg','g','l','ml','pcs','pack']

@router.post('/transcribe')
async def audio(request:Request,language:Literal['auto','en','kn','hi','te']='auto',user:User=Depends(current_user)):
    if user.role not in ('customer','owner','admin'):raise HTTPException(403,'Role not authorized')
    settings=get_settings()
    if not settings.SPEECH_MODEL_DIR:raise HTTPException(503,'Local speech is not enabled; type your request')
    content_type=request.headers.get('content-type','').split(';')[0].lower()
    if not content_type.startswith('audio/') and content_type not in ('application/octet-stream','video/webm','video/mp4'):
        raise HTTPException(415,'Expected an audio recording')
    rate_limit(user.id)
    buf=bytearray()
    async for chunk in request.stream():
        if len(buf)+len(chunk)>MAX_BYTES:raise HTTPException(413,'Audio exceeds 5 MiB')
        buf.extend(chunk)
    try:return await run_in_threadpool(transcribe,bytes(buf),settings.SPEECH_MODEL_DIR,language)
    except SpeechError as e:raise HTTPException(e.status,e.message) from e

@router.post('/intent')
def intent(payload:TextRequest,user:User=Depends(current_user)):
    if user.role!='customer':raise HTTPException(403,'Customer role required')
    try:return parse(payload.text,payload.language)
    except ValueError as e:raise HTTPException(422,'Invalid shopping request') from e

@router.post('/stock-draft')
def stock_draft(payload:StockDraft,user:User=Depends(current_user)):
    if user.role not in ('owner','admin'):raise HTTPException(403,'Merchant role required')
    try:return parse_stock_command(payload.text,payload.unit)
    except ValueError as e:raise HTTPException(422,str(e)) from e
