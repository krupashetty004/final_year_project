"""Add delivery, COD settlement, notifications and fulfillment events.

Revision ID: 0004_delivery_lifecycle
Revises: 0003_commerce_core
"""
from alembic import op

revision = "0004_delivery_lifecycle"
down_revision = "0003_commerce_core"
branch_labels = None
depends_on = None

def upgrade():
    op.execute("""ALTER TABLE public.commerce_orders DROP CONSTRAINT commerce_orders_status_check,
        ADD CONSTRAINT commerce_orders_status_check CHECK (status IN ('reserved','cancelled','prepared','picking_up','picked_up','delivered'))""")
    op.execute("""ALTER TABLE public.commerce_order_items DROP CONSTRAINT commerce_order_items_status_check,
        ADD CONSTRAINT commerce_order_items_status_check CHECK (status IN ('reserved','cancelled','prepared','delivered'))""")
    op.execute("""CREATE TABLE public.commerce_riders (
        user_id uuid PRIMARY KEY REFERENCES public.users(id),
        latitude double precision NOT NULL CHECK(latitude BETWEEN -90 AND 90),
        longitude double precision NOT NULL CHECK(longitude BETWEEN -180 AND 180),
        capacity_kg numeric(8,3) NOT NULL CHECK(capacity_kg>0 AND capacity_kg<=100),
        available boolean NOT NULL DEFAULT false,
        updated_at timestamptz NOT NULL DEFAULT now())""")
    op.execute("""CREATE TABLE public.commerce_deliveries (
        order_id uuid PRIMARY KEY REFERENCES public.commerce_orders(id),
        address text NOT NULL CHECK(length(address) BETWEEN 5 AND 500),
        latitude double precision NOT NULL CHECK(latitude BETWEEN -90 AND 90),
        longitude double precision NOT NULL CHECK(longitude BETWEEN -180 AND 180),
        fee_paise bigint NOT NULL CHECK(fee_paise>=0),
        status varchar(24) NOT NULL CHECK(status IN ('awaiting_assignment','assigned','accepted','picking_up','picked_up','arrived','delivered','cancelled')),
        rider_id uuid REFERENCES public.commerce_riders(user_id),
        load_kg numeric(8,3) CHECK(load_kg>0),
        route jsonb,
        updated_at timestamptz NOT NULL DEFAULT now())""")
    op.execute("""CREATE UNIQUE INDEX uq_commerce_rider_active_delivery ON public.commerce_deliveries(rider_id)
        WHERE status IN ('assigned','accepted','picking_up','picked_up','arrived')""")
    op.execute("""CREATE TABLE public.commerce_pickups (
        order_id uuid NOT NULL REFERENCES public.commerce_deliveries(order_id),
        store_id uuid NOT NULL REFERENCES public.stores(id),
        collected_at timestamptz,
        PRIMARY KEY(order_id,store_id))""")
    op.execute("""CREATE TABLE public.commerce_payments (
        order_id uuid PRIMARY KEY REFERENCES public.commerce_orders(id),
        amount_paise bigint NOT NULL CHECK(amount_paise>0),
        status varchar(24) NOT NULL CHECK(status IN ('pending','cash_reported','collected','cancelled')),
        collected_at timestamptz)""")
    op.execute("""CREATE TABLE public.commerce_notifications (
        id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
        user_id uuid NOT NULL REFERENCES public.users(id),
        order_id uuid NOT NULL REFERENCES public.commerce_orders(id),
        event varchar(40) NOT NULL,
        created_at timestamptz NOT NULL DEFAULT now(),
        read_at timestamptz,
        UNIQUE(user_id,order_id,event))""")
    op.execute("""CREATE TABLE public.commerce_inventory_events (
        id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
        inventory_id uuid NOT NULL REFERENCES public.store_inventory(id),
        order_item_id uuid NOT NULL UNIQUE REFERENCES public.commerce_order_items(id),
        event varchar(24) NOT NULL CHECK(event='ORDER_FULFILLED'),
        quantity_delta numeric(12,3) NOT NULL CHECK(quantity_delta<0),
        created_at timestamptz NOT NULL DEFAULT now())""")
    for table in ('commerce_riders','commerce_deliveries','commerce_pickups','commerce_payments','commerce_notifications','commerce_inventory_events'):
        op.execute(f'ALTER TABLE public.{table} ENABLE ROW LEVEL SECURITY')
        op.execute(f'REVOKE ALL ON TABLE public.{table} FROM PUBLIC, anon, authenticated')
    op.execute('CREATE INDEX idx_commerce_pickups_store ON public.commerce_pickups(store_id)')
    op.execute('CREATE INDEX idx_commerce_notifications_user_time ON public.commerce_notifications(user_id,created_at DESC)')
    op.execute('CREATE INDEX idx_commerce_notifications_order ON public.commerce_notifications(order_id)')
    op.execute('CREATE INDEX idx_commerce_events_inventory ON public.commerce_inventory_events(inventory_id)')
    op.execute('CREATE INDEX idx_commerce_deliveries_rider ON public.commerce_deliveries(rider_id)')
    op.execute("CREATE INDEX idx_commerce_orders_expiry ON public.commerce_orders(expires_at) WHERE status='reserved'")

def downgrade():
    raise RuntimeError('Fulfillment history must not be dropped automatically')
