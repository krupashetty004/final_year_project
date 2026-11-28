from datetime import datetime,time,timedelta,timezone
from uuid import UUID
from fastapi import APIRouter,Depends,HTTPException,Query
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.database.session import get_db
from app.models.entities import Sale,Store,StoreInventory,User
from app.modules.auth.router import current_user
from app.modules.forecasting.live_selection import select_live
from app.modules.forecasting.history import observed_history

router=APIRouter(prefix='/forecasting',tags=['forecasting'])

@router.get('/status')
def forecasting_module_status():
    return {'module':'forecasting','available_api_models':['tsb','moving_average','seasonal_naive','seasonal_trend'],'trained_lightgbm':'available offline when artifact configured; not served by this endpoint'}

@router.get('/stores/{store_id}/products/{product_id}')
def forecast_store_product(store_id:UUID,product_id:UUID,horizon:int=Query(default=7,ge=1,le=30),history_days:int=Query(default=90,ge=28,le=365),user:User=Depends(current_user),db:Session=Depends(get_db)):
    store=db.get(Store,store_id)
    if store is None or (user.role!='admin' and (user.role!='owner' or store.owner_id!=user.id)):
        raise HTTPException(404,'Store not found')
    inventory=db.scalar(select(StoreInventory).where(StoreInventory.store_id==store_id,StoreInventory.product_id==product_id))
    if inventory is None: raise HTTPException(404,'Product inventory not found')
    end=datetime.combine(datetime.now(timezone.utc).date(),time.min,tzinfo=timezone.utc)
    start=end-timedelta(days=history_days)
    rows=db.execute(select(Sale.sold_at_utc,Sale.quantity,Sale.unit_type).where(Sale.store_id==store_id,Sale.product_id==product_id,Sale.sold_at_utc>=start,Sale.sold_at_utc<end)).all()
    if not rows: raise HTTPException(422,'Insufficient recorded sales history')
    daily=[0.0]*history_days
    for timestamp,quantity,unit in rows:
        if unit!=inventory.unit_type: raise HTTPException(409,'Sales quantity units conflict with inventory')
        offset=(timestamp.astimezone(timezone.utc).date()-start.date()).days
        if 0<=offset<history_days: daily[offset]+=float(quantity)
    try: daily=observed_history(daily)
    except ValueError as exc: raise HTTPException(422,'Insufficient or invalid observed sales history') from exc
    selection=select_live(daily,horizon)
    return {'store_id':str(store_id),'product_id':str(product_id),'model':selection['model'],'model_selection':{k:v for k,v in selection.items() if k!='forecast_daily'},'unit':inventory.unit_type,'history_start_utc':start.date().isoformat(),'history_end_exclusive_utc':end.date().isoformat(),'forecast_daily':selection['forecast_daily'],'unknown_leading_days':sum(v is None for v in daily),'on_hand':str(inventory.available_qty),'reserved':str(inventory.reserved_qty),'sellable_stock':str(inventory.available_qty-inventory.reserved_qty),'limitations':['Days before the first positive sale in the requested window are unknown; later days without recorded sales are zero observed sales, not confirmed zero demand. Stockouts are not distinguished.','Forecast is a historical model estimate, not a reservation or guarantee.']}
