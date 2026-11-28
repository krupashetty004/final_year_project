"""Shortlist and compare mandatory pickup tours, preserving an honest fallback label."""
from app.core.config import get_settings
from .routing import Stop,RouteRequest,plan_route,straight_matrix
from .osrm import road_matrix,RouterUnavailable,Unreachable
from .dispatch_window import window_fields,meets_limit
from app.modules.shopping.snapshot import distance_km

def rank_routes(profiles,stores,delivery,base_url,max_route_minutes=None):
    start_window,destination_window=window_fields(max_route_minutes)
    # A bounded shortlist limits the matrix request and solver cost.
    if not profiles:return []
    pickups=[Stop(id=str(s['id']),lat=s['latitude'],lon=s['longitude'],service_min=5) for s in stores]
    destination=Stop(id='customer',lat=delivery['latitude'],lon=delivery['longitude'],**destination_window)
    profiles=sorted(profiles,key=lambda r:(min(distance_km(r['latitude'],r['longitude'],s.lat,s.lon) for s in pickups),str(r['user_id'])))[:5]
    starts=[Stop(id='rider',lat=r['latitude'],lon=r['longitude'],**start_window) for r in profiles]
    nodes=[*starts,*pickups,destination]
    fallback=None
    try:matrix=road_matrix(base_url,nodes)
    except Unreachable:
        # NoSegment may concern only one shortlisted rider. Do not invent a path.
        return []
    except RouterUnavailable as e:
        matrix=straight_matrix(nodes,15);fallback=str(e)
    candidates=[]
    common=list(range(len(starts),len(nodes)))
    for i,r in enumerate(profiles):
        result=plan_route(RouteRequest(start=starts[i],pickups=pickups,destination=destination),matrix.subset([i,*common]))
        if not meets_limit(result,max_route_minutes):continue
        if max_route_minutes is not None:result['max_route_minutes']=max_route_minutes
        result['fallback_reason']=fallback
        result['shortlist_size']=len(profiles)
        jobs=int(r.get('recent_assignments',0))
        # Fixed transparent workload penalty, no learned ETA claim.
        score=result['estimated_travel_and_wait_minutes']+2*jobs
        result['dispatch_score']=score;result['recent_assignment_count']=jobs
        candidates.append((score,result['distance_km'],str(r['user_id']),r,result))
    return sorted(candidates,key=lambda x:x[:3])
