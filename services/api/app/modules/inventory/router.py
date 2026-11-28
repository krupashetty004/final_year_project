from uuid import UUID
from fastapi import APIRouter, Depends, Query, HTTPException
from app.modules.auth.router import current_user
from app.models.entities import User
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.models.entities import Product, Store, StoreInventory
from app.schemas.common import ProductRead, StoreSummary

router = APIRouter(prefix="/inventory", tags=["inventory"])


@router.get("/stores", response_model=list[StoreSummary])
def list_stores(db: Session = Depends(get_db), user: User = Depends(current_user), limit: int = Query(100,ge=1,le=200)) -> list[Store]:
    if user.role not in ('owner','admin'):raise HTTPException(403,'Merchant role required')
    stmt=select(Store)
    if user.role=='owner':stmt=stmt.where(Store.owner_id==user.id)
    return list(db.scalars(stmt.order_by(Store.store_code).limit(limit)).all())


@router.get("/products", response_model=list[ProductRead])
def list_products(
    search: str = Query(default="", max_length=120),
    category: str = Query(default="", max_length=80),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
) -> list[Product]:
    if user.role not in ('owner','admin'):raise HTTPException(403,'Merchant role required')
    stmt = select(Product)
    if search:
        stmt = stmt.where(Product.name.ilike(f"%{search}%") | Product.brand.ilike(f"%{search}%"))
    if category:
        stmt = stmt.where(Product.category == category)
    stmt = stmt.order_by(Product.sku_code).offset(offset).limit(limit)
    return list(db.scalars(stmt).all())


@router.get("/stores/{store_id}/summary")
def get_store_inventory_summary(store_id: UUID, db: Session = Depends(get_db), user: User = Depends(current_user)) -> dict:
    store = db.get(Store, store_id)
    if store is None or (user.role != 'admin' and (user.role != 'owner' or store.owner_id != user.id)):
        raise HTTPException(status_code=404, detail='Store not found')
    rows = list(db.scalars(select(StoreInventory).where(StoreInventory.store_id == store_id)).all())
    low_stock = sum(1 for r in rows if 0 < r.available_qty - r.reserved_qty <= r.reorder_point_qty)
    out_of_stock = sum(1 for r in rows if r.available_qty - r.reserved_qty <= 0)
    return {
        "store_id": str(store_id),
        "total_products": len(rows),
        "low_stock_products": low_stock,
        "out_of_stock_products": out_of_stock,
    }
