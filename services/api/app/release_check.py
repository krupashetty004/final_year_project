"""Credential-free, read-only HTTP acceptance checks for the running local demo."""
import argparse
import json
from urllib.request import build_opener, ProxyHandler, HTTPRedirectHandler, Request
from urllib.error import HTTPError

HEAD = '0016_refund_reconciliation'


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def fetch(url):
    opener = build_opener(ProxyHandler({}), NoRedirect())
    try:
        response = opener.open(Request(url, headers={'Accept': '*/*'}), timeout=5)
    except HTTPError as error:
        response = error
    with response as r:
        body = r.read(262145)
        if len(body) > 262144:
            raise ValueError('Oversized response')
        return r.code, {k.lower(): v for k, v in r.headers.items()}, body


def check(mode, request=fetch):
    if mode not in ('windows', 'docker'):
        raise ValueError('Unknown deployment mode')
    web = 'http://127.0.0.1:' + ('5173' if mode == 'windows' else '3000')
    api = 'http://127.0.0.1:8000' if mode == 'windows' else web
    checks = {}

    def probe(name, url, predicate):
        try:
            checks[name] = bool(predicate(*request(url)))
        except (OSError, ValueError, TypeError, KeyError):
            checks[name] = False

    probe('schema_ready', api+'/ready', lambda s,h,b: s == 200 and json.loads(b) == {'status':'ready','schema_revision':HEAD})
    if mode == 'windows':
        probe('database_health', api+'/health', lambda s,h,b: s == 200 and json.loads(b).get('database_connected') is True)
    probe('web_document', web+'/', lambda s,h,b: s == 200 and 'text/html' in h.get('content-type','') and b'<html' in b.lower())
    probe('protected_live_proxy', web+'/live-api/v1/auth/me', lambda s,h,b: s == 401 and 'application/json' in h.get('content-type','') and 'no-store' in h.get('cache-control','') and h.get('x-content-type-options') == 'nosniff')
    return {'mode':mode,'passed':all(checks.values()),'checks':checks,'scope':'Read-only HTTP smoke; not login, browser, model or production certification.'}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--mode',choices=('windows','docker'),default='windows')
    args=p.parse_args()
    result=check(args.mode)
    print(json.dumps(result,indent=2))
    if not result['passed']:
        raise SystemExit(1)


if __name__=='__main__':main()
