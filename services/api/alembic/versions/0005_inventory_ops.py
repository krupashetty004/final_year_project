"""Merchant stock operations, audited and idempotent.
Revision ID: 0005_inventory_ops
Revises: 0004_delivery_lifecycle
"""
from alembic import op
revision='0005_inventory_ops'
down_revision='0004_delivery_lifecycle'
branch_labels=None
depends_on=None

def upgrade():
    op.execute("""CREATE TABLE public.merchant_stock_operations (
      id uuid PRIMARY KEY, inventory_id uuid NOT NULL REFERENCES public.store_inventory(id),
      actor_id uuid NOT NULL REFERENCES public.users(id),
      operation varchar(24) NOT NULL CHECK(operation IN ('STOCK_ADDED','OFFLINE_SALE')),
      quantity_delta numeric(12,3) NOT NULL CHECK(quantity_delta<>0),
      request_hash varchar(64) NOT NULL, detail jsonb NOT NULL,
      created_at timestamptz NOT NULL DEFAULT now())""")
    op.execute('CREATE INDEX idx_merchant_ops_inventory_time ON public.merchant_stock_operations(inventory_id,created_at DESC)')
    op.execute('CREATE INDEX idx_merchant_ops_actor ON public.merchant_stock_operations(actor_id)')
    op.execute('ALTER TABLE public.merchant_stock_operations ENABLE ROW LEVEL SECURITY')
    op.execute('REVOKE ALL ON TABLE public.merchant_stock_operations FROM PUBLIC, anon, authenticated')
    op.execute('CREATE INDEX IF NOT EXISTS idx_stock_batches_inventory ON public.stock_batches(store_inventory_id)')
    op.execute('CREATE INDEX IF NOT EXISTS idx_sales_customer ON public.sales(customer_id)')

def downgrade():
    raise RuntimeError('Inventory audit history cannot be dropped automatically')
