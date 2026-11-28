"""Run a bounded expiry sweep from a scheduler; optional continuous local worker.

Usage: python -m app.modules.commerce.expiry_worker [--watch]
Do not run against an un-migrated database. Partly prepared orders require review.
"""
import argparse
import logging
import time
from app.database.session import SessionLocal
from .service import expire_stale

def sweep(max_orders=100):
    count=0
    for _ in range(max_orders):
        with SessionLocal.begin() as db:
            n=expire_stale(db,limit=1)
        count+=n
        if not n: break
    return count

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--watch',action='store_true')
    args=parser.parse_args()
    while True:
        try: logging.warning('Expired %s orders',sweep())
        except Exception:
            logging.error('Expiry sweep failed; check database and migrations')
            if not args.watch: raise SystemExit(1)
        if not args.watch: break
        time.sleep(60)

if __name__=='__main__': main()
