"""Versioned coordinator proposals and sanitized tool-call audit."""
from alembic import op
revision='0009_agent_orchestration'
down_revision='0008_road_dispatch'
branch_labels=None
depends_on=None

def upgrade():
    op.execute("""CREATE TABLE public.shopping_agent_sessions (
      id uuid PRIMARY KEY, customer_id uuid NOT NULL REFERENCES public.users(id),
      revision integer NOT NULL DEFAULT 1 CHECK(revision BETWEEN 1 AND 3),
      status text NOT NULL CHECK(status IN ('customer_approval_required','clarification','unavailable','failed','reserved','expired')),
      request_snapshot jsonb, proposal_snapshot jsonb,
      order_id uuid UNIQUE REFERENCES public.commerce_orders(id),
      created_at timestamptz NOT NULL DEFAULT now(),
      expires_at timestamptz NOT NULL DEFAULT now()+interval '15 minutes',
      updated_at timestamptz NOT NULL DEFAULT now())""")
    op.execute("""CREATE TABLE public.shopping_agent_tool_calls (
      id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
      session_id uuid NOT NULL REFERENCES public.shopping_agent_sessions(id) ON DELETE CASCADE,
      revision integer NOT NULL CHECK(revision BETWEEN 1 AND 3),
      tool_name varchar(64) NOT NULL, outcome varchar(64) NOT NULL,
      duration_ms integer NOT NULL CHECK(duration_ms>=0),
      created_at timestamptz NOT NULL DEFAULT now())""")
    op.execute('CREATE INDEX idx_shopping_sessions_customer ON public.shopping_agent_sessions(customer_id,created_at DESC)')
    op.execute('CREATE INDEX idx_shopping_sessions_expiry ON public.shopping_agent_sessions(expires_at) WHERE request_snapshot IS NOT NULL OR proposal_snapshot IS NOT NULL')
    op.execute('CREATE INDEX idx_shopping_calls_session ON public.shopping_agent_tool_calls(session_id,id)')
    for table in ('shopping_agent_sessions','shopping_agent_tool_calls'):
        op.execute(f'ALTER TABLE public.{table} ENABLE ROW LEVEL SECURITY')
        op.execute(f'REVOKE ALL ON TABLE public.{table} FROM PUBLIC, anon, authenticated')

def downgrade():
    raise RuntimeError('Agent audit history must not be dropped automatically')
