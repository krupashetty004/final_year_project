import sys, unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[3]))
from app.modules.shopping.recommend import recommend
from app.modules.shopping.snapshot import distance_km

class SyntheticSearchTests(unittest.TestCase):
    def test_catalogue_search(self):
        db=Path(__file__).resolve().parents[3]/'database/retail_connect.sqlite'
        result=recommend(db,query='rice',preferred_categories=['Rice and grains'],limit=3)
        self.assertTrue(result); self.assertTrue(all('rice' in (x['name']+' '+x['category']).lower() for x in result))
    def test_distance(self):
        self.assertEqual(distance_km(12,77,12,77),0)
