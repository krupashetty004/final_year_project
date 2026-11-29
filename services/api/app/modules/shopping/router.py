from fastapi import APIRouter,Depends,HTTPException,Query
from app.modules.commerce.router import transact
from .discovery import Preferences,preferences,save_preferences,discover
from sqlalchemy.orm import Session
from uuid import UUID
from pydantic import BaseModel,Field
from app.agents import orchestration
from app.database.session import get_db
from app.modules.auth.router import current_user
from app.modules.shopping.live import catalogue,offers
from .storefront import storefront
from app.agents.live_coordinator import LiveRequest,propose_live
from app.models.entities import User

router=APIRouter(prefix='/shopping',tags=['shopping'])

def customer(user):
    if user.role!='customer': raise HTTPException(403,'Customer role required')

@router.get('/catalogue')
def search(q:str=Query('',max_length=120),limit:int=Query(25,ge=1,le=100),
           user:User=Depends(current_user),db:Session=Depends(get_db)):
    customer(user)
    return catalogue(db,user.id,q,limit)

@router.get('/storefront')
def storefront_search(q:str=Query('',max_length=120),
                      lat:float|None=Query(None,ge=-90,le=90,allow_inf_nan=False),
                      lon:float|None=Query(None,ge=-180,le=180,allow_inf_nan=False),
                      user:User=Depends(current_user),db:Session=Depends(get_db)):
    customer(user)
    if (lat is None) != (lon is None):
        raise HTTPException(422,'Provide both latitude and longitude')
    try:
        return storefront(db,user.id,q,lat,lon)
    except ValueError as exc:
        raise HTTPException(422,str(exc)) from exc

@router.post('/proposal')
def proposal(payload:LiveRequest,user:User=Depends(current_user),db:Session=Depends(get_db)):
    customer(user)
    return transact(db,lambda:orchestration.propose(db,user.id,payload))

@router.get('/preferences')
def get_preferences(user:User=Depends(current_user),db:Session=Depends(get_db)):
    customer(user)
    return preferences(db,user.id)

@router.put('/preferences')
def put_preferences(payload:Preferences,user:User=Depends(current_user),db:Session=Depends(get_db)):
    customer(user)
    return transact(db,lambda:save_preferences(db,user.id,payload))

@router.get('/discover')
def discovery(lat:float=Query(ge=-90,le=90,allow_inf_nan=False),lon:float=Query(ge=-180,le=180,allow_inf_nan=False),
              q:str=Query('',max_length=120),budget_paise:int|None=Query(None,gt=0,le=100000000),
              limit:int=Query(20,ge=1,le=50),user:User=Depends(current_user),db:Session=Depends(get_db)):
    customer(user)
    try:return discover(db,user.id,q,lat,lon,budget_paise,limit)
    except ValueError as e:raise HTTPException(422,str(e)) from e

class Revision(BaseModel):
    revision:int=Field(ge=1,le=3)

@router.post('/sessions/{session_id}/approve')
def approve(session_id:UUID,payload:Revision,user:User=Depends(current_user),db:Session=Depends(get_db)):
    customer(user)
    return transact(db,lambda:orchestration.approve(db,user.id,session_id,payload.revision))

@router.post('/sessions/{session_id}/replan')
def replan(session_id:UUID,payload:Revision,user:User=Depends(current_user),db:Session=Depends(get_db)):
    customer(user)
    return transact(db,lambda:orchestration.replan(db,user.id,session_id,payload.revision))

@router.get('/sessions')
def sessions(user:User=Depends(current_user),db:Session=Depends(get_db)):
    customer(user)
    return orchestration.history(db,user.id)

@router.get('/sessions/{session_id}')
def session_details(session_id:UUID,user:User=Depends(current_user),db:Session=Depends(get_db)):
    customer(user)
    return transact(db,lambda:orchestration.inspect(db,user.id,session_id))

@router.get('/admin/agent-metrics')
def agent_metrics(user:User=Depends(current_user),db:Session=Depends(get_db)):
    if user.role!='admin':raise HTTPException(403,'Admin role required')
    from sqlalchemy import text
    return [dict(r) for r in db.execute(text("""SELECT tool_name,outcome,count(*) AS calls,
      avg(duration_ms) AS mean_duration_ms FROM public.shopping_agent_tool_calls GROUP BY tool_name,outcome
      ORDER BY tool_name,outcome""")).mappings().all()]
