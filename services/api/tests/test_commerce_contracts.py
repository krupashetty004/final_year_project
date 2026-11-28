import uuid,unittest
from pydantic import ValidationError
from app.modules.commerce.contracts import CheckoutRequest
from app.modules.commerce.service import _fingerprint

class CheckoutContractTests(unittest.TestCase):
    def test_idempotency_hash_ignores_order_and_decimal_format(self):
        a,b=uuid.uuid4(),uuid.uuid4()
        def req(items):return CheckoutRequest(idempotency_key='checkout-1',items=items)
        x=req([{'inventory_id':a,'quantity':'1.000','expected_unit_price_paise':100},{'inventory_id':b,'quantity':'2','expected_unit_price_paise':200}])
        y=req([{'inventory_id':b,'quantity':'2.000','expected_unit_price_paise':200},{'inventory_id':a,'quantity':'1','expected_unit_price_paise':100}])
        self.assertEqual(_fingerprint(x),_fingerprint(y))
    def test_reject_duplicate_and_fraction_precision(self):
        a=uuid.uuid4()
        with self.assertRaises(ValidationError): CheckoutRequest(idempotency_key='checkout-1',items=[{'inventory_id':a,'quantity':'0.0001','expected_unit_price_paise':1}])
        with self.assertRaises(ValidationError): CheckoutRequest(idempotency_key='checkout-1',items=[{'inventory_id':a,'quantity':'1','expected_unit_price_paise':1}]*2)
