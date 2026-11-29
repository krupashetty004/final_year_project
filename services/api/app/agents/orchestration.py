"""Versioned proposal approval; all writes use existing transactional checkout.

Store resolved structured inputs only, not the user's raw prompt or LLM rewrite.
Approval conflicts roll back partial reservations before bounded replanning.
"""
import json
from datetime import datetime,timezone
from time import monotonic
from uuid import uuid4
from sqlalchemy import text
from app.modules.commerce.contracts import CheckoutRequest
from app.modules.commerce.service import CommerceError,checkout,expire_stale
from .live_coordinator import LiveRequest,propose_live

def run(db,sql,**params):return db.execute(text(sql),params)
def dump(value):return json.dumps(value,default=str,ensure_ascii=False)
def events(db,sid,revision,calls):
    for c in calls[:20]:
        run(db,"""INSERT INTO public.shopping_agent_tool_calls(session_id,revision,tool_name,outcome,duration_ms)
          VALUES(:id,:revision,:tool,:outcome,:ms)""",id=sid,revision=revision,tool=c['tool_name'],outcome=c['outcome'],ms=c['duration_ms'])

def prune(db,customer_id):
    run(db,"""UPDATE public.shopping_agent_sessions SET request_snapshot=NULL,proposal_snapshot=NULL,
      status=CASE WHEN status IN ('customer_approval_required','unavailable','clarification') THEN 'expired' ELSE status END,
      updated_at=now() WHERE customer_id=:customer AND expires_at<=now()
      AND (request_snapshot IS NOT NULL OR proposal_snapshot IS NOT NULL)""",customer=customer_id)

def snapshots(request,result):
    if not result.get('requested'):return None,None
    # Only exact selected SKUs can be replanned, never the original free-text prompt.
    if result['status'] not in ('customer_approval_required','unavailable'):return None,None
    resolved=LiveRequest(items=result['requested'],latitude=request.latitude,longitude=request.longitude,
      strategy=request.strategy,store_id=request.store_id,budget_paise=result.get('budget_paise'))
    saved={k:result[k] for k in ('status','trace','basket','delivery','checkout_items','message','tool_calls') if k in result}
    return resolved.model_dump(mode='json'),saved

def propose(db,customer_id,request):
    prune(db,customer_id)
    sid=uuid4()
    result=propose_live(db,customer_id,request)
    req,saved=snapshots(request,result)
    run(db,"""INSERT INTO public.shopping_agent_sessions(id,customer_id,status,request_snapshot,proposal_snapshot)
      VALUES(:id,:customer,:status,CAST(:request AS jsonb),CAST(:proposal AS jsonb))""",
      id=sid,customer=customer_id,status=result['status'],request=dump(req) if req else None,
      proposal=dump(saved) if saved else None)
    events(db,sid,1,result.get('tool_calls',[]))
    return {**result,'session_id':str(sid),'revision':1}

def locked(db,customer_id,sid):
    row=run(db,"""SELECT * FROM public.shopping_agent_sessions WHERE id=:id AND customer_id=:customer FOR UPDATE""",
      id=sid,customer=customer_id).mappings().one_or_none()
    if not row:raise CommerceError(404,'Shopping session not found')
    return row

def validate_revision(row,revision):
    if row['revision']!=revision:raise CommerceError(409,'Proposal changed; reload and review the latest revision')
    if row['expires_at']<=datetime.now(timezone.utc):raise CommerceError(409,'Proposal expired; generate a new basket')

def refresh(db,row,reason):
    if row['revision']>=3 or not row['request_snapshot']:
        run(db,"UPDATE public.shopping_agent_sessions SET status='unavailable',request_snapshot=NULL,proposal_snapshot=NULL,updated_at=now() WHERE id=:id",id=row['id'])
        return {'status':'unavailable','session_id':str(row['id']),'revision':row['revision'],
            'message':'Replanning limit reached or no exact products selected. Generate a new basket.'}
    result=propose_live(db,row['customer_id'],LiveRequest.model_validate(row['request_snapshot']))
    version=row['revision']+1
    _,saved=snapshots(LiveRequest.model_validate(row['request_snapshot']),result)
    result['message']='Basket refreshed: '+reason+'. Review the new proposal before approving.'
    if saved:saved['message']=result['message']
    run(db,"""UPDATE public.shopping_agent_sessions SET revision=:revision,status=:status,
      proposal_snapshot=CAST(:proposal AS jsonb),updated_at=now() WHERE id=:id""",id=row['id'],
      revision=version,status=result['status'],proposal=dump(saved) if saved else None)
    events(db,row['id'],version,result.get('tool_calls',[]))
    return {**result,'session_id':str(row['id']),'revision':version,'replanned':True}

