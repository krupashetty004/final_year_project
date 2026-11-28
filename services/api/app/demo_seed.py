"""One-time, opt-in synthetic demo import. Never resets an existing database.

Run from services/api: python -m app.demo_seed [--apply] [--rebase]
Dry run only reads the source snapshot; --apply requires interactive confirmation.
The original SQLite dataset remains unchanged. All accounts except four selected
demo roles are disabled; credentials are prompted privately, not printed or saved.
"""
import argparse
import getpass
import hashlib
import sqlite3
import uuid
from datetime import date,datetime,timedelta,timezone
from decimal import Decimal
from pathlib import Path
from sqlalchemy import MetaData,Table,Boolean,Date,DateTime,Numeric,Uuid,text
from app.core.security import hash_password

ROOT=Path(__file__).resolve().parents[3]
TABLES=('users','stores','products','product_aliases','suppliers','store_inventory',
        'stock_batches','sales','price_history','competitor_prices')
REFERENCE_DAY=date(2026,11,13)
ADMIN_ID=uuid.UUID('a1b2c3d4-e5f6-4789-abcd-100000000043')
DEMO_ROLES=('owner','customer','delivery_partner','admin')

def read_snapshot(path):
    with sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True) as conn:
        conn.row_factory=sqlite3.Row
        if conn.execute('PRAGMA integrity_check').fetchone()[0]!='ok':
            raise ValueError('SQLite integrity check failed')
        if conn.execute('PRAGMA foreign_key_check').fetchone() is not None:
            raise ValueError('SQLite foreign key check failed')
        result={name:[dict(r) for r in conn.execute('SELECT * FROM '+name+' ORDER BY id')] for name in TABLES}
    for name,records in result.items():
        if name!='product_aliases' and name not in ('store_inventory','stock_batches','price_history'):
            if any(r.get('is_synthetic')!=1 for r in records):
                raise ValueError('Source contains non-synthetic rows in '+name)
    if any(r['source']!='synthetic_seed' for r in result['product_aliases']):
        raise ValueError('Unexpected alias provenance')
    return result

def select_accounts(data):
    selected={}
    # Use the first verified store with the greatest number of listings.
    counts={}
    for r in data['store_inventory']:
        counts[r['store_id']]=counts.get(r['store_id'],0)+1
    store=max((r for r in data['stores'] if r['is_verified']),key=lambda r:(counts.get(r['id'],0),r['store_code']))
    selected['owner']=next(r['id'] for r in data['users'] if r['id']==store['owner_id'])
    for role in ('customer','delivery_partner'):
        selected[role]=next(r['id'] for r in data['users'] if r['role']==role)
    selected['admin']=str(ADMIN_ID)
    return selected,store

def prepare(data,hashes,rebase=False,today=None):
    selected,store=select_accounts(data)
    shift=(today or datetime.now(timezone.utc).date())-REFERENCE_DAY if rebase else timedelta()
    for r in data['users']:
        role=r['role']
        enabled=selected.get(role)==r['id']
        # Replace even synthetic email/phone values with reserved example addresses.
        r['email']=('demo-'+role if enabled else 'inactive-'+r['id'])+'@example.invalid'
        r['phone']=None
        r['password_hash']=hashes[role] if enabled else 'disabled'
        r['is_active']=int(enabled)
    data['users'].append(dict(id=str(ADMIN_ID),email='demo-admin@example.invalid',password_hash=hashes['admin'],
        full_name='Demo Administrator',phone=None,role='admin',preferred_language='en',
        is_active=1,is_synthetic=1,created_at_utc='2026-11-13T12:00:00+00:00',
        updated_at_utc='2026-11-13T12:00:00+00:00'))
    for r in data['suppliers']: r['contact_phone']=None
    for r in data['store_inventory']:
        # Snapshot reserved quantities lack corresponding orders; do not import phantom holds.
        r['reserved_qty']=0
        r['last_price_changed_at_utc']=None
    for r in data['stock_batches']:
        if r['remaining_qty']==0:r['status']='depleted'
    return selected,store,shift

