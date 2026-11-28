"""Preserve the damaged portion of each original reservation for return audit."""
from alembic import op

revision='0018_partial_damage'
down_revision='0017_partial_refunds'
branch_labels=None
depends_on=None


def upgrade():
    op.execute("""ALTER TABLE public.commerce_batch_reservations
      ADD COLUMN written_off_qty numeric(12,3) NOT NULL DEFAULT 0,
      ADD CONSTRAINT commerce_reservation_writeoff_check CHECK(written_off_qty>=0 AND written_off_qty<=quantity
        AND (written_off_qty=0 OR status IN ('released','consumed')))""")
    op.execute("""UPDATE public.commerce_batch_reservations r SET written_off_qty=r.quantity
      WHERE r.status='consumed' AND EXISTS(SELECT 1 FROM public.commerce_inventory_events e
      WHERE e.order_item_id=r.order_item_id AND e.event='ORDER_RETURN_WRITEOFF')""")


def downgrade():
    raise RuntimeError('Physical write-off audit history must be preserved')
