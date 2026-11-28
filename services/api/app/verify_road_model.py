"""Actual loopback OSRM and OR-Tools over explicitly artificial road geometry."""
import json
import os
from pathlib import Path
from time import monotonic
from app.modules.delivery.routing import Stop,RouteRequest,plan_route,straight_matrix
from app.modules.delivery.osrm import road_matrix,Unreachable
from app.modules.delivery.dispatch import rank_routes

def main():
    req=RouteRequest(start=Stop(id='rider',lat=12,lon=77),
        pickups=[Stop(id='b',lat=12.01,lon=77.01,service_min=5),Stop(id='a',lat=12.01,lon=77,service_min=5)],
        destination=Stop(id='customer',lat=12,lon=77.01))
    nodes=[req.start,*req.pickups,req.destination]
    t=monotonic()
    matrix=road_matrix('http://127.0.0.1:5000',nodes)
    matrix_ms=round((monotonic()-t)*1000,2)
    straight=straight_matrix(nodes,15)
    assert matrix.distances[0][-1]>2*straight.distances[0][-1]
    result=plan_route(req,matrix)
    assert result['status']=='feasible' and result['distance_type']=='road_network'
    assert [x['id'] for x in result['stops']]==['rider','a','b','customer']
    profiles=[{'user_id':'fixture-rider','latitude':12,'longitude':77,'recent_assignments':0}]
    stores=[{'id':'a','latitude':12.01,'longitude':77},{'id':'b','latitude':12.01,'longitude':77.01}]
    ranked=rank_routes(profiles,stores,{'latitude':12,'longitude':77.01},'http://127.0.0.1:5000')
    assert ranked and ranked[0][-1]['distance_type']=='road_network' and ranked[0][-1]['fallback_reason'] is None
    try:road_matrix('http://127.0.0.1:5000',[req.start,Stop(id='outside',lat=15,lon=80)])
    except Unreachable:pass
    else:raise AssertionError('Off-network stop should not be routable')
    report={'scope':'Real OSRM engine and OR-Tools on synthetic OSM-format fixture; not actual regional roads or delivery ETA accuracy',
      'matrix_latency_ms':matrix_ms,'road_direct_km':matrix.distances[0][-1]/1000,
      'straight_direct_km':straight.distances[0][-1]/1000,'route':result,'dispatch_route':ranked[0][-1]}
    Path(os.environ['ROAD_REPORT_PATH']).write_text(json.dumps(report,indent=2)+'\n')
    print('Verified actual OSRM matrix, detour, mandatory pickup order, dispatch and off-network rejection.')
    print(json.dumps(report))
if __name__=='__main__':main()
