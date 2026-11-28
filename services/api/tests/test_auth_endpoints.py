import unittest,uuid
from types import SimpleNamespace
from unittest.mock import patch
from fastapi.testclient import TestClient
from app.main import app
from app.database.session import get_db
from app.core.security import hash_password
from app.modules.auth import router as auth

class FakeDB:
    def __init__(self): self.user=None; self.sessions=set()
    def add(self,user): self.user=user
    def commit(self): pass
    def rollback(self): pass
    def scalar(self,query): return self.user
    def execute(self,statement,params=None):
        sql=str(statement); params=params or {}
        if 'INSERT INTO public.auth_rate_windows' in sql:return SimpleNamespace(scalar_one=lambda:1)
        if 'INSERT INTO public.application_sessions' in sql:self.sessions.add(params['sid'])
        if 'SELECT id FROM public.application_sessions' in sql:
            return SimpleNamespace(scalar_one_or_none=lambda:params['sid'] if params['sid'] in self.sessions else None)
        if 'SET revoked_at=COALESCE' in sql:self.sessions.discard(params['sid'])
        return SimpleNamespace()
    def get(self,model,id): return self.user if self.user and self.user.id==id else None

class AuthEndpointTests(unittest.TestCase):
    def setUp(self):
        self.db=FakeDB(); app.dependency_overrides[get_db]=lambda:self.db
        auth._attempts.clear(); self.client=TestClient(app)
        self.patch=patch.object(auth,'get_settings',return_value=SimpleNamespace(JWT_SECRET='a-unique-long-test-secret-32-characters',ACCESS_TOKEN_EXPIRE_MINUTES=60)); self.patch.start()
    def tearDown(self): self.patch.stop(); app.dependency_overrides.clear(); auth._attempts.clear()
    def test_customer_signup_login_and_me(self):
        r=self.client.post('/api/v1/auth/register',json={'email':'TEST@example.org','password':'long secure password','full_name':'Test User'})
        self.assertEqual(r.status_code,201); self.assertEqual(self.db.user.role,'customer'); self.assertNotEqual(self.db.user.password_hash,'long secure password')
        r=self.client.post('/api/v1/auth/login',json={'email':'test@example.org','password':'long secure password'}); self.assertEqual(r.status_code,200)
        headers={'Authorization':'Bearer '+r.json()['access_token']}
        self.assertEqual(self.client.get('/api/v1/auth/me',headers=headers).status_code,200)
        self.assertEqual(self.client.post('/api/v1/auth/logout',headers=headers).status_code,200)
        self.assertEqual(self.client.get('/api/v1/auth/me',headers=headers).status_code,401)
    def test_invalid_login_and_unauthorized(self):
        self.db.user=SimpleNamespace(id=uuid.uuid4(),password_hash=hash_password('long secure password'),is_active=True)
        self.assertEqual(self.client.post('/api/v1/auth/login',json={'email':'test@example.org','password':'incorrect password'}).status_code,401)
        self.assertEqual(self.client.get('/api/v1/auth/me').status_code,401)
