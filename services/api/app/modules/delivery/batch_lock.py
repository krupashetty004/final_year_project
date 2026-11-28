"""Serialize group custody transitions without locking sibling order rows."""
from sqlalchemy import text
from .batch_gate import check_action
from app.modules.commerce.service import CommerceError


def lock_group(db, delivery):
    if not delivery or not delivery.get('batch_id'):
        return None
    batch=db.execute(text("SELECT * FROM public.delivery_batches WHERE id=:id FOR UPDATE"),{'id':delivery['batch_id']}).mappings().one_or_none()
    if not batch or batch['rider_id']!=delivery['rider_id'] or delivery['order_id'] not in (batch['first_order_id'],batch['second_order_id']):
        raise CommerceError(409,'Delivery group requires reconciliation')
    return batch


def guard(db, delivery, action):
    batch=lock_group(db,delivery)
    if batch is None:return
    first=delivery['order_id']==batch['first_order_id']
    sibling=batch['second_order_id'] if first else batch['first_order_id']
    row=db.execute(text("SELECT batch_id,status FROM public.commerce_deliveries WHERE order_id=:id"),{'id':sibling}).mappings().one_or_none()
    if row is None:raise CommerceError(409,'Missing sibling delivery')
    state=row['status'] if row['batch_id']==batch['id'] else 'released'
    try:check_action(action,state,first)
    except ValueError as exc:raise CommerceError(409,str(exc)) from exc
