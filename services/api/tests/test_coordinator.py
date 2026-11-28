import unittest
from app.agents.coordinator import ProposalRequest,propose

class CoordinatorTests(unittest.TestCase):
    def test_end_to_end_proposal_requires_approval(self):
        r=ProposalRequest(text='two kg rice',language='en',product_bindings={'rice':'r'},offers=[{'store_id':'s','product_id':'r','unit_type':'kg','available_milli':5000,'unit_price_paise':1000,'delivery_paise':200,'eta_minutes':10}],riders=[{'id':'rider','latitude':12,'longitude':77,'available':True,'capacity_kg':10,'active_orders':0}],pickup_lat=12,pickup_lon=77,load_kg=2)
        result=propose(r)
        self.assertEqual(result['status'],'customer_approval_required'); self.assertEqual(result['basket']['total_paise'],2200)
        self.assertEqual(result['delivery']['candidates'][0]['rider_id'],'rider')
    def test_ambiguous_request_does_not_create_basket(self):
        r=ProposalRequest(text='some rice',product_bindings={},offers=[],pickup_lat=12,pickup_lon=77,load_kg=1)
        result=propose(r); self.assertEqual(result['status'],'clarification'); self.assertNotIn('basket',result)
    def test_no_rider_does_not_claim_delivery(self):
        r=ProposalRequest(text='one kg rice',product_bindings={'rice':'r'},offers=[{'store_id':'s','product_id':'r','unit_type':'kg','available_milli':5000,'unit_price_paise':1000,'delivery_paise':200,'eta_minutes':10}],pickup_lat=12,pickup_lon=77,load_kg=1)
        self.assertEqual(propose(r)['status'],'delivery_unavailable')
    def test_unquantified_product_requires_clarification(self):
        r=ProposalRequest(text='one kg rice and milk',product_bindings={},offers=[],pickup_lat=12,pickup_lon=77,load_kg=1)
        self.assertEqual(propose(r)['status'],'clarification')
