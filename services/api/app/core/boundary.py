"""Bounded request bodies, response hardening and sanitized operational logs."""
import logging
import time
from uuid import uuid4
import anyio
from starlette.responses import JSONResponse
from .request_headers import HeaderError,inspect_headers

log=logging.getLogger('retail.security')
class SecurityBoundary:
    def __init__(self,app):
        self.app=app
        self.active_bodies=0

    async def __call__(self,scope,receive,send):
        if scope['type']!='http':
            return await self.app(scope,receive,send)
        request_id=uuid4().hex
        started=time.monotonic()
        status=500

        async def protected_send(message):
            nonlocal status
            if message['type']=='http.response.start':
                status=message['status']
                existing=[(k,v) for k,v in message.get('headers',[]) if k.lower() not in
                    (b'cache-control',b'x-request-id',b'x-content-type-options',b'referrer-policy',b'x-frame-options')]
                existing.extend([(b'cache-control',b'private, no-store'),(b'x-request-id',request_id.encode()),
                    (b'x-content-type-options',b'nosniff'),(b'referrer-policy',b'no-referrer'),(b'x-frame-options',b'DENY')])
                message={**message,'headers':existing}
            await send(message)

        async def reject(code,detail):
            await JSONResponse({'detail':detail},status_code=code)(scope,receive,protected_send)

        try:
            try:
                headers,declared=inspect_headers(scope.get('headers',[]))
            except HeaderError as e:
                return await reject(e.status,str(e))
            media=headers.get(b'content-type',b'').split(b';',1)[0].lower()
            max_bytes=8*1024*1024 if media.startswith((b'image/',b'audio/')) or media in (b'application/octet-stream',b'video/webm',b'video/mp4') else 65536
            if declared is not None and declared>max_bytes:return await reject(413,'Request body too large')
            if scope['method'] in ('POST','PUT','PATCH','DELETE'):
                # Event-loop-local capacity guard; not a distributed limit.
                if self.active_bodies>=16:return await reject(429,'Server busy; retry later')
                self.active_bodies+=1
                try:
                    data=bytearray()
                    try:
                        with anyio.fail_after(20):
                            while True:
                                event=await receive()
                                if event['type']=='http.disconnect':return
                                chunk=event.get('body',b'')
                                if len(data)+len(chunk)>max_bytes:return await reject(413,'Request body too large')
                                data.extend(chunk)
                                if not event.get('more_body',False):break
                    except TimeoutError:return await reject(408,'Request body timeout')
                    if declared is not None and len(data)!=declared:return await reject(400,'Request length mismatch')
                    delivered=False
                    async def replay():
                        nonlocal delivered
                        if delivered:return await receive()
                        delivered=True
                        return {'type':'http.request','body':bytes(data),'more_body':False}
                    await self.app(scope,replay,protected_send)
                finally:self.active_bodies-=1
            else:await self.app(scope,receive,protected_send)
        finally:
            # No raw URL/query, IP, headers, body, credentials or exception string.
            route=getattr(scope.get('route'),'path','unmatched')
            log.info('request=%s method=%s route=%s status=%s ms=%s',request_id,scope['method'],route,status,round((time.monotonic()-started)*1000))
