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
from sqlalchemy.dialects.postgresql import insert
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

def import_snapshot(engine,data,shift,*,additive=False):
    counts={}
    with engine.begin() as conn:
        if conn.dialect.name!='postgresql':raise ValueError('PostgreSQL required')
        if additive and (engine.url.host not in ('127.0.0.1','localhost','::1') or
                         engine.url.database not in ('retail_connect_dev','retail_connect_seed_test')):
            raise ValueError('Additive demonstration import requires an explicitly supported local database')
        revision=conn.execute(text('SELECT version_num FROM public.alembic_version')).scalar_one()
        if revision not in ('0004_delivery_lifecycle','0005_inventory_ops','0006_vision_review','0007_semantic_shopping','0008_road_dispatch','0009_agent_orchestration','0010_proactive_intelligence','0011_shopping_lists','0012_portal_addresses','0013_security_sessions','0014_order_budget','0015_delivery_batches','0016_refund_reconciliation','0017_partial_refunds','0018_partial_damage','0019_role_signup_approval'):
            raise ValueError('Upgrade to the expected Alembic revision first')
        # Lock all affected core tables before checking emptiness to avoid races.
        conn.execute(text('LOCK TABLE '+','.join('public.'+n for n in TABLES)+
                          ' IN SHARE ROW EXCLUSIVE MODE'))
        for name in TABLES:
            if not additive and conn.execute(text('SELECT EXISTS(SELECT 1 FROM public.'+name+')')).scalar_one():
                raise ValueError('Refusing nonempty target table: '+name)
        metadata=MetaData(schema='public')
        for name in TABLES:
            table=Table(name,metadata,autoload_with=conn)
            records=data[name]
            counts[name]=0
            for pos in range(0,len(records),500):
                converted=[convert(r,table,shift) for r in records[pos:pos+500]]
                if not converted:continue
                if additive:
                    for key in ('is_synthetic','source','email','store_code','sku_code','store_id','product_id','store_inventory_id'):
                        if key not in converted[0]:continue
                        existing=dict(conn.execute(table.select().with_only_columns(table.c.id,table.c[key]).where(
                            table.c.id.in_([r['id'] for r in converted]))).all())
                        if any(r['id'] in existing and existing[r['id']]!=r[key] for r in converted):
                            raise ValueError('Existing record conflicts with synthetic '+name)
                    statement=insert(table).values(converted).on_conflict_do_nothing(index_elements=[table.c.id])
                    counts[name]+=len(conn.execute(statement.returning(table.c.id)).all())
                else:
                    conn.execute(table.insert(),converted)
                    counts[name]+=len(converted)
        # Exact stock conservation for the original one-batch snapshot.
        if not additive:
            bad=conn.execute(text("""SELECT count(*) FROM public.store_inventory i
          WHERE i.reserved_qty<>0 OR i.available_qty<>(SELECT COALESCE(sum(b.remaining_qty),0)
          FROM public.stock_batches b WHERE b.store_inventory_id=i.id)""")).scalar_one()
            if bad:raise RuntimeError('Stock conservation check failed')
    return counts

def import_demo_photos(engine,store_id):
    from app.modules.portal.product_images import ROOT as image_root, PREFIX
    if engine.url.host not in ('127.0.0.1','localhost','::1') or engine.url.database not in ('retail_connect_dev','retail_connect_seed_test'):
        raise ValueError('Demo photos are supported only on local development databases')
    assets={'basmati rice':'basmati.webp','toor dal':'toor-dal.webp','desi cow ghee':'ghee.webp'}
    files={name:(ROOT/'services'/'api'/'demo_assets'/file).read_bytes() for name,file in assets.items()}
    image_root.mkdir(parents=True,exist_ok=True)
    created=[]
    try:
        with engine.begin() as conn:
            conn.execute(text("SELECT id FROM public.stores WHERE id=:id AND is_synthetic FOR UPDATE"),{'id':store_id}).scalar_one()
            items=conn.execute(text("""SELECT i.product_id,p.name FROM public.store_inventory i
              JOIN public.products p ON p.id=i.product_id
              WHERE i.store_id=:store AND p.is_synthetic AND NOT EXISTS(
                SELECT 1 FROM public.product_images x WHERE x.store_id=i.store_id AND x.product_id=i.product_id
                AND NOT x.is_reference AND x.storage_path LIKE 'catalogue-local/%')
              FOR UPDATE OF i"""),{'store':store_id}).mappings()
            for item in items:
                data=next((content for name,content in files.items() if name in item['name'].lower()),None)
                if data is None:continue
                image_id=uuid.uuid4()
                file=image_root/f'{image_id}.webp'
                with file.open('xb') as output:
                    created.append(file)
                    output.write(data)
                conn.execute(text("""INSERT INTO public.product_images
                  (id,product_id,store_id,storage_path,image_url,is_reference,embedding_model)
                  VALUES(:id,:product,:store,:path,:url,false,'demo-illustration')"""),
                  {'id':image_id,'product':item['product_id'],'store':store_id,'path':f'{PREFIX}{image_id}.webp',
                   'url':f'/catalogue/images/{image_id}'})
    except Exception:
        for file in created:file.unlink(missing_ok=True)
        raise
    return len(created)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source',type=Path,default=ROOT/'database'/'retail_connect.sqlite')
    parser.add_argument('--apply',action='store_true')
    parser.add_argument('--additive',action='store_true',help='Preserve existing local records and skip imported IDs')
    parser.add_argument('--demo-photos',action='store_true',help='Attach labelled synthetic ingredient photos on a local database')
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
    mode='additive local import' if args.additive else 'one-time import into an empty target'
    if input('Type IMPORT SYNTHETIC to confirm '+mode+': ')!='IMPORT SYNTHETIC':
        print('Cancelled');return
    hashes={};raws=[]
    roles=tuple(role for role in DEMO_ROLES if role!='admin' or not args.additive)
    for role in roles:
        raw=getpass.getpass('Private demo '+role+' password (12+ characters): ')
        if raw in raws:raise ValueError('Use different passwords for each role')
        if raw!=getpass.getpass('Confirm password: '):raise ValueError('Passwords differ')
        hashes[role]=hash_password(raw);raws.append(raw)
    raws.clear()
    _,_,shift=prepare(data,{**hashes,'admin':hashes.get('admin','disabled')},args.rebase)
    if args.additive:
        data['users']=[r for r in data['users'] if r['id']!=str(ADMIN_ID)]
    print('Committed synthetic rows:',import_snapshot(engine,data,shift,additive=args.additive))
    if args.demo_photos:
        print('Added catalogue photos:',import_demo_photos(engine,store['id']))
    print('Demo logins:',', '.join('demo-'+r+'@example.invalid' for r in roles))
    print('Use the passwords entered privately for the first import. Re-imports preserve existing passwords.')

if __name__=='__main__':main()
