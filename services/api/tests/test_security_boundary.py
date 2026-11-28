import pytest
import uuid
import jwt
from fastapi import FastAPI
from fastapi.testclient import TestClient
from app.core.boundary import SecurityBoundary
from app.core.security import issue_token,token_claims

def test_session_claim_and_audience():
    uid,sid=uuid.uuid4(),uuid.uuid4()
    secret='test-key-that-is-long-enough-for-hs256'
    token=issue_token(uid,secret,60,sid)
    assert token_claims(token,secret)==(uid,sid)
    with pytest.raises(ValueError):token_claims(token,secret+'wrong')
    assert token_claims(issue_token(uid,secret),secret)==(uid,None)

def test_boundary():
    app=FastAPI()
    @app.post('/echo')
    def echo():return {'ok':True}
    app.add_middleware(SecurityBoundary)
    c=TestClient(app)
    r=c.post('/echo',json={'value':'test'})
    assert r.status_code==200 and r.headers['cache-control']=='private, no-store'
    assert r.headers['x-content-type-options']=='nosniff'
    assert c.post('/echo',content=b'x'*65537).status_code==413
    assert c.post('/echo',content=b'x',headers={'Content-Encoding':'gzip'}).status_code==415
    assert c.post('/echo',content=b'x',headers={'Content-Length':'999999999'}).status_code==413

def test_boundary_rejects_ambiguous_headers_and_length_mismatch():
    app=FastAPI()
    @app.post('/echo')
    def echo():return {'ok':True}
    app.add_middleware(SecurityBoundary)
    c=TestClient(app)
    assert c.post('/echo',content=b'x',headers=[('Authorization','Bearer a'),('Authorization','Bearer b')]).status_code==400
    assert c.post('/echo',content=b'x',headers={'Content-Length':'2'}).status_code==400