def approve(db,customer_id,sid,revision):
    row=locked(db,customer_id,sid)
    if row['status']=='reserved':
        order=run(db,"SELECT id,status FROM public.commerce_orders WHERE id=:id AND customer_id=:customer",
          id=row['order_id'],customer=customer_id).mappings().one()
        return {'status':'reserved','order_id':str(order['id']),'order_status':order['status'],'replayed':True}
    validate_revision(row,revision)
    if row['status']!='customer_approval_required' or not row['proposal_snapshot']:
        raise CommerceError(409,'No approvable basket')
    plan=row['proposal_snapshot']
    request=CheckoutRequest(idempotency_key='agent:'+str(sid)+':'+str(revision),items=plan['checkout_items'])
    started=monotonic()
    # Savepoint ensures partial checkout writes are rolled back before any read-only replan.
    # Expiry releases must survive a conflicting checkout savepoint; otherwise
    # the subsequent replan would still see the customer's expired holds.
    expire_stale(db,customer_id=customer_id)
    try:
        with db.begin_nested():
            result=checkout(db,customer_id,request)
            budget=(row['request_snapshot'] or {}).get('budget_paise')
            if budget is not None:
                if result['merchandise_total_paise']>budget:raise CommerceError(409,'Basket exceeds approved budget')
                run(db,'UPDATE public.commerce_orders SET approved_budget_paise=:budget WHERE id=:id',budget=budget,id=result['order_id'])
    except CommerceError as e:
        if e.code!=409:raise
        events(db,sid,revision,[{'tool_name':'checkout_revalidate','outcome':'conflict','duration_ms':round((monotonic()-started)*1000)}])
        if row['revision']>=3:
            run(db,"UPDATE public.shopping_agent_sessions SET status='unavailable',proposal_snapshot=NULL,updated_at=now() WHERE id=:id",id=sid)
        return refresh(db,row,'stock or price changed')
    events(db,sid,revision,[{'tool_name':'checkout_revalidate','outcome':'reserved','duration_ms':round((monotonic()-started)*1000)}])
    run(db,"""UPDATE public.shopping_agent_sessions SET status='reserved',order_id=:order,
      request_snapshot=NULL,proposal_snapshot=NULL,updated_at=now() WHERE id=:id""",id=sid,order=result['order_id'])
    return {**result,'session_id':str(sid),'revision':revision}

def replan(db,customer_id,sid,revision):
    row=locked(db,customer_id,sid);validate_revision(row,revision)
    if row['status'] not in ('customer_approval_required','unavailable'):
        raise CommerceError(409,'Session is not eligible for replanning')
    return refresh(db,row,'customer requested fresh availability')

def history(db,customer_id):
    return [dict(r) for r in run(db,"""SELECT id,revision,status,order_id,created_at,expires_at
      FROM public.shopping_agent_sessions WHERE customer_id=:customer ORDER BY created_at DESC LIMIT 50""",
      customer=customer_id).mappings().all()]

def inspect(db,customer_id,sid):
    row=locked(db,customer_id,sid)
    calls=run(db,"""SELECT revision,tool_name,outcome,duration_ms,created_at FROM public.shopping_agent_tool_calls
      WHERE session_id=:id ORDER BY id LIMIT 100""",id=sid).mappings().all()
    expired=row['expires_at']<=datetime.now(timezone.utc)
    return {'session_id':str(sid),'revision':row['revision'],'status':row['status'],'expired':expired,
      'proposal':None if expired else row['proposal_snapshot'],'tool_calls':[dict(c) for c in calls]}
