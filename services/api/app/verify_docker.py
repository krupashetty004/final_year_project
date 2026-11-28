"""Disposable Compose CI only. Real HTTP via Nginx, no credentials printed."""
import json
import os
from pathlib import Path
from secrets import token_urlsafe
from urllib.request import Request,urlopen
from urllib.error import HTTPError
from sqlalchemy import text
from app.database.session import engine
from app.demo_seed import DEMO_ROLES,read_snapshot,prepare,import_snapshot
from app.core.security import hash_password
from app.deploy import HEAD

def request(path,method='GET',payload=None,token=None):
    headers={'Accept':'application/json'}
    if payload is not None:headers['Content-Type']='application/json'
    if token:headers['Authorization']='Bearer '+token
    req=Request('http://web:8080'+path,method=method,headers=headers,
                data=json.dumps(payload).encode() if payload is not None else None)
    try:
        with urlopen(req,timeout=20) as response:
            return response.status,json.loads(response.read()),response.headers
    except HTTPError as e:return e.code,None,e.headers

def main():
    assert os.environ.get('RETAIL_DISPOSABLE_COMPOSE_CI')=='1'
    assert engine.url.host=='postgres' and engine.url.database=='retail_connect' and engine.url.username=='retail_app'
    assert request('/ready')[1]=={'status':'ready','schema_revision':HEAD}
    with engine.connect() as c:
        assert c.execute(text('SELECT count(*) FROM public.users')).scalar_one()==0
        role=c.execute(text("SELECT rolsuper,rolcreatedb,rolcreaterole,rolreplication,rolbypassrls FROM pg_roles WHERE rolname=current_user")).one()
        assert tuple(role)==(False,False,False,False,True)
        assert not c.execute(text("SELECT has_schema_privilege(current_user,'public','CREATE') OR has_database_privilege(current_user,current_database(),'TEMP') OR has_table_privilege(current_user,'public.alembic_version','INSERT,UPDATE,DELETE,TRUNCATE')")).scalar_one()
        assert not c.execute(text("SELECT has_table_privilege(current_user,'public.users','TRUNCATE')")).scalar_one()
    from sqlalchemy.exc import DBAPIError
    for statement in ('CREATE TABLE public.ci_forbidden(id int)','CREATE TEMP TABLE ci_forbidden(id int)','UPDATE public.alembic_version SET version_num=version_num','TRUNCATE public.users'):
        try:
            with engine.begin() as c:c.execute(text(statement))
        except DBAPIError as exc:assert getattr(exc.orig,'sqlstate',None)=='42501'
        else:raise AssertionError('Runtime role unexpectedly authorized a forbidden action')
    print('Verified non-superuser runtime role, denied DDL, temporary tables, version edits and truncate.')
    data=read_snapshot(Path('/fixture/retail_connect.sqlite'))
    passwords={role:token_urlsafe(24) for role in DEMO_ROLES}
    _,_,shift=prepare(data,{role:hash_password(pw) for role,pw in passwords.items()},True)
    import_snapshot(engine,data,shift)
    for role,pw in passwords.items():
        status,login,_=request('/live-api/v1/auth/login','POST',{'email':'demo-'+role+'@example.invalid','password':pw})
        assert status==200,'Login failed: '+role
        token=login['access_token']
        status,me,headers=request('/live-api/v1/auth/me',token=token)
        assert status==200 and me['role']==role
        assert 'no-store' in headers.get('Cache-Control','')
        if role=='customer':
            status,products,_=request('/live-api/v1/shopping/catalogue?q=rice',token=token)
            assert status==200 and len(products)>0
        print('Verified container proxy role:',role)
    assert request('/api/v1/auth/me')[0]==404
    assert request('/live-api/v1/auth/me')[0]==401
    print('Verified actual Compose readiness, seed, four role logins, protected API and live catalogue through Nginx.')
if __name__=='__main__':main()
