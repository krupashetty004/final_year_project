"""Single-rider pickup routing on a straight-line travel-time matrix.

This is an approximation and not a road route; all supplied stops are mandatory.
"""
import math
from pydantic import BaseModel,Field,model_validator
from ortools.constraint_solver import pywrapcp,routing_enums_pb2
from app.modules.shopping.snapshot import distance_km

class Stop(BaseModel):
    id:str=Field(min_length=1,max_length=100)
    lat:float=Field(ge=-90,le=90,allow_inf_nan=False)
    lon:float=Field(ge=-180,le=180,allow_inf_nan=False)
    earliest_min:int=Field(default=0,ge=0,le=1440)
    latest_min:int=Field(default=1440,ge=0,le=1440)
    service_min:int=Field(default=0,ge=0,le=180)
    @model_validator(mode='after')
    def check_window(self):
        if self.earliest_min>self.latest_min: raise ValueError('invalid time window')
        return self

class RouteRequest(BaseModel):
    start:Stop
    pickups:list[Stop]=Field(min_length=1,max_length=10)
    destination:Stop
    speed_kmh:float=Field(default=15,gt=0,le=100,allow_inf_nan=False)
    @model_validator(mode='after')
    def unique(self):
        ids=[self.start.id,*[s.id for s in self.pickups],self.destination.id]
        if len(set(ids))!=len(ids): raise ValueError('stop IDs must be unique')
        return self


def plan_route(req:RouteRequest):
    nodes=[req.start,*req.pickups,req.destination]
    times=[[math.ceil(distance_km(a.lat,a.lon,b.lat,b.lon)/req.speed_kmh*60)+a.service_min for b in nodes] for a in nodes]
    manager=pywrapcp.RoutingIndexManager(len(nodes),1,[0],[len(nodes)-1]); route=pywrapcp.RoutingModel(manager)
    callback=route.RegisterTransitCallback(lambda i,j:times[manager.IndexToNode(i)][manager.IndexToNode(j)])
    route.SetArcCostEvaluatorOfAllVehicles(callback); route.AddDimension(callback,1440,1440,False,'time'); dimension=route.GetDimensionOrDie('time')
    for i,node in enumerate(nodes):
        idx=route.Start(0) if i==0 else route.End(0) if i==len(nodes)-1 else manager.NodeToIndex(i)
        dimension.CumulVar(idx).SetRange(node.earliest_min,node.latest_min)
    params=pywrapcp.DefaultRoutingSearchParameters(); params.first_solution_strategy=routing_enums_pb2.FirstSolutionStrategy.PATH_CHEAPEST_ARC; params.time_limit.seconds=2
    solution=route.SolveWithParameters(params)
    if not solution: return {'status':'infeasible','basis':'straight-line estimated travel times'}
    idx=route.Start(0); result=[]
    while True:
        node=nodes[manager.IndexToNode(idx)]; result.append({'id':node.id,'arrival_min':solution.Min(dimension.CumulVar(idx))})
        if route.IsEnd(idx): break
        idx=solution.Value(route.NextVar(idx))
    return {'status':'feasible','stops':result,'estimated_travel_and_wait_minutes':result[-1]['arrival_min']-result[0]['arrival_min'],'basis':'straight-line estimated travel times; not a road route'}
