"""Protect Alembic bookkeeping from public API access.

Revision ID: 0002_secure_alembic_version
Revises: 0001_initial_schema
"""
from alembic import op
revision='0002_secure_alembic_version'
down_revision='0001_initial_schema'
branch_labels=None
depends_on=None


def upgrade():
    op.execute('ALTER TABLE public.alembic_version ENABLE ROW LEVEL SECURITY')
    op.execute('REVOKE ALL ON TABLE public.alembic_version FROM PUBLIC, anon, authenticated')


def downgrade():
    raise RuntimeError('Security downgrade is intentionally unsupported')
