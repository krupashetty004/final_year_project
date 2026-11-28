-- Read-only hosted application checks. No DDL, DML or credentials.
-- Baseline checks for the reviewed 0018 schema; update the revision expectation
-- only after the next migration has been independently tested.
WITH app_tables AS (
    SELECT c.oid, c.relrowsecurity
    FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
    WHERE n.nspname = 'public' AND c.relkind IN ('r','p')
      AND NOT EXISTS (
          SELECT 1 FROM pg_depend d
          WHERE d.classid = 'pg_class'::regclass AND d.objid = c.oid
            AND d.deptype = 'e' AND d.refclassid = 'pg_extension'::regclass
      )
), checks AS (
    SELECT 'hosted_tls' AS name,
        coalesce((SELECT ssl FROM pg_stat_ssl WHERE pid=pg_backend_pid()),false) AS passed
    UNION ALL SELECT 'revision_0018',
        (SELECT count(*)=1 AND min(version_num)='0018_partial_damage' FROM public.alembic_version)
    UNION ALL SELECT 'application_tables_rls', count(*)=48 AND bool_and(relrowsecurity) FROM app_tables
    UNION ALL SELECT 'no_data_api_table_or_column_access', NOT EXISTS (
        SELECT 1 FROM app_tables a CROSS JOIN pg_roles r
        WHERE r.rolname IN ('anon','authenticated','service_role')
          AND (has_table_privilege(r.oid,a.oid,'SELECT,INSERT,UPDATE,DELETE,TRUNCATE,REFERENCES,TRIGGER,MAINTAIN')
            OR has_any_column_privilege(r.oid,a.oid,'SELECT,INSERT,UPDATE,REFERENCES'))
    )
    UNION ALL SELECT 'required_extensions', count(*)=5 FROM pg_extension
        WHERE extname IN ('pgcrypto','uuid-ossp','pg_trgm','vector','postgis')
    UNION ALL SELECT 'user_role_constraint_validated', EXISTS (
        SELECT 1 FROM pg_constraint WHERE conrelid='public.users'::regclass
          AND conname='users_role_check' AND convalidated
    )
    UNION ALL SELECT 'user_primary_and_unique_indexes_valid', count(*)=2 AND bool_and(indisvalid AND indisunique)
        FROM pg_index WHERE indrelid='public.users'::regclass
          AND indexrelid::regclass::text IN ('users_pkey','users_email_key')
)
SELECT jsonb_object_agg(name,passed) AS checks,
       count(*) FILTER(WHERE passed) AS passed, count(*) AS total FROM checks;
