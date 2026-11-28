import httpx
import pytest
from app.modules.delivery.osrm import road_matrix,Matrix,Unreachable,RouterUnavailable
from app.modules.delivery.routing import Stop,RouteRequest,plan_route

def req():
    return RouteRequest(start=Stop(id='r',lat=12,lon=77),
      pickups=[Stop(id='a',lat=12.01,lon=77,service_min=5),Stop(id='b',lat=12.02,lon=77)],
      destination=Stop(id='c',lat=12.03,lon=77))

def test_osrm_directed_matrix():
    r=req();nodes=[r.start,*r.pickups,r.destination]
    def handler(request):
        assert '/table/v1/driving/77.000000,12.000000' in str(request.url)
        return httpx.Response(200,json={'code':'Ok','durations':[[0,60,600,None],[60,0,60,600],[60,600,0,60],[None,None,None,0]],
            'distances':[[0,100,1000,None],[100,0,100,1000],[100,1000,0,100],[None,None,None,0]]})
    with httpx.Client(transport=httpx.MockTransport(handler)) as c:
        matrix=road_matrix('http://127.0.0.1:5000',nodes,c)
    result=plan_route(r,matrix)
    assert result['distance_type']=='road_network'
    assert [x['id'] for x in result['stops']]==['r','a','b','c']
    assert result['distance_km']==.3

def test_disconnected_not_fabricated():
    r=req();m=Matrix([[0,None,None,None],[None,0,None,None],[None,None,0,None],[None,None,None,0]],[[0,None,None,None],[None,0,None,None],[None,None,0,None],[None,None,None,0]])
    assert plan_route(r,m)['status']=='infeasible'

def test_public_provider_disabled():
    r=req()
    with pytest.raises(RouterUnavailable):road_matrix('https://router.project-osrm.org',[r.start,r.destination])

def test_osrm_no_segment():
    r=req()
    with httpx.Client(transport=httpx.MockTransport(lambda request:httpx.Response(400,json={'code':'NoSegment'}))) as c:
        with pytest.raises(Unreachable):road_matrix('http://localhost:5000',[r.start,r.destination],c)

def test_fallback_label():
    result=plan_route(req())
    assert result['distance_type']=='straight_line'
