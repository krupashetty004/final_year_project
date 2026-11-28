"""Eligible rider ranking using explicitly labelled straight-line estimates."""
import math
from pydantic import BaseModel,Field
from app.modules.shopping.snapshot import distance_km

class Rider(BaseModel):
    id:str = Field(min_length=1,max_length=100)
    latitude:float = Field(ge=-90,le=90,allow_inf_nan=False)
    longitude:float = Field(ge=-180,le=180,allow_inf_nan=False)
    available:bool
    capacity_kg:float = Field(gt=0,allow_inf_nan=False)
    active_orders:int = Field(ge=0,le=100)


def rank(riders:list[Rider], pickup_lat:float,pickup_lon:float, load_kg:float, excluded:set[str]|None=None):
    if not -90<=pickup_lat<=90 or not -180<=pickup_lon<=180 or not math.isfinite(load_kg) or load_kg<=0: raise ValueError('invalid pickup or load')
    excluded=excluded or set(); candidates=[]
    for rider in riders:
        if not rider.available or rider.capacity_kg<load_kg or rider.id in excluded: continue
        distance=distance_km(rider.latitude,rider.longitude,pickup_lat,pickup_lon)
        candidates.append({'rider_id':rider.id,'distance_km':round(distance,3),'score':round(distance+2*rider.active_orders,3),'eta_minutes':math.ceil(distance/15*60)+5})
    return {'candidates':sorted(candidates,key=lambda x:(x['score'],x['rider_id'])),'basis':'straight-line simulated estimate; not road routing or an assignment'}
