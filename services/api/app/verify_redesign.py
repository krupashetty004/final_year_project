"""Browser acceptance against a separately seeded local database only."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from uuid import uuid4

from dotenv import dotenv_values
from PIL import Image, ImageDraw
from playwright.sync_api import expect, sync_playwright
from sqlalchemy.engine import make_url
from sqlalchemy import create_engine, text

from .demo_seed import ROOT, DEMO_ROLES, import_demo_photos, import_snapshot, prepare, read_snapshot
from .verify_browser import wait_http


def main():
    api_dir=ROOT/'services'/'api'
    out=ROOT/'ml'/'artifacts'/'redesign-qa'
    out.mkdir(parents=True,exist_ok=True)
    url=make_url(dotenv_values(api_dir/'.env.local')['DATABASE_URL'])
    assert url.host in ('127.0.0.1','localhost','::1') and url.database=='retail_connect_dev'
    environment={**os.environ,'DATABASE_URL':url.set(database='retail_connect_seed_test').render_as_string(hide_password=False),
                 'JWT_SECRET':uuid4().hex+uuid4().hex,'RETAIL_API_ENV_FILE':str(api_dir/'.env.local'),
                 'RETAIL_VITE_API_TARGET':'http://127.0.0.1:8001','RETAIL_CATALOGUE_IMAGE_DIR':str(out/'isolated-photos'),
                 'PYTHONDONTWRITEBYTECODE':'1','OSRM_BASE_URL':'','VITE_LIVE_ONLY':'true'}
    test_db=create_engine(environment['DATABASE_URL'],hide_parameters=True)
    credentials=out/'.disposable-credentials'
    if credentials.exists():
        fixture=json.loads(credentials.read_text(encoding='utf-8'))
    else:
        from .core.security import hash_password
        with test_db.connect() as conn:
            assert not conn.scalar(text("SELECT EXISTS (SELECT 1 FROM public.users WHERE email='demo-admin@example.invalid')")), 'Create a fresh disposable seed-test database'
        passwords={role:uuid4().hex for role in DEMO_ROLES}
        snapshot=read_snapshot(ROOT/'database'/'retail_connect.sqlite')
        _,store,shift=prepare(snapshot,{role:hash_password(pw) for role,pw in passwords.items()},True)
        import_snapshot(test_db,snapshot,shift,additive=True)
        fixture={'store':store,'passwords':passwords}
    store=fixture['store']
    os.environ['RETAIL_CATALOGUE_IMAGE_DIR']=environment['RETAIL_CATALOGUE_IMAGE_DIR']
    added=import_demo_photos(test_db,store['id'])
    assert import_demo_photos(test_db,store['id'])==0
    print('Added labelled demo photos:',added,flush=True)
    chrome=Path(os.environ.get('ProgramFiles','C:/Program Files'))/'Google'/'Chrome'/'Application'/'chrome.exe'
    node=shutil.which('node')
    assert node and chrome.is_file()
    processes=[]
    with (out/'browser-runtime.log').open('wb') as log:
        try:
            vite=str(ROOT/'node_modules/vite/bin/vite.js')
            build=out/'browser-build'
            subprocess.run([node,vite,'build','--outDir',str(build)],cwd=ROOT,env=environment,stdout=log,stderr=log,check=True)
            processes.append(subprocess.Popen([sys.executable,'-m','uvicorn','app.main:app','--host','127.0.0.1','--port','8001'],cwd=api_dir,env=environment,stdout=log,stderr=log))
            processes.append(subprocess.Popen([node,vite,'preview','--outDir',str(build),'--host','127.0.0.1','--port','5174','--strictPort'],cwd=ROOT,env=environment,stdout=log,stderr=log))
            wait_http('http://127.0.0.1:8001/ready',processes[0])
            wait_http('http://127.0.0.1:5174/',processes[1])
            capture(chrome,out,fixture,store)
        finally:
            for process in reversed(processes):
                process.terminate()
                process.wait(timeout=15)


def capture(chrome,out,fixture,store):
    labels={'customer':'Customer','owner':'Merchant','delivery_partner':'Delivery agent','admin':'Administrator'}
    viewports={'desktop':(1440,900),'laptop':(1280,800),'tablet':(768,1024),'mobile':(390,844)}
    browser_url='http://127.0.0.1:5174'
    tag=uuid4().hex[:8]
    failures=[]
    with sync_playwright() as p:
        browser=p.chromium.launch(executable_path=str(chrome))
        pages={}
        for role,label in labels.items():
            ctx=browser.new_context(viewport={'width':1440,'height':900},
                geolocation={'latitude':store['latitude'],'longitude':store['longitude']},permissions=['geolocation'])
            page=ctx.new_page()
            pages[role]=page
            page.on('pageerror',lambda error:failures.append(str(error)))
            page.on('response',lambda response:failures.append(f'{response.status} {response.url.split("?")[0]}') if '/live-api/' in response.url and response.status>=500 else None)
            page.on('dialog',lambda dialog:dialog.accept())
            page.goto(browser_url,wait_until='domcontentloaded')
            expect(page.get_by_role('heading',name='Welcome back')).to_be_visible(timeout=30000)
            if role=='customer':
                screen(page,out,'login',viewports)
                page.get_by_role('tab',name='Create account').click()
                screen(page,out,'signup',viewports)
                page.get_by_role('tab',name='Sign in').click()
            page.get_by_role('button',name=label,exact=True).click()
            page.get_by_label('Email',exact=True).fill('demo-'+role+'@example.invalid')
            page.get_by_label('Password',exact=True).fill(fixture['passwords'][role])
            page.get_by_role('button',name='Sign in',exact=True).click()
            expect(page.get_by_role('navigation',name='Workspace navigation')).to_be_visible(timeout=30000)
        customer,merchant,rider,admin=(pages[r] for r in labels)
        screen(customer,out,'customer-home',viewports)
        screen(merchant,out,'merchant-overview',viewports)
        screen(rider,out,'rider-home',viewports)
        screen(admin,out,'admin-overview',viewports)
        tokens={role:page.evaluate("sessionStorage.getItem('rc_live_token')") for role,page in pages.items()}
        api=p.request.new_context(base_url='http://127.0.0.1:8001/api/v1/')

        def call(method,path,role=None,data=None,status=200):
            options={}
            if role:options['headers']={'Authorization':'Bearer '+tokens[role]}
            if data is not None:options['data']=data
            response=api.fetch(path,method=method,**options)
            assert response.status==status,(path,response.status,response.text()[:250])
            return response.json()

        signup_password=uuid4().hex
        for role in ('owner','delivery_partner','admin'):
            application=call('POST','./auth/apply',data={'email':f'{role}-{tag}@example.invalid',
                'password':signup_password,'full_name':'Demo '+labels[role],'role':role},status=202)
            assert application['status']=='pending'
        call('POST','./auth/login',data={'email':f'admin-{tag}@example.invalid','password':signup_password},status=403)
        call('POST','./auth/register',data={'email':f'customer-{tag}@example.invalid',
            'password':signup_password,'full_name':'Demo Customer'},status=201)
        call('GET','./portal/admin/access-requests','owner',status=403)
        nav(admin,'Approvals')
        admin.get_by_role('button',name='Refresh access requests').click()
        expect(admin.get_by_text(f'owner-{tag}@example.invalid')).to_be_visible(timeout=15000)
        screen(admin,out,'admin-approvals',viewports)
        owner_row=admin.get_by_text(f'owner-{tag}@example.invalid').locator('xpath=../..')
        owner_row.get_by_role('button',name='Approve account').click()
        expect(admin.get_by_text('Account approved and activated.',exact=True)).to_be_visible()
        call('POST','./auth/login',data={'email':f'owner-{tag}@example.invalid','password':signup_password})
        admin.get_by_text(f'delivery_partner-{tag}@example.invalid').locator('xpath=../..').get_by_role('button',name='Decline request').click()
        expect(admin.get_by_text('Access request declined; account remains inactive.',exact=True)).to_be_visible()

        nav(merchant,'Products')
        screen(merchant,out,'merchant-products',viewports)
        merchant.get_by_role('button',name='Add product',exact=True).click()
        merchant.get_by_role('button',name='Create new product').click()
        screen(merchant,out,'merchant-add-product',viewports)
        for label,value in [('Product name','Demo Toor Dal '+tag),('Brand','Demo Kirana'),('Package size','500'),
                            ('Cost (₹)','50'),('Selling price (₹)','68'),('MRP (₹)','80'),('Quantity (optional)','12'),('Batch','QA opening stock')]:
            merchant.get_by_label(label,exact=True).fill(value)
        merchant.get_by_label('Package unit',exact=True).select_option('g')
        merchant.get_by_label('Category',exact=True).select_option('Pulses and dals')
        merchant.get_by_role('button',name='Save product').click()
        expect(merchant.get_by_text('Listing created with initial stock',exact=True)).to_be_visible(timeout=15000)
        # This original image depicts the disposable test listing's dry, yellow lentil sample.
        fixture_image=out/'photo-upload-fixture.png'
        pic=Image.new('RGB',(300,220),'#f7eedb')
        pen=ImageDraw.Draw(pic)
        for index in range(135):
            x,y=40+(index*67)%215,34+(index*37)%149
            pen.ellipse((x,y,x+13,y+9),fill='#d4a53b')
        pic.save(fixture_image)
        fields=merchant.locator('input[type=file]')
        expect(fields.first).to_be_attached()
        fields.first.set_input_files(str(fixture_image))
        screen(merchant,out,'merchant-photo',viewports)
        merchant.get_by_role('button',name='Save photo').click()
        expect(merchant.get_by_role('button',name='Remove photo')).to_be_visible(timeout=15000)
        own=call('GET','./portal/merchant/stores/'+store['id']+'/inventory?q='+tag,'owner')[0]
        assert own['image_path'] and own['available_qty'] in ('12.000',12)
        call('PATCH','./portal/merchant/inventory/'+own['id']+'/availability','customer',
             {'is_listed':False,'expected_version':own['version']},404)
        inventory_path='./portal/merchant/inventory/'+own['id']
        call('PATCH',inventory_path+'/price','owner',{'selling_price_paise':9500,'expected_version':own['version']},422)
        changed=call('PATCH',inventory_path+'/price','owner',{'selling_price_paise':6900,'expected_version':own['version']})
        assert changed['selling_price_paise']==6900
        assert (out/'isolated-photos'/(own['image_path'].split('/')[-1]+'.webp')).is_file()
        deactivate=call('PATCH',inventory_path+'/availability','owner',{'is_listed':False,'expected_version':changed['version']})
        assert api.get('.'+own['image_path']).status==404
        call('PATCH',inventory_path+'/availability','owner',{'is_listed':True,'expected_version':deactivate['version']})
        assert api.get('.'+own['image_path']).status==200
        nav(merchant,'Orders')
        screen(merchant,out,'merchant-orders',viewports)

        customer.get_by_text('Set delivery location',exact=True).click()
        customer.get_by_label('Latitude',exact=True).fill(str(store['latitude']))
        customer.get_by_label('Longitude',exact=True).fill(str(store['longitude']))
        customer.get_by_role('button',name='Show nearby groceries').click()
        search=customer.get_by_label('Search groceries',exact=True)
        search.fill('biriyani')
        expect(customer.get_by_text('Showing results for biryani',exact=True)).to_be_visible(timeout=15000)
        expect(customer.get_by_role('button',name='Add ingredients to basket').first).to_be_visible()
        screen(customer,out,'customer-search',viewports)
        search.fill(tag)
        expect(customer.get_by_role('button',name='Add to basket',exact=True).first).to_be_visible(timeout=15000)
        expect(customer.get_by_role('img',name='Demo Toor Dal '+tag).first).to_be_visible()
        customer.get_by_role('button',name='Demo Toor Dal '+tag,exact=False).first.click()
        expect(customer.get_by_role('dialog')).to_be_visible()
        screen(customer,out,'customer-product',viewports)
        customer.get_by_role('dialog').get_by_role('button',name='Add to basket').click()
        customer.get_by_role('button',name='Open basket').click()
        screen(customer,out,'customer-cart',viewports)
        customer.get_by_role('button',name='Review basket and availability').click()
        expect(customer.get_by_role('button',name='Continue to delivery')).to_be_visible(timeout=15000)
        customer.get_by_role('button',name='Continue to delivery').click()
        expect(customer.get_by_role('button',name='Calculate delivery fee')).to_be_visible(timeout=15000)
        customer.get_by_label('Delivery address',exact=True).fill('Synthetic QA address, Bengaluru')
        customer.get_by_role('button',name='Calculate delivery fee').click()
        expect(customer.get_by_role('button',name='Confirm order · Cash on delivery')).to_be_enabled(timeout=15000)
        screen(customer,out,'customer-checkout',viewports)
        customer.get_by_role('button',name='Confirm order · Cash on delivery').click()
        expect(customer.get_by_text('Delivery confirmed. Track the order in order history.',exact=True)).to_be_visible()
        order=call('GET','./commerce/orders','customer')[0]
        order_id=order['order_id']
        call('POST',f'./commerce/orders/{order_id}/stores/{store["id"]}/prepare','owner')
        call('PUT','./commerce/rider/profile','delivery_partner',{'latitude':store['latitude'],
             'longitude':store['longitude'],'capacity_kg':'10','available':True})
        call('POST',f'./commerce/orders/{order_id}/assign-rider','admin',{'verified_load_kg':'1'})
        rider.get_by_role('button',name='Refresh assignments').click()
        expect(rider.get_by_role('button',name='Accept delivery')).to_be_visible(timeout=15000)
        screen(rider,out,'rider-assignment',viewports)
        rider.get_by_role('button',name='Accept delivery').click()
        expect(rider.get_by_role('button',name='Confirm pickup')).to_be_visible()
        screen(rider,out,'rider-pickup',viewports)
        rider.get_by_role('button',name='Confirm pickup').click()
        expect(rider.get_by_label('Cash actually collected (rupees)')).to_be_visible(timeout=15000)
        rider.get_by_label('Cash actually collected (rupees)').fill(str(order['payable_paise']/100))
        rider.get_by_role('button',name='Report arrival and cash').click()
        expect(rider.get_by_text('Waiting for customer receipt confirmation.',exact=True)).to_be_visible()
        nav(customer,'Orders')
        with customer.expect_response(lambda response:f'/orders/{order_id}/confirm-receipt' in response.url) as receipt:
            customer.get_by_role('button',name='Confirm receipt and cash payment').click()
        assert receipt.value.ok
        assert any(o['order_id']==order_id and o['status']=='delivered' for o in call('GET','./commerce/orders','customer'))
        nav(customer,'Smart Shopping')
        customer.get_by_label('Describe what you need').fill('1 kg rice within ₹500')
        with customer.expect_response(lambda response:'/shopping/proposal' in response.url) as smart:
            customer.get_by_role('button',name='Review basket and availability').click()
        assert smart.value.ok and any(step.startswith('language:') for step in smart.value.json()['trace'])
        screen(customer,out,'customer-smart-shopping',viewports)
        customer.context.set_offline(True)
        nav(customer,'Shop')
        expect(customer.get_by_text('Cached product names only',exact=False)).to_be_visible()
        customer.context.set_offline(False)
        assert not failures,failures
        print('Four real role logins; approval and rejection; stock receipt and photo; search, cart, COD and delivery verified.')


def nav(page,name):
    page.get_by_role('navigation',name='Workspace navigation').get_by_role('button',name=name,exact=True).click()


def screen(page,out,name,viewports):
    for viewport,(width,height) in viewports.items():
        page.set_viewport_size({'width':width,'height':height})
        assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth"),(name,viewport)
        page.screenshot(path=str(out/f'{name}-{viewport}.png'),animations='disabled')
    page.set_viewport_size({'width':1440,'height':900})


if __name__=='__main__':
    main()
