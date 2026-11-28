"""Populated 0018 -> 0019 acceptance; strictly disposable loopback PostgreSQL."""
import os
import uuid
from pathlib import Path
from sqlalchemy import create_engine,text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import IntegrityError
from alembic import command
from alembic.config import Config


def main():
    url=make_url(os.environ['DATABASE_URL'])
    if url.host not in ('127.0.0.1','localhost','::1') or url.database!='retail_connect_approval_test':
        raise SystemExit('Refusing non-disposable database')
    e=create_engine(url,hide_parameters=True)
    ids=[uuid.uuid4() for _ in range(6)]
    roles=['admin','owner','delivery_partner','customer','staff','owner']
    def snapshot(c):
        return c.execute(text('SELECT id,role,is_active,email,password_hash,full_name,created_at_utc,updated_at_utc FROM public.users ORDER BY id')).all()
    with e.begin() as c:
        assert c.execute(text('SELECT version_num FROM public.alembic_version')).scalar_one()=='0018_partial_damage'
        assert c.execute(text('SELECT count(*) FROM public.users')).scalar_one()==0
        for i,(uid,role) in enumerate(zip(ids,roles)):
            c.execute(text("INSERT INTO public.users(id,email,password_hash,full_name,role,is_active) VALUES(:id,:email,'synthetic-hash','Synthetic fixture',:role,:active)"),{'id':uid,'email':f'{uid.hex}@example.invalid','role':role,'active':i!=5})
        sid=uuid.uuid4()
        c.execute(text("INSERT INTO public.application_sessions(id,user_id,expires_at) VALUES(:sid,:uid,now()+interval '1 hour')"),{'sid':sid,'uid':ids[0]})
        before=snapshot(c)
    cfg=Config(str(Path(__file__).resolve().parents[1]/'alembic.ini'))
    command.upgrade(cfg,'0019_role_signup_approval')
    with e.begin() as c:
        assert c.execute(text('SELECT version_num FROM public.alembic_version')).scalar_one()=='0019_role_signup_approval'
        assert snapshot(c)==before
        assert c.execute(text("SELECT count(*) FROM public.users WHERE approval_status='approved' AND approval_requested_at_utc IS NULL AND approval_decided_at_utc IS NULL AND approval_decided_by_user_id IS NULL")).scalar_one()==6
        assert c.execute(text('SELECT count(*) FROM public.application_sessions WHERE id=:sid AND revoked_at IS NULL'),{'sid':sid}).scalar_one()==1
        assert c.execute(text("SELECT relrowsecurity FROM pg_class WHERE oid='public.users'::regclass")).scalar_one()
        assert c.execute(text("SELECT count(*) FROM pg_roles WHERE rolname IN ('anon','authenticated','service_role') AND (has_table_privilege(oid,'public.users','SELECT,INSERT,UPDATE,DELETE') OR has_any_column_privilege(oid,'public.users','SELECT,INSERT,UPDATE,REFERENCES'))")).scalar_one()==0
        assert c.execute(text("SELECT count(*) FROM pg_constraint WHERE conrelid='public.users'::regclass AND convalidated AND conname IN ('ck_users_approval_status','ck_users_pending_role','ck_users_pending_inactive','ck_users_approval_decision','users_approval_decided_by_user_id_fkey')")).scalar_one()==5
        assert c.execute(text("SELECT indisvalid AND indpred IS NOT NULL FROM pg_index WHERE indexrelid='public.idx_users_pending_approval'::regclass")).scalar_one()
        for role in ['owner','delivery_partner','admin']:
            uid=uuid.uuid4()
            c.execute(text("INSERT INTO public.users(id,email,password_hash,full_name,role,is_active,approval_status,approval_requested_at_utc) VALUES(:id,:email,'synthetic','Applicant',:role,false,'pending',now())"),{'id':uid,'email':f'{uid.hex}@example.invalid','role':role})
            for invalid in ["is_active=true","approval_requested_at_utc=NULL","role='customer'","approval_status='invalid'"]:
                try:
                    with c.begin_nested():c.execute(text('UPDATE public.users SET '+invalid+' WHERE id=:id'),{'id':uid})
                except IntegrityError:pass
                else:raise AssertionError('Invalid pending state accepted')
            c.execute(text("UPDATE public.users SET approval_status='approved',is_active=true,approval_decided_at_utc=now(),approval_decided_by_user_id=:admin WHERE id=:id"),{'admin':ids[0],'id':uid})
        assert c.execute(text("SELECT count(*) FROM public.users WHERE approval_decided_by_user_id=:id"),{'id':ids[0]}).scalar_one()==3
    command.upgrade(cfg,'0019_role_signup_approval')
    print('Verified populated 0018 to 0019: existing account attributes and session preserved, role constraints, self-FK, RLS, grants, index and repeat upgrade.')
    e.dispose()


if __name__=='__main__':
    main()
