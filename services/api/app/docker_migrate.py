"""Guarded local Compose migration and restricted runtime role; never hosted."""
import os
import re
from alembic import command
from alembic.config import Config
from sqlalchemy import text,create_engine
from sqlalchemy.engine import URL
from psycopg import sql
from app.database.session import engine
from app.deploy import HEAD

def configure_runtime():
    password=os.environ.get('RETAIL_DOCKER_APP_PASSWORD','')
    if not re.fullmatch('[0-9a-fA-F]{48,128}',password):
        raise SystemExit('Use a separate random hexadecimal application password (48+ characters)')
    if password==engine.url.password or password==os.environ.get('JWT_SECRET'):
        raise SystemExit('Docker database, application and JWT secrets must differ')
    with engine.begin() as c:
        existing=c.execute(text("SELECT rolsuper,rolcreatedb,rolcreaterole,rolreplication,rolbypassrls,rolcanlogin FROM pg_roles WHERE rolname='retail_app'")).one_or_none()
        if existing is None:
            try:
                with c.connection.driver_connection.cursor() as cursor:
                    cursor.execute(sql.SQL("CREATE ROLE retail_app LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION BYPASSRLS PASSWORD {}").format(sql.Literal(password)))
            except Exception:
                raise RuntimeError('Failed to initialize dedicated local runtime role') from None
        elif tuple(existing)!=(False,False,False,False,True,True):
            raise SystemExit('Unexpected runtime role attributes; review manually')
        if c.execute(text("SELECT count(*) FROM pg_auth_members WHERE member=(SELECT oid FROM pg_roles WHERE rolname='retail_app')")).scalar_one():
            raise SystemExit('Unexpected runtime role memberships')
        c.execute(text('REVOKE CREATE ON SCHEMA public FROM PUBLIC,retail_app'))
        c.execute(text('REVOKE TEMPORARY ON DATABASE retail_connect FROM PUBLIC,retail_app'))
        c.execute(text('GRANT CONNECT ON DATABASE retail_connect TO retail_app'))
        c.execute(text('GRANT USAGE ON SCHEMA public TO retail_app'))
        tables=c.execute(text("""SELECT c.relname FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
          WHERE n.nspname='public' AND c.relkind='r' AND NOT EXISTS
          (SELECT 1 FROM pg_depend d WHERE d.objid=c.oid AND d.classid='pg_class'::regclass AND d.deptype='e')
          ORDER BY c.relname""")).scalars().all()
        if len(tables)!=48 or 'alembic_version' not in tables:
            raise SystemExit('Unexpected application schema; review grant scope manually')
        for name in tables:
            q=sql.Identifier('public',name).as_string()
            c.execute(text('REVOKE ALL ON TABLE '+q+' FROM retail_app'))
            c.execute(text(('GRANT SELECT' if name=='alembic_version' else 'GRANT SELECT,INSERT,UPDATE,DELETE')+' ON TABLE '+q+' TO retail_app'))
        if c.execute(text("SELECT has_schema_privilege('retail_app','public','CREATE') OR has_table_privilege('retail_app','public.alembic_version','INSERT,UPDATE,DELETE,TRUNCATE')")).scalar_one():
            raise SystemExit('Runtime grant verification failed')
    runtime=create_engine(URL.create('postgresql+psycopg',username='retail_app',password=password,host='postgres',port=5432,database='retail_connect'),hide_parameters=True)
    try:
        with runtime.connect() as c:
            assert c.execute(text('SELECT current_user')).scalar_one()=='retail_app'
            assert c.execute(text('SELECT version_num FROM public.alembic_version')).scalar_one()==HEAD
    except Exception:
        raise SystemExit('Runtime credentials or grants do not match; review private Docker secrets') from None
    finally:runtime.dispose()

def main():
    if engine.url.host!='postgres' or engine.url.database!='retail_connect' or engine.url.username!='postgres':
        raise SystemExit('Docker migration only supports the dedicated Compose owner connection')
    with engine.connect() as c:
        exists=c.execute(text("SELECT to_regclass('public.alembic_version') IS NOT NULL")).scalar_one()
        if exists:
            revision=c.execute(text('SELECT version_num FROM public.alembic_version')).scalar_one()
            if revision!=HEAD:
                raise SystemExit('Existing Docker database has another revision; back up and explicitly review before upgrading')
        elif c.execute(text("SELECT to_regclass('public.users') IS NOT NULL")).scalar_one():
            raise SystemExit('Unexpected existing schema; refusing implicit adoption')
    if not exists:
        # Canonical migrations revoke privileges from these Supabase-style
        # roles. On a fresh local PostgreSQL server create inert placeholders.
        with engine.begin() as c:
            for name in ('anon','authenticated','service_role'):
                flags=c.execute(text('SELECT rolcanlogin,rolsuper,rolcreatedb,rolcreaterole,rolreplication,rolbypassrls FROM pg_roles WHERE rolname=:name'),{'name':name}).one_or_none()
                if flags is None:
                    c.execute(text('CREATE ROLE '+sql.Identifier(name).as_string()+' NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS'))
                elif any(flags):
                    raise SystemExit('Unexpected local compatibility role privileges')
        command.upgrade(Config('alembic.ini'),'head')
    with engine.connect() as c:
        assert c.execute(text('SELECT version_num FROM public.alembic_version')).scalar_one()==HEAD
    configure_runtime()
    print('Verified local Docker schema and non-superuser application role.')
if __name__=='__main__':main()
