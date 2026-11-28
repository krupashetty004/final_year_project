"""Run only on a disposable, fully migrated local database."""
import os
import pytest
from sqlalchemy import create_engine,text
from sqlalchemy.engine import make_url
from app.core.config import Settings

@pytest.mark.skipif(os.environ.get('RUN_LOCAL_DB_INTEGRATION')!='1',reason='disposable database opt-in required')
def test_schema_head_and_private_tables():
    url=Settings().DATABASE_URL; parsed=make_url(url)
    assert parsed.host in ('localhost','127.0.0.1','::1') and parsed.database=='retail_connect_test'
    engine=create_engine(url)
    try:
        with engine.connect() as c:
            assert c.execute(text('SELECT version_num FROM public.alembic_version')).scalar_one()=='0016_refund_reconciliation'
            tables=c.execute(text("""SELECT c.relname,c.relrowsecurity,
              has_table_privilege('anon',c.oid,'SELECT,INSERT,UPDATE,DELETE'),
              has_table_privilege('authenticated',c.oid,'SELECT,INSERT,UPDATE,DELETE')
              FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
              WHERE n.nspname='public' AND c.relkind='r' AND c.relname<>'spatial_ref_sys'
              AND NOT EXISTS(SELECT 1 FROM pg_depend d WHERE d.objid=c.oid AND d.deptype='e')""")).all()
            assert len(tables)>=40
            bad=[(name,rls,anon,auth) for name,rls,anon,auth in tables if not rls or anon or auth]
            assert not bad, f'Unprotected application tables: {bad}'
    finally:engine.dispose()
