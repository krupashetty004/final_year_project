import sys
from pathlib import Path
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from ml.forecasting.inference import replenishment

class ReplenishmentTests(unittest.TestCase):
    def test_packs_and_reservations(self):
        result = replenishment([2, 2, 2], 5, 1, 0, 3, 0, 4)
        self.assertEqual(result['order_quantity'], 4)
        self.assertEqual(result['net_stock'], 4)
    def test_invalid_stock(self):
        with self.assertRaises(ValueError):
            replenishment([1], 1, 2, 0, 1, 0, 1)
