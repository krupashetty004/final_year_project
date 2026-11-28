"""Proactive inventory and delivery intelligence with bounded scheduling."""
from alembic import op
revision='0010_proactive_intelligence'
down_revision='0009_agent_orchestration'
branch_labels=None
depends_on=None

def upgrade():
    op.execute("""CREATE TABLE public.proactive_inventory_checks (
      inventory_id uuid PRIMARY KEY REFERENCES public.store_inventory(id) ON DELETE CASCADE,
      checked_at timestamptz NOT NULL DEFAULT now(),
      next_check_at timestamptz NOT NULL,
      outcome varchar(24) NOT NULL CHECK(outcome IN ('checked','partial','failed')),
      detail jsonb NOT NULL DEFAULT '{}'::jsonb)""")
    op.execute('CREATE INDEX idx_proactive_checks_due ON public.proactive_inventory_checks(next_check_at)')
    op.execute("""CREATE TABLE public.proactive_alerts (
      id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
      store_id uuid REFERENCES public.stores(id) ON DELETE CASCADE,
      inventory_id uuid REFERENCES public.store_inventory(id) ON DELETE CASCADE,
      order_id uuid REFERENCES public.commerce_orders(id) ON DELETE CASCADE,
      kind varchar(40) NOT NULL,
      severity varchar(12) NOT NULL CHECK(severity IN ('info','warning','critical')),
      dedupe_key varchar(160) NOT NULL UNIQUE,
      detail jsonb NOT NULL,
      created_at timestamptz NOT NULL DEFAULT now(),
      acknowledged_at timestamptz,
      acknowledged_by uuid REFERENCES public.users(id),
      CHECK((store_id IS NOT NULL AND inventory_id IS NOT NULL AND order_id IS NULL)
        OR (store_id IS NULL AND inventory_id IS NULL AND order_id IS NOT NULL)))""")
    op.execute('CREATE INDEX idx_proactive_alert_store_time ON public.proactive_alerts(store_id,created_at DESC)')
    op.execute('CREATE INDEX idx_proactive_alert_inventory ON public.proactive_alerts(inventory_id)')
    op.execute('CREATE INDEX idx_proactive_alert_order ON public.proactive_alerts(order_id)')
    op.execute('CREATE INDEX idx_proactive_alert_actor ON public.proactive_alerts(acknowledged_by)')
    op.execute("""CREATE TABLE public.proactive_worker_runs (
      id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
      started_at timestamptz NOT NULL DEFAULT now(),
      finished_at timestamptz NOT NULL DEFAULT now(),
      status varchar(16) NOT NULL CHECK(status IN ('completed','partial','failed')),
      counts jsonb NOT NULL)""")
    for table in ('proactive_inventory_checks','proactive_alerts','proactive_worker_runs'):
        op.execute(f'ALTER TABLE public.{table} ENABLE ROW LEVEL SECURITY')
        op.execute(f'REVOKE ALL ON TABLE public.{table} FROM PUBLIC, anon, authenticated')

def downgrade():
    raise RuntimeError('Proactive operational audit history must not be dropped automatically')
