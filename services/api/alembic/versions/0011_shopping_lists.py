"""Customer-owned saved lists; repeat purchase predictions are computed on demand."""
from alembic import op
revision='0011_shopping_lists'
down_revision='0010_proactive_intelligence'
branch_labels=None
depends_on=None

def upgrade():
    op.execute("""CREATE TABLE public.customer_shopping_lists (
      id uuid PRIMARY KEY, customer_id uuid NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
      name varchar(80) NOT NULL CHECK(length(trim(name))>0), version integer NOT NULL DEFAULT 1 CHECK(version>0),
      items jsonb NOT NULL CHECK(jsonb_typeof(items)='array' AND jsonb_array_length(items) BETWEEN 1 AND 30),
      created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now())""")
    op.execute('CREATE INDEX idx_customer_lists_owner ON public.customer_shopping_lists(customer_id,updated_at DESC)')
    op.execute('ALTER TABLE public.customer_shopping_lists ENABLE ROW LEVEL SECURITY')
    op.execute('REVOKE ALL ON TABLE public.customer_shopping_lists FROM PUBLIC, anon, authenticated')

def downgrade():
    raise RuntimeError('Saved customer lists must not be dropped automatically')
