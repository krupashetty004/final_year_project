"""Initial schema for AI Powered Retail Connect (18 tables).

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-11-13
"""
from pathlib import Path
from alembic import op
from sqlalchemy import text

revision = "0001_initial_schema"
down_revision = None
branch_labels = None
depends_on = None


EXPECTED_TABLES = (
    "users", "stores", "products", "product_images", "product_aliases", "suppliers",
    "store_inventory", "stock_batches", "sales", "agent_runs", "demand_forecasts",
    "reorder_suggestions", "pricing_recommendations", "price_history", "competitor_prices",
    "inventory_image_uploads", "detected_products", "owner_approvals",
)


def preflight(connection) -> None:
    """Do not silently adopt partially existing tables with CREATE IF NOT EXISTS."""
    schema = connection.execute(text("SELECT current_schema()" )).scalar_one()
    if schema != "public":
        raise RuntimeError("Initial migration requires current_schema() = public; review search_path first.")
    existing = connection.execute(text("""
        SELECT c.relname FROM pg_catalog.pg_class c
        JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace
        WHERE n.nspname = 'public' AND c.relkind IN ('r','p','v','m','f')
        AND c.relname = ANY(:names) ORDER BY c.relname
    """), {"names": list(EXPECTED_TABLES)}).scalars().all()
    if existing:
        raise RuntimeError("Existing application-named relations require schema reconciliation before migration: " + ", ".join(existing))


def upgrade() -> None:
    if op.get_context().as_sql:
        raise RuntimeError("Initial migration requires an online schema preflight; offline SQL generation is disabled.")
    preflight(op.get_bind())
    # Repository checkout and Docker mount place database at different ancestors.
    candidates = [parent / "database" / "migrations" / "0001_initial_schema.sql" for parent in Path(__file__).resolve().parents]
    sql_path = next((path for path in candidates if path.is_file()), None)
    if sql_path is None:
        raise FileNotFoundError("Cannot find database/migrations/0001_initial_schema.sql")
    op.execute(sql_path.read_text(encoding="utf-8"))


def downgrade() -> None:
    for table in [
        "owner_approvals",
        "detected_products",
        "inventory_image_uploads",
        "competitor_prices",
        "price_history",
        "pricing_recommendations",
        "reorder_suggestions",
        "demand_forecasts",
        "agent_runs",
        "sales",
        "stock_batches",
        "store_inventory",
        "suppliers",
        "product_aliases",
        "product_images",
        "products",
        "stores",
        "users",
    ]:
        op.execute(f"DROP TABLE IF EXISTS {table} CASCADE;")
