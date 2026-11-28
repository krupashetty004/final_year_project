import json
import pytest
from app.release_check import check, HEAD


def fixture(url):
    if url.endswith('/ready'):
        return 200,{},json.dumps({'status':'ready','schema_revision':HEAD}).encode()
    if url.endswith('/health'):
        return 200,{},b'{"database_connected":true}'
    if url.endswith('/auth/me'):
        return 401,{'content-type':'application/json','cache-control':'private, no-store','x-content-type-options':'nosniff'},b'{}'
    return 200,{'content-type':'text/html'},b'<!DOCTYPE html><html></html>'


@pytest.mark.parametrize('mode',['windows','docker'])
def test_ready(mode):
    urls=[]
    def request(url):
        urls.append(url)
        return fixture(url)
    r=check(mode,request)
    assert r['passed'] and all(r['checks'].values())
    assert all(u.startswith('http://127.0.0.1:') for u in urls)
    assert len(urls)==(4 if mode=='windows' else 3)


@pytest.mark.parametrize('suffix,response,failed',[
    ('/ready',(200,{},b'{"status":"ready","schema_revision":"old"}'),'schema_ready'),
    ('/health',(200,{},b'{"database_connected":false}'),'database_health'),
    ('/ready',(503,{},b'{}'),'schema_ready'),
    ('/auth/me',(200,{'content-type':'text/html'},b'<html>'),'protected_live_proxy'),
    ('/auth/me',(401,{'content-type':'application/json'},b'{}'),'protected_live_proxy'),
    ('/',(302,{},b''),'web_document'),
    ('/ready',(200,{},b'bad json'),'schema_ready'),
])
def test_fail_closed(suffix,response,failed):
    r=check('windows',lambda url: response if url.endswith(suffix) else fixture(url))
    assert not r['passed'] and not r['checks'][failed]


def test_unreachable():
    def unavailable(url):raise OSError('private details')
    r=check('windows',unavailable)
    assert not r['passed'] and not any(r['checks'].values())
    assert 'private details' not in str(r)


def test_mode():
    with pytest.raises(ValueError):check('remote',fixture)
