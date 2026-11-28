"""Opt-in customer preferences and multilingual catalogue embeddings."""
from alembic import op
revision='0007_semantic_shopping'
down_revision='0006_vision_review'
branch_labels=None
depends_on=None

def upgrade():
    op.execute("""CREATE TABLE public.shopping_preferences (
      customer_id uuid PRIMARY KEY REFERENCES public.users(id) ON DELETE CASCADE,
      personalized boolean NOT NULL DEFAULT false,
      favorite_categories jsonb NOT NULL DEFAULT '[]'::jsonb,
      favorite_brands jsonb NOT NULL DEFAULT '[]'::jsonb,
      updated_at timestamptz NOT NULL DEFAULT now(),
      CHECK(jsonb_typeof(favorite_categories)='array'),
      CHECK(jsonb_typeof(favorite_brands)='array'))""")
    op.execute("""CREATE TABLE public.catalogue_text_embeddings (
      product_id uuid NOT NULL REFERENCES public.products(id) ON DELETE CASCADE,
      model_fingerprint varchar(64) NOT NULL,
      source_hash varchar(64) NOT NULL,
      embedding public.vector(384) NOT NULL,
      updated_at timestamptz NOT NULL DEFAULT now(),
      PRIMARY KEY(product_id,model_fingerprint))""")
    for table in ('shopping_preferences','catalogue_text_embeddings'):
        op.execute(f'ALTER TABLE public.{table} ENABLE ROW LEVEL SECURITY')
        op.execute(f'REVOKE ALL ON TABLE public.{table} FROM PUBLIC, anon, authenticated')
    op.execute('CREATE INDEX idx_catalogue_text_model ON public.catalogue_text_embeddings(model_fingerprint)')
    op.execute('CREATE INDEX IF NOT EXISTS idx_sales_customer_product ON public.sales(customer_id,product_id,sold_at_utc DESC)')

def downgrade():
    raise RuntimeError('Preferences and catalogue index must not be dropped automatically')
