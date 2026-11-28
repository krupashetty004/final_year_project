"""Read-only readiness report and explicitly confirmed canonical Alembic upgrade."""
import argparse
import json
from pathlib import Path
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine,text
from sqlalchemy.engine import make_url
from app.core.config import get_settings

HEAD='0019_role_signup_approval'
PROJECT='dwkpwriofssxmlgvyfyt'
BASE='0003_commerce_core'
CORE=('users','stores','products','store_inventory','stock_batches','sales','commerce_orders')
ROOT=Path(__file__).resolve().parents[1]

def target_kind(url):
    if url.get_backend_name()!='postgresql':raise ValueError('PostgreSQL required')
    if url.host in ('localhost','127.0.0.1','::1'):return 'local'
    if url.host==f'db.{PROJECT}.supabase.co' or (url.host and url.host.endswith('.pooler.supabase.com') and url.username==f'postgres.{PROJECT}'):
        return 'approved-supabase'
    raise ValueError('Unrecognized database target; inspect configuration manually')

def inspect(engine):
    with engine.connect() as c:
        schema=c.execute(text('SELECT current_schema()')).scalar_one()
        if schema!='public':raise ValueError('Expected public schema')
        version=c.execute(text("SELECT to_regclass('public.alembic_version') IS NOT NULL")).scalar_one()
        revision=c.execute(text('SELECT version_num FROM public.alembic_version')).scalar_one() if version else None
        ssl=c.execute(text('SELECT ssl FROM pg_stat_ssl WHERE pid=pg_backend_pid()')).scalar_one()
        counts={}
        for t in CORE:
            exists=c.execute(text('SELECT to_regclass(:name) IS NOT NULL'),{'name':'public.'+t}).scalar_one()
            counts[t]=c.execute(text('SELECT count(*) FROM public.'+t)).scalar_one() if exists else None
        return {'revision':revision,'tls':bool(ssl),'counts':counts,'ready':revision==HEAD}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--upgrade',action='store_true')
    p.add_argument('--require-head',action='store_true')
    args=p.parse_args()
    settings=get_settings()
    if len(settings.JWT_SECRET.encode())<32 or settings.JWT_SECRET.lower().startswith('change-me'):
        raise SystemExit('Set a private JWT_SECRET of at least 32 bytes in services/api/.env')
    url=make_url(settings.DATABASE_URL)
    kind=target_kind(url)
    engine=create_engine(url,hide_parameters=True,pool_pre_ping=True)
    try:
        before=inspect(engine)
        print(json.dumps({'target':kind,'database':url.database,**before},indent=2))
        if kind=='approved-supabase' and not before['tls']:raise SystemExit('Hosted TLS required')
        if args.upgrade and not before['ready']:
            if kind=='approved-supabase':
                if before['revision'] not in (BASE,'0013_security_sessions','0014_order_budget','0015_delivery_batches','0018_partial_damage') or any(v!=0 for v in before['counts'].values()):
                    raise SystemExit('Hosted target is not the reviewed empty revision 0003, 0013, 0014 or 0015; stop and reconcile.')
                phrase='UPGRADE '+PROJECT
            else:
                if before['revision'] not in (None,BASE,'0013_security_sessions','0014_order_budget','0015_delivery_batches','0018_partial_damage'):raise SystemExit('Unexpected local revision; review manually')
                if any(v not in (None,0) for v in before['counts'].values()):raise SystemExit('Nonempty local target; review and back up manually')
                phrase='UPGRADE LOCAL '+str(url.database)
            if input('After backup and stopping all writers, type '+phrase+': ')!=phrase:
                raise SystemExit('Cancelled')
            cfg=Config(str(ROOT/'alembic.ini'))
            cfg.set_main_option('script_location',str(ROOT/'alembic'))
            command.upgrade(cfg,'head')
            after=inspect(engine)
            print(json.dumps(after,indent=2))
            if not after['ready']:raise SystemExit('Unexpected migration revision')
        elif args.require_head and not before['ready']:raise SystemExit('Database migration required')
    finally:engine.dispose()

if __name__=='__main__':
    try:main()
    except Exception as exc:
        # SQL and connection errors may contain private connection details.
        raise SystemExit('Deployment preflight failed: '+type(exc).__name__+'; inspect local configuration privately') from None
