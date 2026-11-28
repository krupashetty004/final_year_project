"""Customer address book; no public access."""
from alembic import op
revision='0012_portal_addresses'
down_revision='0011_shopping_lists'
branch_labels=None
depends_on=None

def upgrade():
    op.execute("""CREATE TABLE public.customer_addresses (
      id uuid PRIMARY KEY DEFAULT gen_random_uuid(), customer_id uuid NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
      label varchar(40) NOT NULL CHECK(length(trim(label))>0),
      address text NOT NULL CHECK(length(trim(address)) BETWEEN 5 AND 500),
      latitude double precision NOT NULL CHECK(latitude BETWEEN -90 AND 90),
      longitude double precision NOT NULL CHECK(longitude BETWEEN -180 AND 180),
      created_at timestamptz NOT NULL DEFAULT now())""")
    op.execute('CREATE INDEX idx_customer_addresses_owner ON public.customer_addresses(customer_id,created_at)')
    op.execute('ALTER TABLE public.customer_addresses ENABLE ROW LEVEL SECURITY')
    op.execute('REVOKE ALL ON TABLE public.customer_addresses FROM PUBLIC, anon, authenticated')

def downgrade():
    raise RuntimeError('Address book contains customer data; explicit reviewed migration required')
