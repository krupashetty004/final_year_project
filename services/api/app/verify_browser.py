"""Disposable CI only. Real Chromium + Vite + FastAPI + seeded PostgreSQL.

No screenshots or logs containing credentials are retained. Passwords exist only
in memory for this disposable process, never in the hosted project.
"""
import os
import re
import signal
import subprocess
import sys
import tempfile
import time
from decimal import Decimal
from urllib.request import urlopen
from sqlalchemy import text
from app.database.session import engine
from app.demo_seed import ROOT

def wait_http(url,proc):
    deadline=time.monotonic()+60
    while time.monotonic()<deadline:
        if proc.poll() is not None:raise RuntimeError('Local service exited before readiness')
        try:
            with urlopen(url,timeout=2) as response:
                if response.status==200:return
        except OSError:pass
        time.sleep(.3)
    raise RuntimeError('Local service readiness timed out')

def start_browser_smoke(passwords,store):
    from playwright.sync_api import sync_playwright,expect
    assert engine.url.host in ('127.0.0.1','localhost','::1') and engine.url.database=='retail_connect_seed_test'
    with engine.connect() as c:
        item=c.execute(text("""SELECT i.id,p.sku_code,p.name,i.unit_type,i.cost_price_paise,i.available_qty,i.version
          FROM public.store_inventory i JOIN public.products p ON p.id=i.product_id
          WHERE i.store_id=:id ORDER BY p.name,i.id LIMIT 1"""),{'id':store['id']}).mappings().one()
    def record():
        with engine.connect() as c:
            row=c.execute(text('SELECT available_qty,version FROM public.store_inventory WHERE id=:id'),{'id':item['id']}).one()
            count=c.execute(text('SELECT count(*) FROM public.merchant_stock_operations WHERE inventory_id=:id'),{'id':item['id']}).scalar_one()
            return row[0],row[1],count
    roles={'customer':'Featured groceries','owner':'Merchant workspace',
           'delivery_partner':'Assigned deliveries','admin':'Administration'}
    role_labels={'customer':'Customer','owner':'Merchant','delivery_partner':'Delivery agent','admin':'Administrator'}
    processes=[]
    with tempfile.TemporaryFile() as output:
        try:
            for args,cwd in [
                ([sys.executable,'-m','uvicorn','app.main:app','--host','127.0.0.1','--port','8000','--no-access-log'],ROOT/'services'/'api'),
                (['npm','run','dev:live','--','--port','5173','--strictPort'],ROOT)]:
                processes.append(subprocess.Popen(args,cwd=cwd,stdout=output,stderr=subprocess.STDOUT,start_new_session=True))
            wait_http('http://127.0.0.1:8000/health',processes[0])
            wait_http('http://127.0.0.1:5173/',processes[1])
            from app.release_check import check
            readiness=check('windows')
            assert readiness['passed'],readiness
            print('Verified credential-free live runtime acceptance:',readiness['checks'])
            with sync_playwright() as p:
                browser=p.chromium.launch()
                role_failures=[]
                try:
                    for role,heading in roles.items():
                        context=browser.new_context(viewport={'width':390,'height':844} if role=='customer' else {'width':1280,'height':900})
                        page=context.new_page()
                        failures=[]
                        page.on('pageerror',lambda error:failures.append('Uncaught JavaScript error'))
                        page.on('response',lambda response:failures.append('API 5xx') if '/live-api/' in response.url and response.status>=500 else None)
                        page.on('dialog',lambda dialog:dialog.accept())
                        try:
                            page.goto('http://127.0.0.1:5173/',wait_until='domcontentloaded')
                            page.get_by_role('tab',name='Create account',exact=True).click()
                            expect(page.get_by_role('heading',name='Create your account')).to_be_visible()
                            page.get_by_role('button',name=role_labels[role],exact=True).click()
                            expect(page.get_by_role('button',name='Create customer account' if role=='customer' else 'Submit for admin approval',exact=True)).to_be_visible()
                            if role!='customer':
                                expect(page.get_by_text('New merchant, delivery agent, and administrator accounts stay inactive until an existing administrator approves them.')).to_be_visible()
                            page.get_by_role('tab',name='Sign in',exact=True).click()
                            expect(page.get_by_role('heading',name='Welcome back')).to_be_visible()
                            page.get_by_role('button',name=role_labels[role],exact=True).click()
                            page.get_by_label('Email',exact=True).fill('demo-'+role+'@example.invalid')
                            page.get_by_label('Password',exact=True).fill(passwords[role])
                            page.get_by_role('button',name='Sign in',exact=True).click()
                            expect(page.get_by_role('heading',name=heading,exact=True)).to_be_visible(timeout=30000)
                            if role=='customer':
                                page.locator('header details summary').click()
                                page.get_by_label('Interface language').select_option('kn')
                                expect(page.get_by_role('heading',name='ಆಯ್ದ ದಿನಸಿ ಪದಾರ್ಥಗಳು')).to_be_visible()
                                page.get_by_label('ಇಂಟರ್ಫೇಸ್ ಭಾಷೆ',exact=True).select_option('hi')
                                expect(page.get_by_role('heading',name='चुनिंदा किराना सामान')).to_be_visible()
                                page.get_by_label('इंटरफेस की भाषा',exact=True).select_option('te')
                                expect(page.get_by_role('heading',name='ఎంచుకున్న కిరాణా సరుకులు')).to_be_visible()
                                page.get_by_label('ఇంటర్‌ఫేస్ భాష',exact=True).select_option('en')
                                expect(page.get_by_role('heading',name=heading,exact=True)).to_be_visible()
                                page.locator('header details summary').click()
                                search=page.get_by_label('Search groceries')
                                expect(search).to_be_visible()
                                expect(page.get_by_role('button',name='Add to basket',exact=True).first).to_be_visible(timeout=30000)
                                search.fill('biriyani')
                                search.press('Enter')
                                expect(page.get_by_text('Showing results for biryani',exact=True)).to_be_visible()
                                search.fill('')
                                search.press('Enter')
                                expect(page.get_by_role('button',name='Add to basket',exact=True).first).to_be_visible(timeout=30000)
                                context.set_offline(True)
                                page.get_by_role('button',name='Search',exact=True).click()
                                expect(page.get_by_text('Cached product names only',exact=False)).to_be_visible()
                                expect(page.get_by_role('button',name='Add to basket',exact=True).first).to_be_visible()
                                page.get_by_role('button',name='Add to basket',exact=True).first.click()
                                page.get_by_role('button',name='Open basket',exact=True).click()
                                expect(page.get_by_role('button',name='Review basket and availability',exact=True)).to_be_disabled()
                                page.get_by_label('Search groceries').fill('uncached-ci-query')
                                page.get_by_role('button',name='Search',exact=True).click()
                                expect(page.get_by_text('No recent cached results for this search.',exact=False)).to_be_visible()
                                expect(page.get_by_role('button',name='Add to basket',exact=True)).to_have_count(0)
                                context.set_offline(False)
                                page.get_by_label('Search groceries').fill('')
                                page.get_by_role('button',name='Search',exact=True).click()
                                expect(page.get_by_role('button',name='Add to basket',exact=True).first).to_be_visible(timeout=30000)
                                expect(page.get_by_text('Cached product names only',exact=False)).to_have_count(0)
                                print('Verified offline exact-query catalogue snapshot, blocked live basket and reconnect refresh.')
                            if role=='owner':
                                page.get_by_role('navigation',name='Workspace navigation').get_by_role('button',name='Inventory',exact=True).click()
                                selector=page.get_by_role('combobox',name='Your store',exact=True)
                                expect(selector).to_be_enabled(timeout=30000)
                                expect(selector.locator('option[value="'+str(store['id'])+'"]')).to_have_count(1,timeout=30000)
                                if selector.input_value()!=str(store['id']):
                                    selector.select_option(str(store['id']))
                                page.get_by_label('Filter inventory').fill(item['sku_code'])
                                page.get_by_role('button',name='Refresh inventory',exact=True).click()
                                expect(page.get_by_role('button',name='Stock actions',exact=True)).to_have_count(1,timeout=30000)
                                page.get_by_role('button',name='Stock actions',exact=True).click()
                                page.get_by_label('Quantity ('+item['unit_type']+')',exact=True).fill('1')
                                page.get_by_label('Batch code',exact=True).fill('CI-OFFLINE-RECEIPT')
                                page.get_by_label('Cost per unit (rupees)',exact=True).fill(str(Decimal(item['cost_price_paise'])/100))
                                before=record()
                                context.set_offline(True)
                                page.get_by_role('button',name='Confirm receipt',exact=True).click()
                                expect(page.get_by_text('Draft saved locally; stock is unchanged until server confirmation.')).to_be_visible()
                                expect(page.get_by_text(re.compile(r'· receive · 1 · pending'))).to_be_visible()
                                assert record()==before, 'Offline draft changed database'
                                context.set_offline(False)
                                expect(page.get_by_text('No local pending operations for this account.')).to_be_visible(timeout=30000)
                                after=record()
                                assert after==(before[0]+1,before[1]+1,before[2]+1), 'Offline operation not committed exactly once'
                                page.get_by_role('button',name='Sync pending operations',exact=True).click()
                                assert record()==after
                                page.reload(wait_until='domcontentloaded')
                                expect(page.get_by_role('heading',name=heading,exact=True)).to_be_visible(timeout=30000)
                                expect(page.get_by_text('No local pending operations for this account.')).to_be_visible()
                                print('Verified real Chromium IndexedDB offline draft, reconnect, single commit and reload.')
                            if role=='delivery_partner':
                                expect(page.get_by_role('heading',name='Assigned deliveries')).to_be_visible()
                            if role=='admin':
                                page.get_by_role('navigation',name='Workspace navigation').get_by_role('button',name='Stores',exact=True).click()
                                expect(page.get_by_role('heading',name='Store verification')).to_be_visible()
                            page.locator('header details summary').click()
                            page.get_by_role('button',name='Sign out',exact=True).click()
                            expect(page.get_by_role('heading',name='Welcome back')).to_be_visible(timeout=30000)
                            assert not failures, failures
                            print('Verified real browser role:',role)
                        except Exception as exc:
                            # Do not log locator inputs, credentials, response bodies or screenshots.
                            role_failures.append(role)
                            print('Browser role failed:',role,type(exc).__name__,flush=True)
                            # Preserve sanitized locator-only diagnostic details for assertion failures.
                            if 'Your store' in str(exc):
                                print('Merchant store selector did not become ready',flush=True)
                        finally:context.close()
                    assert not role_failures, 'Browser role failures: '+', '.join(role_failures)
                finally:browser.close()
        finally:
            for proc in reversed(processes):
                if proc.poll() is None:
                    os.killpg(proc.pid,signal.SIGTERM)
            for proc in reversed(processes):
                try:proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    os.killpg(proc.pid,signal.SIGKILL);proc.wait()
