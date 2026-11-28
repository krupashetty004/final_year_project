from fastapi import APIRouter,Depends,HTTPException,Query
from app.modules.commerce.router import transact
from .discovery import Preferences,preferences,save_preferences,discover
from sqlalchemy.orm import Session
from app.database.session import get_db
from app.modules.auth.router import current_user
from app.modules.shopping.live import catalogue,offers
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

@router.post('/proposal')
def proposal(payload:LiveRequest,user:User=Depends(current_user),db:Session=Depends(get_db)):
    customer(user)
    return propose_live(db,user.id,payload)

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
