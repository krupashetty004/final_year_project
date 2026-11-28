"""Role-scoped proactive alerts and merchant business summary."""
from uuid import UUID
from fastapi import APIRouter,Depends,HTTPException
from sqlalchemy.orm import Session
from app.database.session import get_db
from app.modules.auth.router import current_user
from app.models.entities import User
from app.modules.commerce.router import transact
from app.modules.commerce.service import CommerceError
from .proactive import run
from .business_advisor import report as advisor_report
from .waste_live import report as waste_report

router=APIRouter(prefix='/intelligence',tags=['proactive intelligence'])

def store_scope(db,user,store_id):
    if user.role not in ('owner','admin'):raise HTTPException(403,'Merchant role required')
    if not run(db,"SELECT id FROM public.stores WHERE id=:id AND (:admin OR owner_id=:owner)",
        id=store_id,admin=user.role=='admin',owner=user.id).scalar_one_or_none():
        raise HTTPException(404,'Store not found')

@router.get('/stores/{store_id}/alerts')
def alerts(store_id:UUID,user:User=Depends(current_user),db:Session=Depends(get_db)):
    store_scope(db,user,store_id)
    return [dict(r) for r in run(db,"""SELECT a.id,a.inventory_id,a.kind,a.severity,a.detail,a.created_at,a.acknowledged_at,p.name
      FROM public.proactive_alerts a JOIN public.store_inventory i ON i.id=a.inventory_id
      JOIN public.products p ON p.id=i.product_id WHERE a.store_id=:id
      ORDER BY (a.acknowledged_at IS NULL) DESC,a.created_at DESC LIMIT 100""",id=store_id).mappings().all()]

@router.get('/stores/{store_id}/summary')
def summary(store_id:UUID,user:User=Depends(current_user),db:Session=Depends(get_db)):
    store_scope(db,user,store_id)
    sales=run(db,"""SELECT count(*) AS sale_rows,COALESCE(sum(total_revenue_paise),0) AS revenue_paise,
      COALESCE(sum(total_revenue_paise-quantity*unit_cost_paise),0) AS estimated_gross_profit_paise,
      count(*) FILTER (WHERE is_synthetic) AS synthetic_sale_rows FROM public.sales
      WHERE store_id=:id AND sold_at_utc>=now()-interval '30 days'""",id=store_id).mappings().one()
    checks=run(db,"""SELECT count(*) AS inventory_items,count(c.inventory_id) AS checked_items,max(c.checked_at) AS last_check
       FROM public.store_inventory i LEFT JOIN public.proactive_inventory_checks c ON c.inventory_id=i.id
       WHERE i.store_id=:id""",id=store_id).mappings().one()
    counts=run(db,"""SELECT kind,count(*) AS count FROM public.proactive_alerts
       WHERE store_id=:id AND acknowledged_at IS NULL AND created_at>=now()-interval '7 days'
       GROUP BY kind ORDER BY kind""",id=store_id).mappings().all()
    return {'sales_30d':dict(sales),'checks':dict(checks),'unacknowledged_alerts_7d':[dict(c) for c in counts],
        'advisor':advisor_report(db,store_id),
        'notice':'Recorded gross profit before delivery, wastage and operating expenses; synthetic records labelled. Alerts are review prompts, not confirmed losses or savings.'}

@router.get('/stores/{store_id}/waste-plan')
def waste_plan(store_id:UUID,user:User=Depends(current_user),db:Session=Depends(get_db)):
    store_scope(db,user,store_id)
    return waste_report(db,store_id)

@router.get('/admin/alerts')
def admin_alerts(user:User=Depends(current_user),db:Session=Depends(get_db)):
    if user.role!='admin':raise HTTPException(403,'Admin role required')
    return [dict(r) for r in run(db,"""SELECT id,order_id,kind,severity,detail,created_at,acknowledged_at
       FROM public.proactive_alerts WHERE order_id IS NOT NULL
       ORDER BY (acknowledged_at IS NULL) DESC,created_at DESC LIMIT 100""").mappings().all()]

@router.get('/admin/worker-runs')
def worker_runs(user:User=Depends(current_user),db:Session=Depends(get_db)):
    if user.role!='admin':raise HTTPException(403,'Admin role required')
    return [dict(r) for r in run(db,"SELECT id,started_at,finished_at,status,counts FROM public.proactive_worker_runs ORDER BY finished_at DESC LIMIT 20").mappings().all()]

@router.post('/alerts/{alert_id}/acknowledge')
def acknowledge(alert_id:UUID,user:User=Depends(current_user),db:Session=Depends(get_db)):
    if user.role not in ('owner','admin'):raise HTTPException(403,'Role not authorized')
    def operation():
        found=run(db,"""UPDATE public.proactive_alerts a SET acknowledged_at=COALESCE(acknowledged_at,now()),
           acknowledged_by=COALESCE(acknowledged_by,:actor) WHERE a.id=:id AND
           (:admin OR EXISTS(SELECT 1 FROM public.stores s WHERE s.id=a.store_id AND s.owner_id=:actor))
           RETURNING a.id""",id=alert_id,actor=user.id,admin=user.role=='admin').scalar_one_or_none()
        if not found:raise CommerceError(404,'Alert not found')
        return {'acknowledged':True,'notice':'Acknowledgement is not resolution or stock modification'}
    return transact(db,operation)
