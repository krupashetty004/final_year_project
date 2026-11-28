"""Backend-only database permissions and revocable application sessions."""
from alembic import op
revision='0013_security_sessions'
down_revision='0012_portal_addresses'
branch_labels=None
depends_on=None

# Explicit application allowlist. Never modify Supabase Auth/Storage or extension-owned tables.
TABLES=('users','stores','products','product_images','product_aliases','suppliers','store_inventory',
 'stock_batches','sales','demand_forecasts','reorder_suggestions','pricing_recommendations',
 'price_history','competitor_prices','agent_runs','inventory_image_uploads','detected_products',
 'owner_approvals','alembic_version','commerce_orders','commerce_order_items','commerce_batch_reservations',
 'commerce_riders','commerce_deliveries','commerce_pickups','commerce_payments','commerce_notifications',
 'merchant_stock_operations','vision_scan_assets','vision_region_evidence','vision_reference_assets',
 'shopping_preferences','catalogue_text_embeddings','delivery_assignment_history','delivery_incidents',
 'shopping_agent_sessions','shopping_agent_tool_calls','proactive_inventory_checks','proactive_alerts',
 'proactive_worker_runs','customer_shopping_lists','customer_addresses')

def upgrade():
    op.execute("""CREATE TABLE public.application_sessions (
      id uuid PRIMARY KEY, user_id uuid NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
      created_at timestamptz NOT NULL DEFAULT now(), expires_at timestamptz NOT NULL,
      revoked_at timestamptz, CHECK(expires_at>created_at))""")
    op.execute('CREATE INDEX idx_application_sessions_user ON public.application_sessions(user_id,expires_at)')
    op.execute('CREATE INDEX idx_application_sessions_expiry ON public.application_sessions(expires_at)')
    op.execute("""CREATE TABLE public.auth_rate_windows (
      bucket varchar(64) NOT NULL, window_start timestamptz NOT NULL,
      attempts integer NOT NULL CHECK(attempts>0), PRIMARY KEY(bucket,window_start))""")
    op.execute('CREATE INDEX idx_auth_rate_windows_expiry ON public.auth_rate_windows(window_start)')
    op.execute("""CREATE TABLE public.security_events (
      id uuid PRIMARY KEY DEFAULT gen_random_uuid(), actor_id uuid REFERENCES public.users(id) ON DELETE SET NULL,
      event varchar(40) NOT NULL CHECK(event IN ('login','logout','password_change')),
      created_at timestamptz NOT NULL DEFAULT now())""")
    op.execute('CREATE INDEX idx_security_events_actor ON public.security_events(actor_id,created_at DESC)')
    # chr(37) prevents psycopg/Alembic offline SQL percent escaping from
    # changing PostgreSQL format placeholders to literal double-percent signs.
    # Revoke grants on every existing public application-owned table (including inventory event table
    # if present under either historical name). Avoid touching extensions or unrelated tables.
    op.execute("""DO $$ DECLARE item text; roles text; seq record; BEGIN
      SELECT string_agg(quote_ident(rolname),', ') INTO roles FROM pg_roles
        WHERE rolname IN ('anon','authenticated','service_role');
      roles := 'PUBLIC' || COALESCE(', '||roles,'');
      FOREACH item IN ARRAY ARRAY["""+','.join("'"+t+"'" for t in (*TABLES,'inventory_events','commerce_inventory_events','application_sessions','auth_rate_windows','security_events'))+"""] LOOP
        IF to_regclass(format('public.'||chr(37)||'I',item)) IS NOT NULL THEN
          EXECUTE format('ALTER TABLE public.'||chr(37)||'I ENABLE ROW LEVEL SECURITY',item);
          EXECUTE format('REVOKE ALL PRIVILEGES ON TABLE public.'||chr(37)||'I FROM '||chr(37)||'s',item,roles);
          FOR seq IN SELECT ns.nspname AS schema_name,c.relname AS sequence_name
            FROM pg_depend d JOIN pg_class c ON c.oid=d.objid JOIN pg_namespace ns ON ns.oid=c.relnamespace
            WHERE d.refobjid=to_regclass(format('public.'||chr(37)||'I',item)) AND d.deptype IN ('a','i') AND c.relkind='S'
          LOOP EXECUTE format('REVOKE ALL PRIVILEGES ON SEQUENCE '||chr(37)||'I.'||chr(37)||'I FROM '||chr(37)||'s',seq.schema_name,seq.sequence_name,roles); END LOOP;
        END IF;
      END LOOP;
    END $$""")

def downgrade():
    raise RuntimeError('Security downgrade and session deletion are unsupported')
