import unittest,uuid
from types import SimpleNamespace
from fastapi.testclient import TestClient
from app.main import app
from app.database.session import get_db
from app.modules.auth.router import current_user

class FakeDB:
    def __init__(self,store): self.store=store
    def get(self,model,key): return self.store
    def scalars(self,query): return SimpleNamespace(all=lambda:[])

class AuthorizationTests(unittest.TestCase):
    def tearDown(self): app.dependency_overrides.clear()
    def test_cross_store_access_rejected(self):
        owner=uuid.uuid4(); store=SimpleNamespace(owner_id=owner)
        app.dependency_overrides[get_db]=lambda:FakeDB(store)
        app.dependency_overrides[current_user]=lambda:SimpleNamespace(id=uuid.uuid4(),role='owner')
        client=TestClient(app); path='/api/v1/inventory/stores/'+str(uuid.uuid4())+'/summary'
        self.assertEqual(client.get(path).status_code,404)
        app.dependency_overrides[current_user]=lambda:SimpleNamespace(id=owner,role='owner')
        self.assertEqual(client.get(path).status_code,200)
