"""Single-rider mandatory pickup routing on directed road or labelled fallback matrix."""
import math
from .osrm import Matrix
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


def straight_matrix(nodes,speed):
    distances=[[distance_km(a.lat,a.lon,b.lat,b.lon)*1000 for b in nodes] for a in nodes]
    return Matrix([[d/1000/speed*3600 for d in row] for row in distances],distances,
        'straight-line estimated travel times; not a road route')

def plan_route(req:RouteRequest,matrix:Matrix|None=None):
    nodes=[req.start,*req.pickups,req.destination]
    matrix=matrix or straight_matrix(nodes,req.speed_kmh)
    n=len(nodes)
    if len(matrix.durations)!=n or len(matrix.distances)!=n or any(len(r)!=n for r in [*matrix.durations,*matrix.distances]):
        raise ValueError('Matrix shape does not match stops')
    times=[[100000 if d is None else math.ceil(d/60)+nodes[i].service_min for d in row] for i,row in enumerate(matrix.durations)]
    manager=pywrapcp.RoutingIndexManager(n,1,[0],[n-1]);route=pywrapcp.RoutingModel(manager)
    callback=route.RegisterTransitCallback(lambda i,j:times[manager.IndexToNode(i)][manager.IndexToNode(j)])
    route.SetArcCostEvaluatorOfAllVehicles(callback)
    route.AddDimension(callback,1440,1440,False,'time')
    dimension=route.GetDimensionOrDie('time')
    for i,node in enumerate(nodes):
        idx=route.Start(0) if i==0 else route.End(0) if i==n-1 else manager.NodeToIndex(i)
        dimension.CumulVar(idx).SetRange(node.earliest_min,node.latest_min)
        if i==0:route.AddVariableMinimizedByFinalizer(dimension.CumulVar(idx))
        if i==n-1:route.AddVariableMinimizedByFinalizer(dimension.CumulVar(idx))
    params=pywrapcp.DefaultRoutingSearchParameters()
    params.first_solution_strategy=routing_enums_pb2.FirstSolutionStrategy.PATH_CHEAPEST_ARC
    params.local_search_metaheuristic=routing_enums_pb2.LocalSearchMetaheuristic.GREEDY_DESCENT
    params.time_limit.FromMilliseconds(500)
    solution=route.SolveWithParameters(params)
    if not solution:return {'status':'infeasible','basis':matrix.basis}
    idx=route.Start(0);result=[];distance=0.;drive=0.
    while True:
        i=manager.IndexToNode(idx);node=nodes[i]
        result.append({'id':node.id,'arrival_min':solution.Min(dimension.CumulVar(idx))})
        if route.IsEnd(idx):break
        nxt=solution.Value(route.NextVar(idx));j=manager.IndexToNode(nxt)
        if matrix.durations[i][j] is None or matrix.distances[i][j] is None:
            return {'status':'infeasible','basis':matrix.basis}
        drive+=matrix.durations[i][j];distance+=matrix.distances[i][j];idx=nxt
    return {'status':'feasible','stops':result,'estimated_travel_and_wait_minutes':result[-1]['arrival_min']-result[0]['arrival_min'],
        'estimated_driving_minutes':math.ceil(drive/60),'distance_km':round(distance/1000,3),
        'distance_type':'straight_line' if matrix.basis.startswith('straight-line') else 'road_network',
        'basis':matrix.basis}
