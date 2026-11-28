"""Add transactional commerce tables; existing application tables are unchanged.

Revision ID: 0003_commerce_core
Revises: 0002_secure_alembic_version
"""
from alembic import op
revision='0003_commerce_core'
down_revision='0002_secure_alembic_version'
branch_labels=None
depends_on=None


def upgrade():
    op.execute('''CREATE TABLE public.commerce_orders (
      id uuid PRIMARY KEY, customer_id uuid NOT NULL REFERENCES public.users(id),
      idempotency_key varchar(128) NOT NULL, request_hash varchar(64) NOT NULL,
      status varchar(24) NOT NULL CHECK(status IN ('reserved','cancelled','prepared')),
      payment_method varchar(8) NOT NULL CHECK(payment_method='COD'),
      total_paise bigint NOT NULL CHECK(total_paise >= 0),
      created_at timestamptz NOT NULL DEFAULT now(), expires_at timestamptz NOT NULL,
      UNIQUE(customer_id,idempotency_key))''')
    op.execute('''CREATE TABLE public.commerce_order_items (
      id uuid PRIMARY KEY, order_id uuid NOT NULL REFERENCES public.commerce_orders(id),
      inventory_id uuid NOT NULL REFERENCES public.store_inventory(id),
      store_id uuid NOT NULL REFERENCES public.stores(id), product_id uuid NOT NULL REFERENCES public.products(id),
      quantity numeric(12,3) NOT NULL CHECK(quantity>0), unit_type varchar(16) NOT NULL,
      unit_price_paise integer NOT NULL CHECK(unit_price_paise>0), total_paise bigint NOT NULL CHECK(total_paise>0),
      status varchar(16) NOT NULL CHECK(status IN ('reserved','cancelled','prepared')),
      UNIQUE(order_id,inventory_id))''')
    op.execute('''CREATE TABLE public.commerce_batch_reservations (
      id uuid PRIMARY KEY, order_item_id uuid NOT NULL REFERENCES public.commerce_order_items(id),
      batch_id uuid NOT NULL REFERENCES public.stock_batches(id), quantity numeric(12,3) NOT NULL CHECK(quantity>0),
      status varchar(16) NOT NULL CHECK(status IN ('reserved','released','consumed')),
      UNIQUE(order_item_id,batch_id))''')
    op.execute('CREATE INDEX idx_commerce_items_order_store ON public.commerce_order_items(order_id,store_id)')
    op.execute('CREATE INDEX idx_commerce_reservations_batch_status ON public.commerce_batch_reservations(batch_id,status)')
    for table in ('commerce_orders','commerce_order_items','commerce_batch_reservations'):
        op.execute(f'ALTER TABLE public.{table} ENABLE ROW LEVEL SECURITY')
        op.execute(f'REVOKE ALL ON TABLE public.{table} FROM PUBLIC, anon, authenticated')


def downgrade():
    raise RuntimeError('Commerce data cannot be dropped by automated downgrade')
