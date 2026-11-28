import unittest,uuid
from datetime import datetime,timedelta,timezone
from decimal import Decimal
from types import SimpleNamespace
from fastapi.testclient import TestClient
from app.main import app
from app.database.session import get_db
from app.modules.auth.router import current_user

class DB:
    def __init__(self,owner):self.store=SimpleNamespace(owner_id=owner)
    def get(self,model,id):return self.store
    def scalar(self,query):return SimpleNamespace(unit_type='kg',available_qty=Decimal('10'),reserved_qty=Decimal('3'))
    def execute(self,query):return SimpleNamespace(all=lambda:[(datetime.now(timezone.utc)-timedelta(days=1),Decimal('2'),'kg')])

class ForecastApiTests(unittest.TestCase):
    def tearDown(self):app.dependency_overrides.clear()
    def test_authorized_live_forecast_and_ownership(self):
        owner=uuid.uuid4();app.dependency_overrides[get_db]=lambda:DB(owner);app.dependency_overrides[current_user]=lambda:SimpleNamespace(id=owner,role='owner')
        client=TestClient(app);path=f'/api/v1/forecasting/stores/{uuid.uuid4()}/products/{uuid.uuid4()}'
        response=client.get(path); self.assertEqual(response.status_code,200); self.assertEqual(response.json()['sellable_stock'],'7'); self.assertEqual(len(response.json()['forecast_daily']),7); self.assertEqual(response.json()['unknown_leading_days'],89); self.assertEqual(response.json()['model'],'tsb')
        app.dependency_overrides[current_user]=lambda:SimpleNamespace(id=uuid.uuid4(),role='owner')
        self.assertEqual(client.get(path).status_code,404)
