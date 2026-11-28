"""Explicit scheduler process; never starts implicitly inside the web API."""
import argparse
import logging
import time
from datetime import datetime,timezone
from .proactive import tick,dump,run

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--watch',action='store_true')
    p.add_argument('--interval',type=int,default=60)
    p.add_argument('--limit',type=int,default=25)
    a=p.parse_args()
    if not 30<=a.interval<=3600 or not 1<=a.limit<=100:p.error('Interval 30–3600 seconds; batch 1–100')
    logging.basicConfig(level=logging.INFO)
    while True:
        start=datetime.now(timezone.utc)
        try:logging.info('Proactive sweep: %s',tick(a.limit))
        except Exception:
            logging.error('Proactive sweep failed; verify migration/database and local diagnostics')
            try:
                from app.database.session import SessionLocal
                with SessionLocal.begin() as db:
                    run(db,"INSERT INTO public.proactive_worker_runs(started_at,status,counts) VALUES(:start,'failed','{}'::jsonb)",start=start)
            except Exception:pass
            if not a.watch:raise SystemExit(1)
        if not a.watch:break
        time.sleep(a.interval)

if __name__=='__main__':main()
