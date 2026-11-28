import unittest
from app.modules.delivery.routing import RouteRequest,plan_route
from app.modules.language.intent import parse

class RoutingTests(unittest.TestCase):
    def test_pickups_before_destination(self):
        req=RouteRequest(start={'id':'r','lat':12,'lon':77},pickups=[{'id':'a','lat':12.001,'lon':77},{'id':'b','lat':12.002,'lon':77}],destination={'id':'c','lat':12.003,'lon':77})
        result=plan_route(req); self.assertEqual(result['status'],'feasible'); ids=[s['id'] for s in result['stops']]; self.assertEqual(ids[0],'r'); self.assertEqual(ids[-1],'c'); self.assertEqual(set(ids),{'r','a','b','c'})
    def test_impossible_window(self):
        req=RouteRequest(start={'id':'r','lat':12,'lon':77},pickups=[{'id':'a','lat':13,'lon':77,'latest_min':1}],destination={'id':'c','lat':12,'lon':77})
        self.assertEqual(plan_route(req)['status'],'infeasible')
    def test_hindi(self):
        intent=parse('दो किलो चावल','hi'); self.assertEqual(intent.items[0].product,'rice'); self.assertEqual(str(intent.items[0].quantity),'2')