def convert(record,table,shift):
    out={}
    for col in table.columns:
        if col.name not in record: continue
        v=record[col.name]
        if v is not None:
            t=col.type
            if isinstance(t,Uuid):v=uuid.UUID(str(v))
            elif isinstance(t,Boolean):v=bool(v)
            elif isinstance(t,DateTime):v=datetime.fromisoformat(v)+shift
            elif isinstance(t,Date):v=date.fromisoformat(v)+shift
            elif isinstance(t,Numeric):v=Decimal(str(v))
        out[col.name]=v
    return out

def import_snapshot(engine,data,shift):
    with engine.begin() as conn:
        if conn.dialect.name!='postgresql':raise ValueError('PostgreSQL required')
        revision=conn.execute(text('SELECT version_num FROM public.alembic_version')).scalar_one()
        if revision not in ('0004_delivery_lifecycle','0005_inventory_ops','0006_vision_review','0007_semantic_shopping','0008_road_dispatch','0009_agent_orchestration','0010_proactive_intelligence','0011_shopping_lists','0012_portal_addresses','0013_security_sessions','0014_order_budget','0015_delivery_batches','0016_refund_reconciliation','0017_partial_refunds','0018_partial_damage','0019_role_signup_approval'):
            raise ValueError('Upgrade to the expected Alembic revision first')
        # Lock all affected core tables before checking emptiness to avoid races.
        conn.execute(text('LOCK TABLE '+','.join('public.'+n for n in TABLES)+
                          ' IN SHARE ROW EXCLUSIVE MODE'))
        for name in TABLES:
            if conn.execute(text('SELECT EXISTS(SELECT 1 FROM public.'+name+')')).scalar_one():
                raise ValueError('Refusing nonempty target table: '+name)
        metadata=MetaData(schema='public')
        for name in TABLES:
            table=Table(name,metadata,autoload_with=conn)
            records=data[name]
            for pos in range(0,len(records),500):
                converted=[convert(r,table,shift) for r in records[pos:pos+500]]
                if converted:conn.execute(table.insert(),converted)
            count=conn.execute(text('SELECT count(*) FROM public.'+name)).scalar_one()
            if count!=len(records):raise RuntimeError('Count mismatch: '+name)
        # Exact stock conservation for the original one-batch snapshot.
        bad=conn.execute(text("""SELECT count(*) FROM public.store_inventory i
          WHERE i.reserved_qty<>0 OR i.available_qty<>(SELECT COALESCE(sum(b.remaining_qty),0)
          FROM public.stock_batches b WHERE b.store_inventory_id=i.id)""")).scalar_one()
        if bad:raise RuntimeError('Stock conservation check failed')

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source',type=Path,default=ROOT/'database'/'retail_connect.sqlite')
    parser.add_argument('--apply',action='store_true')
    parser.add_argument('--rebase',action='store_true',help='Shift synthetic history/expiry to today for demonstration only')
    args=parser.parse_args()
    data=read_snapshot(args.source)
    selected,store=select_accounts(data)
    print('Source SHA256:',hashlib.sha256(args.source.read_bytes()).hexdigest())
    print('Source counts:',{k:len(v) for k,v in data.items()})
    print('Demo store:',store['name'],'coordinates:',store['latitude'],store['longitude'])
    print('Date rebasing:',args.rebase,'; placeholder product images excluded; reserved snapshot values cleared on import.')
    if not args.apply:return
    from app.database.session import engine
    print('Target:',engine.url.host,'database:',engine.url.database)
    if input('Type IMPORT SYNTHETIC to confirm one-time import into an empty target: ')!='IMPORT SYNTHETIC':
        print('Cancelled');return
    hashes={};raws=[]
    for role in DEMO_ROLES:
        raw=getpass.getpass('Private demo '+role+' password (12+ characters): ')
        if raw in raws:raise ValueError('Use different passwords for each role')
        if raw!=getpass.getpass('Confirm password: '):raise ValueError('Passwords differ')
        hashes[role]=hash_password(raw);raws.append(raw)
    raws.clear()
    _,_,shift=prepare(data,hashes,args.rebase)
    import_snapshot(engine,data,shift)
    print('Committed synthetic rows:',{k:len(v) for k,v in data.items()})
    print('Enabled logins:',', '.join('demo-'+r+'@example.invalid' for r in DEMO_ROLES))
    print('Use the four passwords entered privately. Other imported accounts are disabled.')

if __name__=='__main__':main()
