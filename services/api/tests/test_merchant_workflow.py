import unittest
from app.agents.merchant_workflow import MerchantSnapshot,analyze

class MerchantWorkflowTests(unittest.TestCase):
    def test_expiry_and_reorder_require_review(self):
        s=MerchantSnapshot(product_id='p',sales=[2,2,2,2,2],on_hand=1,reserved=0,incoming=0,lead_days=3,daily_error_std=0,pack_size=2,cost_paise=500,current_paise=800,mrp_paise=900,min_margin_bps=1000,days_to_expiry=2)
        result=analyze(s); self.assertTrue(result['inventory']['low_stock']); self.assertTrue(result['inventory']['expiry_alert']); self.assertTrue(result['approval_required']); self.assertEqual(result['pricing']['status'],'approval_required')
    def test_expired_does_not_recommend_selling(self):
        s=MerchantSnapshot(product_id='p',sales=[0,0],on_hand=10,reserved=0,incoming=0,lead_days=1,daily_error_std=0,pack_size=1,cost_paise=500,current_paise=800,mrp_paise=900,min_margin_bps=0,days_to_expiry=0)
        self.assertEqual(analyze(s)['pricing']['status'],'expired')
