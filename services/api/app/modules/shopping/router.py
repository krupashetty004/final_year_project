from fastapi import APIRouter,Depends,HTTPException,Query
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
