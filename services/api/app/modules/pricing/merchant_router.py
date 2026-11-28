from uuid import UUID
from fastapi import APIRouter,Depends
from sqlalchemy.orm import Session
from app.database.session import get_db
from app.modules.auth.router import current_user
from app.modules.commerce.router import transact
from app.models.entities import User
from app.modules.pricing.contracts import ApprovalDecision
from . import merchant_live

router=APIRouter(prefix='/merchant',tags=['merchant intelligence'])

@router.post('/inventory/{inventory_id}/analyze')
def analyze(inventory_id:UUID,user:User=Depends(current_user),db:Session=Depends(get_db)):
    return transact(db,lambda:merchant_live.recommend(db,user,inventory_id))

@router.post('/inventory/{inventory_id}/pricing-decision')
def decision(inventory_id:UUID,payload:ApprovalDecision,user:User=Depends(current_user),db:Session=Depends(get_db)):
    return transact(db,lambda:merchant_live.decide(db,user,inventory_id,payload))
