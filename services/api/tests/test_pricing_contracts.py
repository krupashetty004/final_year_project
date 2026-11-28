import unittest
from app.modules.pricing.engine import PricingInput, propose
from app.modules.forecasting.contracts import ForecastRequest, ReplenishmentRequest

class ContractTests(unittest.TestCase):
    def test_expiry_proposal_requires_approval_and_limits(self):
        p=propose(PricingInput(cost_paise=5000,current_paise=8000,mrp_paise=9000,min_margin_bps=1000,sellable_qty=20,forecast_daily_qty=1,days_to_expiry=3))
        self.assertEqual(p.proposed_price_paise,7360); self.assertTrue(p.approval_required)
    def test_impossible_and_expired(self):
        base=dict(cost_paise=9000,current_paise=9500,mrp_paise=10000,min_margin_bps=2000,sellable_qty=2,forecast_daily_qty=1)
        self.assertEqual(propose(PricingInput(**base)).status,'no_feasible_price')
        self.assertEqual(propose(PricingInput(**base,days_to_expiry=0)).status,'expired')
    def test_forecast_validation(self):
        with self.assertRaises(ValueError): ForecastRequest(history=[1]*27,last_date='2026-01-01',category='Rice')
        with self.assertRaises(ValueError): ReplenishmentRequest(forecasts=[1],on_hand=1,reserved=2,incoming=0,lead_days=1,daily_error_std=1,pack_size=1)

    def test_competitor_signal_remains_constrained(self):
        base=dict(cost_paise=5000,current_paise=8000,mrp_paise=9000,min_margin_bps=1000,sellable_qty=10,forecast_daily_qty=1)
        self.assertEqual(propose(PricingInput(**base)).status,'no_change')
        p=propose(PricingInput(**base,nearby_median_price_paise=6000))
        self.assertEqual(p.proposed_price_paise,7760)
        self.assertTrue(p.approval_required)
        self.assertEqual(propose(PricingInput(**base,nearby_median_price_paise=8500)).status,'no_change')
        self.assertEqual(propose(PricingInput(**base,nearby_median_price_paise=6000,price_already_changed_today=True)).status,'no_change')
        p=propose(PricingInput(**{**base,'cost_paise':7200},nearby_median_price_paise=6000))
        self.assertGreaterEqual(p.proposed_price_paise,7920)
