"""Pending approval workflow for non-customer role signups."""
from alembic import op

revision = "0019_role_signup_approval"
down_revision = "0018_partial_damage"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""ALTER TABLE public.users
      ADD COLUMN approval_status varchar(16) NOT NULL DEFAULT 'approved',
      ADD COLUMN approval_requested_at_utc timestamptz,
      ADD COLUMN approval_decided_at_utc timestamptz,
      ADD COLUMN approval_decided_by_user_id uuid REFERENCES public.users(id) ON DELETE RESTRICT,
      ADD CONSTRAINT ck_users_approval_status CHECK(approval_status IN ('pending','approved','rejected')),
      ADD CONSTRAINT ck_users_pending_role CHECK(approval_status<>'pending' OR role IN ('owner','delivery_partner','admin')),
      ADD CONSTRAINT ck_users_pending_inactive CHECK(approval_status='approved' OR NOT is_active),
      ADD CONSTRAINT ck_users_approval_decision CHECK(
        (approval_status='pending' AND approval_requested_at_utc IS NOT NULL
          AND approval_decided_at_utc IS NULL AND approval_decided_by_user_id IS NULL)
        OR
        (approval_status<>'pending' AND (
          (approval_decided_at_utc IS NULL AND approval_decided_by_user_id IS NULL)
          OR (approval_requested_at_utc IS NOT NULL AND approval_decided_at_utc IS NOT NULL
            AND approval_decided_by_user_id IS NOT NULL)
        ))
      )""")
    op.execute("""CREATE INDEX idx_users_pending_approval
      ON public.users(approval_requested_at_utc,id) WHERE approval_status='pending'""")


def downgrade():
    raise RuntimeError("Account approval decisions must be preserved")
