"""Customer signup and login. Rate limit is per-process, not distributed."""
from collections import defaultdict,deque
from datetime import datetime,timezone,timedelta
import hashlib,hmac
from threading import Lock
from time import monotonic
from typing import Literal
import uuid
from fastapi import APIRouter,Depends,HTTPException,Request
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials,HTTPBearer
from pydantic import BaseModel,ConfigDict,Field,field_validator
from sqlalchemy import select,text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from app.core.config import get_settings
from app.core.security import hash_password,verify_password,issue_token,token_claims
from app.database.session import get_db
from app.models.entities import User

router=APIRouter(prefix='/auth',tags=['auth'])
_bearer=HTTPBearer(auto_error=False); _lock=Lock(); _attempts=defaultdict(deque)
_DUMMY=hash_password('not-a-real-user-password')

class Credentials(BaseModel):
    email:str=Field(min_length=3,max_length=255)
    password:str=Field(min_length=1,max_length=72)
    @field_validator('email')
    @classmethod
    def validate_email(cls,value):
        value=value.strip().lower()
        if value.count('@')!=1 or not all(value.split('@')) or any(c.isspace() for c in value): raise ValueError('invalid email')
        return value

class Registration(Credentials):
    model_config=ConfigDict(extra='forbid')
    full_name:str=Field(min_length=1,max_length=160)
    password:str=Field(min_length=12,max_length=72)

class RoleApplication(Registration):
    role:Literal['owner','delivery_partner','admin']


def sensitive_rate_limit(request:Request):
    now=monotonic(); host=request.client.host if request.client else 'unknown'
    with _lock:
        # Bound memory and expire stale buckets. This is not a distributed limiter.
        for key in list(_attempts):
            q=_attempts[key]
            while q and q[0]<=now-60: q.popleft()
            if not q: del _attempts[key]
        if len(_attempts)>=10000 and host not in _attempts: raise HTTPException(429,'Too many attempts')
        q=_attempts[host]
        if len(q)>=10: raise HTTPException(429,'Too many attempts')
        q.append(now)

def account_limit(db,email):
    # HMAC identifiers rather than storing attempted email addresses or raw IPs.
    secret=get_settings().JWT_SECRET
    if len(secret.encode('utf-8'))<32 or secret.lower().startswith('change-me'):
        raise HTTPException(503,'Authentication is not configured')
    key=hmac.new(secret.encode(),('account:'+email).encode(),hashlib.sha256).hexdigest()
    count=db.execute(text("""INSERT INTO public.auth_rate_windows(bucket,window_start,attempts)
        VALUES(:key,date_trunc('hour',now()),1)
        ON CONFLICT(bucket,window_start) DO UPDATE SET attempts=LEAST(public.auth_rate_windows.attempts+1,21)
        RETURNING attempts"""),{'key':key}).scalar_one()
    db.commit()
    if count>20:raise HTTPException(429,'Too many account attempts; retry later',headers={'Retry-After':'3600'})

def event(db,uid,name):
    db.execute(text('INSERT INTO public.security_events(actor_id,event) VALUES(:id,:event)'),{'id':uid,'event':name})

@router.post('/register',status_code=201,dependencies=[Depends(sensitive_rate_limit)])
def register(payload:Registration,db:Session=Depends(get_db)):
    account_limit(db,payload.email)
    try: password_hash=hash_password(payload.password)
    except ValueError as e: raise HTTPException(422,str(e)) from e
    full_name=payload.full_name.strip()
    if not full_name: raise HTTPException(422,'Name is required')
    now=datetime.now(timezone.utc)
    user=User(id=uuid.uuid4(),email=payload.email,password_hash=password_hash,full_name=full_name,role='customer',preferred_language='en',is_active=True,approval_status='approved',is_synthetic=False,created_at_utc=now,updated_at_utc=now)
    db.add(user)
    try: db.commit()
    except IntegrityError as e: db.rollback(); raise HTTPException(409,'Unable to register account') from e
    return {'id':str(user.id),'role':user.role,'status':'approved'}

@router.post('/apply',status_code=202,dependencies=[Depends(sensitive_rate_limit)])
def apply_for_role(payload:RoleApplication,db:Session=Depends(get_db)):
    account_limit(db,payload.email)
    try: password_hash=hash_password(payload.password)
    except ValueError as e: raise HTTPException(422,str(e)) from e
    full_name=payload.full_name.strip()
    if not full_name: raise HTTPException(422,'Name is required')
    now=datetime.now(timezone.utc)
    existing=db.scalar(select(User).where(User.email==payload.email).with_for_update())
    if existing is not None and existing.approval_status!='rejected':
        raise HTTPException(409,'An account or pending request already uses this email')
    if existing is not None:
        existing.full_name=full_name
        existing.password_hash=password_hash
        existing.role=payload.role
        existing.is_active=False
        existing.approval_status='pending'
        existing.approval_requested_at_utc=now
        existing.approval_decided_at_utc=None
        existing.approval_decided_by_user_id=None
        existing.updated_at_utc=now
        user=existing
    else:
        user=User(id=uuid.uuid4(),email=payload.email,password_hash=password_hash,full_name=full_name,
            role=payload.role,preferred_language='en',is_active=False,approval_status='pending',
            approval_requested_at_utc=now,is_synthetic=False,created_at_utc=now,updated_at_utc=now)
        db.add(user)
    try: db.commit()
    except IntegrityError as e: db.rollback(); raise HTTPException(409,'Unable to submit access request') from e
    return {'request_id':str(user.id),'role':user.role,'status':'pending'}

