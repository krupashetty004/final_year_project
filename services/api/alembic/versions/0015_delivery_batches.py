"""Bounded two-order delivery groups with isolated custody and settlement."""
from alembic import op

revision='0015_delivery_batches'
down_revision='0014_order_budget'
branch_labels=None
depends_on=None


def upgrade():
    op.execute("""CREATE TABLE public.delivery_batches (
      id uuid PRIMARY KEY,
      rider_id uuid NOT NULL REFERENCES public.commerce_riders(user_id),
      first_order_id uuid NOT NULL REFERENCES public.commerce_deliveries(order_id),
      second_order_id uuid NOT NULL REFERENCES public.commerce_deliveries(order_id),
      request_json jsonb NOT NULL,
      plan jsonb NOT NULL,
      created_at timestamptz NOT NULL DEFAULT now(),
      CHECK(first_order_id<>second_order_id))""")
    op.execute("ALTER TABLE public.delivery_batches ENABLE ROW LEVEL SECURITY")
    op.execute("REVOKE ALL ON TABLE public.delivery_batches FROM PUBLIC, anon, authenticated, service_role")
    op.execute("ALTER TABLE public.commerce_deliveries ADD COLUMN batch_id uuid REFERENCES public.delivery_batches(id)")
    op.execute("CREATE INDEX idx_commerce_delivery_batch ON public.commerce_deliveries(batch_id)")
    op.execute("DROP INDEX public.uq_commerce_rider_active_delivery")
    op.execute("""CREATE UNIQUE INDEX uq_commerce_rider_active_delivery ON public.commerce_deliveries(rider_id)
      WHERE batch_id IS NULL AND status IN ('assigned','accepted','picking_up','picked_up','arrived')""")
    # Serialize new active assignments against the rider row. A group can
    # only contain its two declared orders; no unrelated active assignment.
    op.execute("""CREATE FUNCTION public.guard_delivery_batch() RETURNS trigger
      LANGUAGE plpgsql SET search_path=pg_catalog,public AS $$
      BEGIN
        IF NEW.batch_id IS NOT NULL AND NOT EXISTS(
          SELECT 1 FROM public.delivery_batches b WHERE b.id=NEW.batch_id
          AND b.rider_id=NEW.rider_id AND NEW.order_id IN (b.first_order_id,b.second_order_id)
        ) THEN RAISE EXCEPTION 'Invalid delivery batch membership' USING ERRCODE='23514'; END IF;
        IF NEW.status IN ('assigned','accepted','picking_up','picked_up','arrived') THEN
          IF NEW.rider_id IS NULL THEN RAISE EXCEPTION 'Active delivery requires rider' USING ERRCODE='23514'; END IF;
          PERFORM 1 FROM public.commerce_riders WHERE user_id=NEW.rider_id FOR UPDATE;
          IF EXISTS(SELECT 1 FROM public.commerce_deliveries d WHERE d.rider_id=NEW.rider_id
            AND d.order_id<>NEW.order_id AND d.status IN ('assigned','accepted','picking_up','picked_up','arrived')
            AND (NEW.batch_id IS NULL OR d.batch_id IS DISTINCT FROM NEW.batch_id))
          THEN RAISE EXCEPTION 'Rider already has an unrelated active delivery' USING ERRCODE='23514'; END IF;
        END IF;
        RETURN NEW;
      END $$""")
    op.execute("""CREATE TRIGGER guard_delivery_batch BEFORE INSERT OR UPDATE OF rider_id,batch_id,status
      ON public.commerce_deliveries FOR EACH ROW EXECUTE FUNCTION public.guard_delivery_batch()""")
    op.execute("REVOKE ALL ON FUNCTION public.guard_delivery_batch() FROM PUBLIC, anon, authenticated, service_role")


def downgrade():
    raise RuntimeError('Delivery batch audit history must not be dropped automatically')
