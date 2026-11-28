"""Preserve full COD refund evidence and damaged-return inventory write-offs."""
from alembic import op

revision='0016_refund_reconciliation'
down_revision='0015_delivery_batches'
branch_labels=None
depends_on=None


def upgrade():
    op.execute("""ALTER TABLE public.commerce_payments DROP CONSTRAINT commerce_payments_status_check,
      ADD CONSTRAINT commerce_payments_status_check CHECK(status IN ('pending','cash_reported','collected','cancelled','refunded'))""")
    op.execute("""ALTER TABLE public.commerce_inventory_events DROP CONSTRAINT commerce_inventory_events_event_check,
      ADD CONSTRAINT commerce_inventory_events_event_check CHECK(event IN ('ORDER_FULFILLED','ORDER_RETURN_WRITEOFF'))""")
    op.execute("""CREATE TABLE public.commerce_refunds (
      order_id uuid PRIMARY KEY REFERENCES public.commerce_payments(order_id),
      resolution_id uuid NOT NULL UNIQUE,
      actor_id uuid NOT NULL REFERENCES public.users(id),
      amount_paise bigint NOT NULL CHECK(amount_paise>0),
      reason text NOT NULL CHECK(length(reason) BETWEEN 5 AND 350),
      created_at timestamptz NOT NULL DEFAULT now())""")
    op.execute("ALTER TABLE public.commerce_refunds ENABLE ROW LEVEL SECURITY")
    op.execute("REVOKE ALL ON TABLE public.commerce_refunds FROM PUBLIC, anon, authenticated, service_role")


def downgrade():
    raise RuntimeError('Refund and stock write-off audit history must not be discarded')
