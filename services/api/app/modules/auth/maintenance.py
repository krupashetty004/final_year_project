"""Explicit local auth maintenance; no background process created by import."""
from sqlalchemy import text
from app.database.session import SessionLocal

def main():
    with SessionLocal.begin() as db:
        for table,column,interval in [('auth_rate_windows','window_start','2 days'),('application_sessions','expires_at','7 days'),('security_events','created_at','90 days')]:
            result=db.execute(text(f"""WITH old AS (SELECT ctid FROM public.{table} WHERE {column}<now()-interval '{interval}'
              LIMIT 1000 FOR UPDATE SKIP LOCKED) DELETE FROM public.{table} t USING old WHERE t.ctid=old.ctid"""))
            print(table,result.rowcount)
if __name__=='__main__':main()
