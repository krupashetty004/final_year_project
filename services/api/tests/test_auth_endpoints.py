import unittest,uuid
from types import SimpleNamespace
from unittest.mock import patch
from fastapi.testclient import TestClient
from app.main import app
from app.database.session import get_db
from app.core.security import hash_password
from app.modules.auth import router as auth
from app.modules.auth.router import current_user

class FakeDB:
    def __init__(self): self.user=None; self.sessions=set()
    def add(self,user): self.user=user
    def commit(self): pass
    def rollback(self): pass
    def scalar(self,query): return self.user
    def execute(self,statement,params=None):
        sql=str(statement); params=params or {}
        if 'INSERT INTO public.auth_rate_windows' in sql:return SimpleNamespace(scalar_one=lambda:1)
        if "FROM public.users WHERE approval_status='pending'" in sql:
            items=[]
            if self.user and self.user.approval_status=='pending':
                items=[{'id':self.user.id,'full_name':self.user.full_name,'email':self.user.email,
                    'requested_role':self.user.role,'approval_requested_at_utc':self.user.approval_requested_at_utc}]
            return SimpleNamespace(mappings=lambda:SimpleNamespace(all=lambda:items))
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

    def test_role_application_stays_inactive_until_admin_approval(self):
        response=self.client.post('/api/v1/auth/apply',json={
            'email':'merchant@example.org','password':'a long merchant password',
            'full_name':'Local Merchant','role':'owner'})
        self.assertEqual(response.status_code,202)
        self.assertEqual(response.json()['status'],'pending')
        self.assertEqual(self.db.user.role,'owner')
        self.assertFalse(self.db.user.is_active)
        self.assertEqual(self.db.user.approval_status,'pending')
        self.assertEqual(self.client.post('/api/v1/auth/login',json={
            'email':'merchant@example.org','password':'a long merchant password'}).status_code,403)
        self.assertEqual(self.client.get('/api/v1/portal/admin/access-requests').status_code,401)

        admin=SimpleNamespace(id=uuid.uuid4(),role='admin')
        app.dependency_overrides[current_user]=lambda:admin
        requests=self.client.get('/api/v1/portal/admin/access-requests')
        self.assertEqual(requests.status_code,200)
        self.assertEqual(requests.json()[0]['requested_role'],'owner')
        self.assertNotIn('password_hash',requests.json()[0])
        reviewed=self.client.post('/api/v1/portal/admin/access-requests/'+response.json()['request_id']+'/decision',
            json={'decision':'approve'})
        self.assertEqual(reviewed.status_code,200)
        self.assertEqual(reviewed.json()['status'],'approved')
        self.assertTrue(self.db.user.is_active)
        app.dependency_overrides.pop(current_user,None)
        login=self.client.post('/api/v1/auth/login',json={
            'email':'merchant@example.org','password':'a long merchant password'})
        self.assertEqual(login.status_code,200)
        headers={'Authorization':'Bearer '+login.json()['access_token']}
        self.assertEqual(self.client.get('/api/v1/auth/me',headers=headers).json()['role'],'owner')

    def test_customer_cannot_review_and_rejected_role_request_can_reapply(self):
        application={'email':'rider@example.org','password':'a long rider password',
            'full_name':'Local Rider','role':'delivery_partner'}
        response=self.client.post('/api/v1/auth/apply',json=application)
        self.assertEqual(response.status_code,202)
        customer=SimpleNamespace(id=uuid.uuid4(),role='customer')
        app.dependency_overrides[current_user]=lambda:customer
        path='/api/v1/portal/admin/access-requests/'+response.json()['request_id']+'/decision'
        self.assertEqual(self.client.post(path,json={'decision':'approve'}).status_code,403)

        admin=SimpleNamespace(id=uuid.uuid4(),role='admin')
        app.dependency_overrides[current_user]=lambda:admin
        self.assertEqual(self.client.post(path,json={'decision':'reject'}).status_code,200)
        self.assertEqual(self.db.user.approval_status,'rejected')
        self.assertFalse(self.db.user.is_active)
        self.assertEqual(self.client.post('/api/v1/auth/login',json={
            'email':application['email'],'password':application['password']}).status_code,403)
        application['password']='a different rider password'
        reapply=self.client.post('/api/v1/auth/apply',json=application)
        self.assertEqual(reapply.status_code,202)
        self.assertEqual(reapply.json()['request_id'],response.json()['request_id'])
        self.assertEqual(self.db.user.approval_status,'pending')
        self.assertFalse(self.db.user.is_active)

    def test_customer_registration_cannot_select_privileged_role(self):
        response=self.client.post('/api/v1/auth/register',json={
            'email':'admin@example.org','password':'a long admin password',
            'full_name':'Admin Applicant','role':'admin'})
        self.assertEqual(response.status_code,422)

    def test_admin_signup_requires_approval_by_an_existing_admin(self):
        response=self.client.post('/api/v1/auth/apply',json={
            'email':'new-admin@example.org','password':'a long administrator password',
            'full_name':'Admin Applicant','role':'admin'})
        self.assertEqual(response.status_code,202)
        self.assertEqual(response.json()['status'],'pending')
        self.assertEqual(self.db.user.role,'admin')
        self.assertFalse(self.db.user.is_active)
        self.assertEqual(self.client.post('/api/v1/auth/login',json={
            'email':'new-admin@example.org','password':'a long administrator password'}).status_code,403)
