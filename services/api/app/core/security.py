"""Password and token primitives; no legacy hash acceptance or implicit secrets."""
from datetime import datetime,timedelta,timezone
from uuid import UUID
import bcrypt
import jwt


def hash_password(password:str)->str:
    raw=password.encode('utf-8')
    if len(password)<12 or len(raw)>72: raise ValueError('password must contain at least 12 characters and at most 72 UTF-8 bytes')
    return bcrypt.hashpw(raw,bcrypt.gensalt(rounds=12)).decode('ascii')


def verify_password(password:str,stored_hash:str)->bool:
    try:
        raw=password.encode('utf-8')
        if len(raw)>72 or not stored_hash.startswith(('$2a$','$2b$','$2y$')): return False
        return bcrypt.checkpw(raw,stored_hash.encode('ascii'))
    except (ValueError,UnicodeError): return False


def _check_secret(secret:str):
    if len(secret.encode('utf-8'))<32 or secret.lower().startswith('change-me'): raise ValueError('JWT_SECRET must be a unique random secret of at least 32 bytes')


def issue_token(user_id:UUID,secret:str,minutes:int=60,session_id:UUID|None=None)->str:
    _check_secret(secret)
    if not 1<=minutes<=1440: raise ValueError('invalid token lifetime')
    now=datetime.now(timezone.utc)
    payload={'sub':str(user_id),'iat':now,'exp':now+timedelta(minutes=minutes),'iss':'retail-connect','aud':'retail-connect-api'}
    if session_id is not None:payload['jti']=str(session_id)
    return jwt.encode(payload,secret,algorithm='HS256')


def token_claims(token:str,secret:str):
    _check_secret(secret)
    if len(token)>4096:raise ValueError('invalid token')
    try:
        payload=jwt.decode(token,secret,algorithms=['HS256'],issuer='retail-connect',audience='retail-connect-api',
            options={'require':['sub','exp','iat','iss','aud']})
        return UUID(payload['sub']),UUID(payload['jti']) if 'jti' in payload else None
    except (jwt.PyJWTError,ValueError,TypeError,KeyError,AttributeError) as e:
        raise ValueError('invalid or expired token') from e

def verify_token(token:str,secret:str)->UUID:
    return token_claims(token,secret)[0]
