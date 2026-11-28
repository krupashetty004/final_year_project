"""Actual public regional graph pilot; not measured travel times or live traffic."""
import argparse,hashlib,json
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request,urlopen
from xml.etree import ElementTree
from app.modules.delivery.routing import Stop,RouteRequest,plan_route,straight_matrix
from app.modules.delivery.osrm import road_matrix

QUERY='[out:xml][timeout:60][date:"2025-01-01T00:00:00Z"];way["highway"](12.95,77.56,12.985,77.62);(._;>;);out meta;'
SOURCE='https://overpass-api.de/api/interpreter'


def acquire(path):
    req=Request(SOURCE,data=urlencode({'data':QUERY}).encode(),headers={'User-Agent':'RetailConnect academic regional routing pilot','Content-Type':'application/x-www-form-urlencoded'})
    with urlopen(req,timeout=90) as r:data=r.read(20*1024*1024+1)
    if len(data)>20*1024*1024:raise ValueError('Road graph exceeds pilot bound')
    doc=ElementTree.fromstring(data)
    if doc.tag!='osm' or doc.find('remark') is not None or len(doc.findall('way'))<100:raise ValueError('Incomplete regional road graph')
    path.write_bytes(data)


def evaluate(path,out):
    # Public city-area test coordinates; no customer or private addresses.
    req=RouteRequest(start=Stop(id='rider',lat=12.9716,lon=77.5946),
        pickups=[Stop(id='shop-a',lat=12.976,lon=77.59,service_min=5),Stop(id='shop-b',lat=12.965,lon=77.58,service_min=5)],
        destination=Stop(id='customer',lat=12.961,lon=77.595))
    nodes=[req.start,*req.pickups,req.destination]
    road=road_matrix('http://127.0.0.1:5000',nodes)
    result=plan_route(req,road);baseline=plan_route(req,straight_matrix(nodes,15))
    if result['status']!='feasible' or result['distance_type']!='road_network':raise ValueError('No feasible actual road-network route')
    report={'scope':'Public Bengaluru OSM historical road graph and hypothetical stops. No field delivery, live traffic, or measured ETA accuracy.',
      'source':SOURCE,'query':QUERY,'attribution':'© OpenStreetMap contributors, ODbL: https://www.openstreetmap.org/copyright',
      'graph_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'road':result,'straight_line':baseline}
    out.write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print('REGIONAL_ROAD_REPORT '+json.dumps(report))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--graph',required=True,type=Path);p.add_argument('--acquire',action='store_true');p.add_argument('--output',type=Path);a=p.parse_args()
    if a.acquire:acquire(a.graph)
    elif a.output:evaluate(a.graph,a.output)
    else:p.error('Provide --acquire or --output')
