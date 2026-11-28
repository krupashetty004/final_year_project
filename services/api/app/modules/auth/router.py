"""Customer signup and login. Rate limit is per-process, not distributed."""
from collections import defaultdict,deque
from datetime import datetime,timezone
from threading import Lock
from time import monotonic
import uuid
from fastapi import APIRouter,Depends,HTTPException,Request
from fastapi.security import HTTPAuthorizationCredentials,HTTPBearer
from pydantic import BaseModel,Field,field_validator
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from app.core.config import get_settings
from app.core.security import hash_password,verify_password,issue_token,verify_token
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
        if value.count('@')!=1 or any(c.isspace() for c in value): raise ValueError('invalid email')
        return value

class Registration(Credentials):
    full_name:str=Field(min_length=1,max_length=160)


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

@router.post('/register',status_code=201,dependencies=[Depends(sensitive_rate_limit)])
def register(payload:Registration,db:Session=Depends(get_db)):
    try: password_hash=hash_password(payload.password)
    except ValueError as e: raise HTTPException(422,str(e)) from e
    user=User(id=uuid.uuid4(),email=payload.email,password_hash=password_hash,full_name=payload.full_name.strip(),role='customer',preferred_language='en',is_active=True,is_synthetic=False,created_at_utc=datetime.now(timezone.utc),updated_at_utc=datetime.now(timezone.utc))
    if not user.full_name: raise HTTPException(422,'Name is required')
    db.add(user)
    try: db.commit()
    except IntegrityError as e: db.rollback(); raise HTTPException(409,'Unable to register account') from e
    return {'id':str(user.id),'role':user.role}

@router.post('/login',dependencies=[Depends(sensitive_rate_limit)])
def login(payload:Credentials,db:Session=Depends(get_db)):
    user=db.scalar(select(User).where(User.email==payload.email))
    valid=verify_password(payload.password,user.password_hash if user else _DUMMY)
    if not user or not valid or not user.is_active: raise HTTPException(401,'Invalid credentials')
    try: token=issue_token(user.id,get_settings().JWT_SECRET,get_settings().ACCESS_TOKEN_EXPIRE_MINUTES)
    except ValueError as e: raise HTTPException(503,'Authentication is not configured') from e
    return {'access_token':token,'token_type':'bearer','expires_in':get_settings().ACCESS_TOKEN_EXPIRE_MINUTES*60}


def current_user(credentials:HTTPAuthorizationCredentials|None=Depends(_bearer),db:Session=Depends(get_db)) -> User:
    if not credentials or credentials.scheme.lower()!='bearer': raise HTTPException(401,'Authentication required')
    try: user_id=verify_token(credentials.credentials,get_settings().JWT_SECRET)
    except ValueError as e: raise HTTPException(401,'Invalid credentials') from e
    user=db.get(User,user_id)
    if not user or not user.is_active: raise HTTPException(401,'Invalid credentials')
    return user

@router.get('/me')
def me(user:User=Depends(current_user)):
    return {'id':str(user.id),'email':user.email,'full_name':user.full_name,'role':user.role}
