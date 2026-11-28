"""Explicit local Compose migration only; never a hosted migration path."""
from alembic import command
from alembic.config import Config
from sqlalchemy import text
from app.database.session import engine
from app.deploy import HEAD

def main():
    if engine.url.host!='postgres' or engine.url.database!='retail_connect':
        raise SystemExit('Docker migration only supports the dedicated Compose database')
    with engine.connect() as c:
        exists=c.execute(text("SELECT to_regclass('public.alembic_version') IS NOT NULL")).scalar_one()
        if exists:
            revision=c.execute(text('SELECT version_num FROM public.alembic_version')).scalar_one()
            if revision!=HEAD:
                raise SystemExit('Existing Docker database has another revision; back up and explicitly review before upgrading')
            print('Local Docker schema already at expected head.')
            return
        if c.execute(text("SELECT to_regclass('public.users') IS NOT NULL")).scalar_one():
            raise SystemExit('Unexpected existing schema; refusing implicit adoption')
    command.upgrade(Config('alembic.ini'),'head')
    with engine.connect() as c:
        assert c.execute(text('SELECT version_num FROM public.alembic_version')).scalar_one()==HEAD
    print('Initialized dedicated local Docker schema.')
if __name__=='__main__':main()