@router.post('/login',dependencies=[Depends(sensitive_rate_limit)])
def login(payload:Credentials,db:Session=Depends(get_db)):
    account_limit(db,payload.email)
    user=db.scalar(select(User).where(User.email==payload.email).with_for_update())
    valid=verify_password(payload.password,user.password_hash if user else _DUMMY)
    if not user or not valid:raise HTTPException(401,'Invalid credentials')
    if not user.is_active:
        if user.approval_status=='pending':raise HTTPException(403,'Account is awaiting administrator approval')
        if user.approval_status=='rejected':raise HTTPException(403,'Account request was declined; submit a new request or contact an administrator')
        raise HTTPException(401,'Invalid credentials')
    settings=get_settings();sid=uuid.uuid4()
    try:token=issue_token(user.id,settings.JWT_SECRET,settings.ACCESS_TOKEN_EXPIRE_MINUTES,sid)
    except ValueError as e:raise HTTPException(503,'Authentication is not configured') from e
    db.execute(text("""INSERT INTO public.application_sessions(id,user_id,expires_at)
      VALUES(:sid,:uid,now()+make_interval(mins=>:minutes))"""),
      {'sid':sid,'uid':user.id,'minutes':settings.ACCESS_TOKEN_EXPIRE_MINUTES})
    # Keep at most five live sessions per account; revoke old sessions, do not delete audit.
    db.execute(text("""UPDATE public.application_sessions SET revoked_at=now() WHERE id IN
      (SELECT id FROM public.application_sessions WHERE user_id=:uid AND revoked_at IS NULL AND expires_at>now()
       ORDER BY (id=:sid) DESC,created_at DESC,id OFFSET 5)"""),{'uid':user.id,'sid':sid})
    account=account_profile(user)
    event(db,user.id,'login');db.commit()
    return {'access_token':token,'token_type':'bearer','expires_in':settings.ACCESS_TOKEN_EXPIRE_MINUTES*60,
            'account':account}

def authenticated_session(credentials,db):
    if not credentials or credentials.scheme.lower()!='bearer':raise HTTPException(401,'Authentication required',headers={'WWW-Authenticate':'Bearer'})
    try:uid,sid=token_claims(credentials.credentials,get_settings().JWT_SECRET)
    except ValueError as e:raise HTTPException(401,'Invalid credentials') from e
    if sid is None:raise HTTPException(401,'Sign in again')
    active=db.execute(text("""SELECT id FROM public.application_sessions WHERE id=:sid AND user_id=:uid
      AND revoked_at IS NULL AND expires_at>now()"""),{'sid':sid,'uid':uid}).scalar_one_or_none()
    if active is None:raise HTTPException(401,'Session expired or revoked')
    user=db.get(User,uid)
    if not user or not user.is_active:raise HTTPException(401,'Invalid credentials')
    return user,sid

def current_user(request:Request,credentials:HTTPAuthorizationCredentials|None=Depends(_bearer),db:Session=Depends(get_db)) -> User:
    user,sid=authenticated_session(credentials,db)
    request.state.actor_id=str(user.id)
    return user

def account_profile(user:User):
    return {'id':str(user.id),'email':user.email,'full_name':user.full_name,'role':user.role}

@router.get('/me')
def me(user:User=Depends(current_user)):
    return account_profile(user)

@router.post('/logout')
def logout(credentials:HTTPAuthorizationCredentials|None=Depends(_bearer),db:Session=Depends(get_db)):
    user,sid=authenticated_session(credentials,db)
    db.execute(text('UPDATE public.application_sessions SET revoked_at=COALESCE(revoked_at,now()) WHERE id=:sid AND user_id=:uid'),{'sid':sid,'uid':user.id})
    event(db,user.id,'logout');db.commit()
    return {'revoked':True}

class PasswordChange(BaseModel):
    current_password:str=Field(min_length=1,max_length=72)
    new_password:str=Field(min_length=12,max_length=72)

@router.post('/password',dependencies=[Depends(sensitive_rate_limit)])
def password(payload:PasswordChange,user:User=Depends(current_user),db:Session=Depends(get_db)):
    # Refresh under row lock so concurrent login/change cannot use a stale password.
    locked=db.scalar(select(User).where(User.id==user.id).with_for_update().execution_options(populate_existing=True))
    if not locked or not locked.is_active or not verify_password(payload.current_password,locked.password_hash):
        raise HTTPException(403,'Current password incorrect')
    if payload.current_password==payload.new_password:raise HTTPException(422,'Choose a different password')
    try:locked.password_hash=hash_password(payload.new_password)
    except ValueError as e:raise HTTPException(422,str(e)) from e
    locked.updated_at_utc=datetime.now(timezone.utc)
    db.execute(text('UPDATE public.application_sessions SET revoked_at=now() WHERE user_id=:uid AND revoked_at IS NULL'),{'uid':user.id})
    event(db,user.id,'password_change');db.commit()
    return {'changed':True,'sign_in_required':True}
