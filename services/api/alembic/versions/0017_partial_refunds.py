"""Preserve existing refund records and allow multiple positive refund attestations."""
from alembic import op

revision='0017_partial_refunds'
down_revision='0016_refund_reconciliation'
branch_labels=None
depends_on=None


def upgrade():
    op.execute("""ALTER TABLE public.commerce_payments DROP CONSTRAINT commerce_payments_status_check,
      ADD CONSTRAINT commerce_payments_status_check CHECK(status IN ('pending','cash_reported','collected','cancelled','partially_refunded','refunded'))""")
    op.execute("""ALTER TABLE public.commerce_refunds DROP CONSTRAINT commerce_refunds_pkey,
      DROP CONSTRAINT commerce_refunds_resolution_id_key, ADD PRIMARY KEY(resolution_id)""")
    op.execute("CREATE INDEX ix_commerce_refunds_order_id ON public.commerce_refunds(order_id)")


def downgrade():
    raise RuntimeError('Refund history must not be discarded')
