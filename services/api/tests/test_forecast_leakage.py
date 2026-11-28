import sys
from pathlib import Path
import unittest
import pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from ml.forecasting.train import add_features

class LeakageTests(unittest.TestCase):
    def test_current_target_does_not_change_current_features(self):
        frame = pd.DataFrame({'day':pd.date_range('2026-01-01',periods=40), 'store_id':'s', 'product_id':'p', 'category_code':0, 'quantity':[1.0]*40})
        original = add_features(frame)
        frame.loc[39,'quantity'] = 9000.0
        changed = add_features(frame)
        cols = ['lag1','lag7','lag14','mean7','mean28','nonzero28']
        self.assertEqual(original.iloc[-1][cols].tolist(),changed.iloc[-1][cols].tolist())
