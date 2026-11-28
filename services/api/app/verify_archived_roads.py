"""Bounded archived Bengaluru OSM extract; actual local OSRM, no current traffic claim."""
import argparse
import hashlib
import json
from pathlib import Path
from urllib.request import Request,urlopen
from app.modules.delivery.routing import Stop,RouteRequest,plan_route,straight_matrix
from app.modules.delivery.osrm import road_matrix

SOURCE='https://s3.amazonaws.com/metro-extracts.nextzen.org/bengaluru_india.osm.pbf'
SNAPSHOT='2018-01-29'
SIZE=23808913


def acquire(path):
    req=Request(SOURCE,headers={'User-Agent':'RetailConnect academic routing pilot'})
    with urlopen(req,timeout=90) as r:data=r.read(SIZE+1)
    if len(data)!=SIZE or b'OSMHeader' not in data[:100]:raise ValueError('Published archive size or format mismatch')
    path.write_bytes(data)


def evaluate(path,out):
    req=RouteRequest(start=Stop(id='rider',lat=12.9716,lon=77.5946),
        pickups=[Stop(id='shop-a',lat=12.976,lon=77.59,service_min=5),Stop(id='shop-b',lat=12.965,lon=77.58,service_min=5)],
        destination=Stop(id='customer',lat=12.961,lon=77.595))
    nodes=[req.start,*req.pickups,req.destination]
    matrix=road_matrix('http://127.0.0.1:5000',nodes)
    result=plan_route(req,matrix);baseline=plan_route(req,straight_matrix(nodes,15))
    if result['status']!='feasible' or result['distance_type']!='road_network':raise ValueError('No feasible archived road route')
    report={'scope':'Archived actual Bengaluru OSM road graph with hypothetical stops. Old map, not current routing, live traffic or measured ETA.',
      'source':SOURCE,'snapshot':SNAPSHOT,'attribution':'© OpenStreetMap contributors, ODbL: https://www.openstreetmap.org/copyright',
      'graph_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'road':result,'straight_line':baseline}
    out.write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print('REGIONAL_ROAD_REPORT '+json.dumps(report))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--graph',required=True,type=Path);p.add_argument('--acquire',action='store_true');p.add_argument('--output',type=Path);a=p.parse_args()
    if a.acquire:acquire(a.graph)
    elif a.output:evaluate(a.graph,a.output)
    else:p.error('Provide --acquire or --output')
