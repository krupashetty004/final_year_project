import sys, unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[3]))
from ml.forecasting.selection import select_forecaster

class SelectionTests(unittest.TestCase):
    def test_selects_matching_unit_horizon_and_available(self):
        report={'series':10,'metrics_by_horizon_and_unit':{'7':{'kg':{'tsb':{'mae':1},'lightgbm':{'mae':2}}}}}
        self.assertEqual(select_forecaster(report,7,'kg',['lightgbm'])['model'],'lightgbm')
        with self.assertRaises(ValueError): select_forecaster(report,14,'kg',['tsb'])
