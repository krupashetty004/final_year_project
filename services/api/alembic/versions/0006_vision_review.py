"""Persistent private vision evidence and reviewed reference assets."""
from alembic import op
revision='0006_vision_review'
down_revision='0005_inventory_ops'
branch_labels=None
depends_on=None

def upgrade():
    op.execute("""ALTER TABLE public.inventory_image_uploads DROP CONSTRAINT inventory_image_uploads_detector_model_check,
      ADD CONSTRAINT inventory_image_uploads_detector_model_check CHECK(detector_model IN ('rt_detr','yolo11','configured_yolo'))""")
    op.execute("""CREATE TABLE public.vision_scan_assets (
      upload_id uuid PRIMARY KEY REFERENCES public.inventory_image_uploads(id) ON DELETE CASCADE,
      preview bytea CHECK(octet_length(preview)<=400000),
      source_sha256 varchar(64) NOT NULL, width integer NOT NULL CHECK(width>0),
      height integer NOT NULL CHECK(height>0), detector_count integer NOT NULL CHECK(detector_count>=0),
      truncated boolean NOT NULL, feedback_consent boolean NOT NULL,
      created_at timestamptz NOT NULL DEFAULT now())""")
    op.execute("""CREATE TABLE public.vision_region_evidence (
      detection_id uuid PRIMARY KEY REFERENCES public.detected_products(id) ON DELETE CASCADE,
      ordinal integer NOT NULL CHECK(ordinal>=0), detector_class integer,
      barcodes jsonb NOT NULL, warnings jsonb NOT NULL, embedding_model varchar(64))""")
    op.execute("""CREATE TABLE public.vision_reference_assets (
      reference_id uuid PRIMARY KEY REFERENCES public.product_images(id) ON DELETE CASCADE,
      store_id uuid NOT NULL REFERENCES public.stores(id),
      actor_id uuid NOT NULL REFERENCES public.users(id),
      source_sha256 varchar(64) NOT NULL, preview bytea NOT NULL CHECK(octet_length(preview)<=400000),
      provenance text NOT NULL CHECK(length(provenance) BETWEEN 3 AND 500),
      created_at timestamptz NOT NULL DEFAULT now(),
      UNIQUE(store_id,source_sha256))""")
    for table in ('vision_scan_assets','vision_region_evidence','vision_reference_assets'):
        op.execute(f'ALTER TABLE public.{table} ENABLE ROW LEVEL SECURITY')
        op.execute(f'REVOKE ALL ON TABLE public.{table} FROM PUBLIC, anon, authenticated')
    op.execute('CREATE INDEX idx_vision_upload_store_time ON public.inventory_image_uploads(store_id,created_at_utc DESC)')
    op.execute('CREATE INDEX idx_vision_reference_actor ON public.vision_reference_assets(actor_id)')
    op.execute('CREATE INDEX idx_vision_reference_store ON public.vision_reference_assets(store_id)')
    op.execute('CREATE INDEX idx_vision_product_images_store_model ON public.product_images(store_id,embedding_model)')

def downgrade():
    raise RuntimeError('Vision review and reference evidence must not be dropped automatically')
