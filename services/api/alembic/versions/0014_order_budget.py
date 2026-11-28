"""Persist the approved shopping budget independent of transient proposal snapshots."""
from alembic import op
revision='0014_order_budget'
down_revision='0013_security_sessions'
branch_labels=None
depends_on=None

def upgrade():
    op.execute('''ALTER TABLE public.commerce_orders ADD COLUMN approved_budget_paise bigint
       CHECK(approved_budget_paise IS NULL OR (approved_budget_paise BETWEEN 1 AND 100000000
         AND total_paise<=approved_budget_paise))''')

def downgrade():
    raise RuntimeError('Cannot automatically discard approved order budgets')
