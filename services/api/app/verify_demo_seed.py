"""CI-only import of actual tracked SQLite snapshot and login smoke. Never hosted."""
from secrets import token_urlsafe
from sqlalchemy import text
from app.database.session import engine
from app.demo_seed import ROOT,DEMO_ROLES,read_snapshot,prepare,import_snapshot
from app.core.security import hash_password
from app.main import app
from fastapi.testclient import TestClient

def main():
    assert engine.url.host in ('localhost','127.0.0.1','::1') and engine.url.database=='retail_connect_seed_test'
    data=read_snapshot(ROOT/'database'/'retail_connect.sqlite')
    from app.modules.forecasting.data_quality import audit_sales
    from app.verify_stage19_forecast import benchmark
    import json
    print('SOURCE_DATA_QUALITY',json.dumps(audit_sales(data['sales'],data['store_inventory'])))
    print('STAGE19_FORECAST_BENCHMARK',json.dumps(benchmark()))
    passwords={role:token_urlsafe(24) for role in DEMO_ROLES}
    _,store,shift=prepare(data,{role:hash_password(pw) for role,pw in passwords.items()},True)
    import_snapshot(engine,data,shift)
    with engine.connect() as c:
        assert c.execute(text('SELECT count(*) FROM public.users WHERE is_active')).scalar_one()==4
        assert c.execute(text('SELECT count(*) FROM public.store_inventory WHERE reserved_qty<>0')).scalar_one()==0
    client=TestClient(app)
    tokens={}
    for role,pw in passwords.items():
        r=client.post('/api/v1/auth/login',json={'email':'demo-'+role+'@example.invalid','password':pw})
        assert r.status_code==200, 'Demo login failed: '+role
        tokens[role]={'Authorization':'Bearer '+r.json()['access_token']}
        me=client.get('/api/v1/auth/me',headers=tokens[role])
        assert me.status_code==200 and me.json()['role']==role
    try:import_snapshot(engine,data,shift)
    except ValueError:pass
    else:raise AssertionError('Second import must fail')
    print('Verified synthetic import, stock conservation, four role logins, repeat import rejection.')
    print('Imported counts:',{k:len(v) for k,v in data.items()})
    print('Demo store:',store['name'])
    if '--browser' in __import__('sys').argv:
        from app.agents.proactive import tick
        # Exercise actual worker against imported synthetic stock and sales,
        # without altering physical inventory, price or sales rows.
        def inventory_snapshot():
            with engine.connect() as c:
                return c.execute(text("""SELECT id,available_qty,reserved_qty,selling_price_paise,version
                    FROM public.store_inventory ORDER BY id""")).all()
        before=inventory_snapshot()
        counts=tick(5)
        assert counts['checked']+counts['partial']==5 and counts['failed']==0, counts
        assert inventory_snapshot()==before
        with engine.connect() as c:
            assert c.execute(text('SELECT count(*) FROM public.proactive_inventory_checks')).scalar_one()==5
            assert c.execute(text('SELECT count(*) FROM public.proactive_worker_runs')).scalar_one()==1
        print('Verified seeded proactive worker without changing inventory or prices:',counts)
        path='/api/v1/intelligence/stores/'+str(store['id'])+'/summary'
        report=client.get(path,headers=tokens['owner'])
        assert report.status_code==200,report.text[:400]
        a=report.json()['advisor']
        assert a['listings']>0 and a['consistent_listings']+a['discrepancies']==a['listings']
        assert 0<=a['ledger_agreement_pct']<=100 and len(a['actions'])<=20
        assert a['expired_cost_paise']>=0 and a['expiry_cost_paise']>=0
        assert client.get(path,headers=tokens['customer']).status_code==403
        assert client.get(path,headers=tokens['admin']).status_code==200
        assert inventory_snapshot()==before
        print('Verified owner-scoped merchant advisor, nonnegative expiry exposure and read-only stock.', {k:v for k,v in a.items() if k not in ('actions','notice')})
        waste_path='/api/v1/intelligence/stores/'+str(store['id'])+'/waste-plan'
        waste=client.get(waste_path,headers=tokens['owner'])
        assert waste.status_code==200,waste.text[:400]
        assert waste.json()['status']=='ok'
        assert client.get(waste_path,headers=tokens['customer']).status_code==403
        assert client.get(waste_path,headers=tokens['admin']).status_code==200
        for item in waste.json()['items']:
            if item['status']=='scenario_only':
                from decimal import Decimal
                q=[Decimal(item['scenarios'][k]['expired_qty']) for k in ('low','base','high')]
                assert q[0]>=q[1]>=q[2]>=0
        assert inventory_snapshot()==before
        print('Verified read-only waste scenarios, role access and stock preservation:',len(waste.json()['items']))
        from app.verify_browser import start_browser_smoke
        start_browser_smoke(passwords,store)
if __name__=='__main__':main()
