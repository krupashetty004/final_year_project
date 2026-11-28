import unittest
from app.modules.language.intent import parse
from app.modules.delivery.allocation import Rider, rank

class Tests(unittest.TestCase):
    def test_code_mixed(self):
        v=parse('Eradu kg rice matte one litre oil beku','kn')
        self.assertEqual([(x.product,str(x.quantity),x.unit) for x in v.items],[('rice','2','kg'),('oil','1','l')]); self.assertEqual(v.action,'shopping')
    def test_ambiguity(self):
        self.assertEqual(parse('some rice','en').action,'clarification')
    def test_rider_availability_and_reassign(self):
        a=Rider(id='a',latitude=12,longitude=77,available=True,capacity_kg=5,active_orders=0)
        b=Rider(id='b',latitude=12,longitude=77,available=False,capacity_kg=5,active_orders=0)
        self.assertEqual([x['rider_id'] for x in rank([a,b],12,77,1)['candidates']],['a'])
        self.assertFalse(rank([a],12,77,1,{'a'})['candidates'])
