import unittest
from app.modules.shopping.basket import BasketRequest,optimize_basket

class BasketTests(unittest.TestCase):
    def setUp(self):
        self.items=[{'product_id':'rice','quantity_milli':1000,'unit_type':'kg'},{'product_id':'oil','quantity_milli':1000,'unit_type':'pcs'}]
        self.offers=[{'store_id':s,'product_id':p,'unit_type':u,'available_milli':2000,'unit_price_paise':price,'delivery_paise':fee,'eta_minutes':eta} for s,p,u,price,fee,eta in [('A','rice','kg',100,10,20),('A','oil','pcs',400,10,20),('B','rice','kg',300,10,10),('B','oil','pcs',100,10,10)]]
    def test_multi_and_single_store(self):
        a=optimize_basket(BasketRequest(items=self.items,offers=self.offers))
        self.assertEqual(a['total_paise'],220); self.assertEqual(a['stores'],['A','B'])
        b=optimize_basket(BasketRequest(items=self.items,offers=self.offers,strategy='single_store'))
        self.assertEqual(b['stores'],['B']); self.assertEqual(b['total_paise'],410)
    def test_budget_and_stock(self):
        self.assertEqual(optimize_basket(BasketRequest(items=self.items,offers=self.offers,budget_paise=100))['status'],'infeasible')
        self.assertEqual(optimize_basket(BasketRequest(items=self.items,offers=[]))['status'],'unavailable')

    def test_dispatch_store_limit(self):
        items=[{'product_id':str(i),'quantity_milli':1000,'unit_type':'pcs'} for i in range(11)]
        offers=[{'store_id':str(i),'product_id':str(i),'unit_type':'pcs','available_milli':1000,
            'unit_price_paise':100,'delivery_paise':0,'eta_minutes':1} for i in range(11)]
        self.assertEqual(optimize_basket(BasketRequest(items=items,offers=offers))['status'],'infeasible')
