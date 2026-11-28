"""Audited delivery assignments and incident reporting."""
from alembic import op
revision='0008_road_dispatch'
down_revision='0007_semantic_shopping'
branch_labels=None
depends_on=None

def upgrade():
    op.execute("""CREATE TABLE public.delivery_assignment_history (
      id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
      order_id uuid NOT NULL REFERENCES public.commerce_deliveries(order_id),
      rider_id uuid NOT NULL REFERENCES public.commerce_riders(user_id),
      status varchar(24) NOT NULL CHECK(status IN ('assigned','accepted','declined','released','arrived','delivered','cancelled')),
      route jsonb NOT NULL, assigned_at timestamptz NOT NULL DEFAULT now(),
      accepted_at timestamptz, arrived_at timestamptz, ended_at timestamptz,
      release_reason text)""")
    op.execute("""CREATE UNIQUE INDEX uq_delivery_assignment_open ON public.delivery_assignment_history(order_id)
      WHERE status IN ('assigned','accepted','arrived')""")
    op.execute('CREATE INDEX idx_delivery_assignment_rider_time ON public.delivery_assignment_history(rider_id,assigned_at DESC)')
    op.execute('CREATE INDEX idx_delivery_assignment_order ON public.delivery_assignment_history(order_id)')
    op.execute("""CREATE TABLE public.delivery_incidents (
      id uuid PRIMARY KEY, order_id uuid NOT NULL REFERENCES public.commerce_deliveries(order_id),
      actor_id uuid NOT NULL REFERENCES public.users(id),
      stage varchar(24) NOT NULL, reason text NOT NULL CHECK(length(reason) BETWEEN 5 AND 500),
      created_at timestamptz NOT NULL DEFAULT now())""")
    op.execute('CREATE INDEX idx_delivery_incident_order ON public.delivery_incidents(order_id,created_at DESC)')
    op.execute('CREATE INDEX idx_delivery_incident_actor ON public.delivery_incidents(actor_id)')
    for table in ('delivery_assignment_history','delivery_incidents'):
        op.execute(f'ALTER TABLE public.{table} ENABLE ROW LEVEL SECURITY')
        op.execute(f'REVOKE ALL ON TABLE public.{table} FROM PUBLIC, anon, authenticated')

def downgrade():
    raise RuntimeError('Delivery audit history must not be dropped automatically')
