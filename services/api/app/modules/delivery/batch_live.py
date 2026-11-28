"""Read-only admin batch feasibility; never creates assignments or modifies orders."""
import json
from app.modules.commerce.lifecycle import one,rows,run,order_lock,notify,stores_for_order
from app.modules.commerce.service import CommerceError
from app.core.config import get_settings
from .batch_preview import plan_batch
from .routing import Stop,straight_matrix
from .osrm import road_matrix,RouterUnavailable,Unreachable

def preview(db,payload):
    notice='Read-only two-order preview; all pickups before both drops. No assignment, reservation, fee or cash change. Recheck live conditions before single-order dispatch.'
    ids=[o.order_id for o in payload.orders]
    rider=one(db,"""SELECT r.* FROM public.commerce_riders r JOIN public.users u ON u.id=r.user_id
      WHERE r.user_id=:id AND u.is_active AND u.role='delivery_partner' AND r.available
      AND r.updated_at>=now()-interval '30 minutes'
      AND NOT EXISTS(SELECT 1 FROM public.commerce_deliveries d WHERE d.rider_id=r.user_id
        AND d.status IN ('assigned','accepted','picking_up','picked_up','arrived'))
      AND NOT EXISTS(SELECT 1 FROM public.delivery_assignment_history h WHERE h.rider_id=r.user_id
        AND h.order_id IN (:a,:b) AND h.status IN ('declined','released'))""",id=payload.rider_id,a=ids[0],b=ids[1])
    if not rider:raise CommerceError(409,'Rider not eligible for both orders')
    deliveries=rows(db,"""SELECT d.order_id,d.latitude,d.longitude FROM public.commerce_deliveries d
      JOIN public.commerce_orders o ON o.id=d.order_id JOIN public.commerce_payments p ON p.order_id=o.id
      WHERE d.order_id IN (:a,:b) AND o.status='prepared' AND d.status='awaiting_assignment'
      AND d.rider_id IS NULL AND p.status='pending'""",a=ids[0],b=ids[1])
    if len(deliveries)!=2:raise CommerceError(409,'Both orders must be prepared and awaiting assignment')
    stores=rows(db,"""SELECT DISTINCT s.id,s.latitude,s.longitude FROM public.commerce_order_items i
      JOIN public.stores s ON s.id=i.store_id WHERE i.order_id IN (:a,:b) ORDER BY s.id""",a=ids[0],b=ids[1])
    if not 1<=len(stores)<=6:raise CommerceError(422,'Batch preview supports one to six unique pickup stores')
    by_id={d['order_id']:d for d in deliveries}
    nodes=[Stop(id='rider',lat=rider['latitude'],lon=rider['longitude']),
      *[Stop(id='store:'+str(s['id']),lat=s['latitude'],lon=s['longitude']) for s in stores],
      *[Stop(id='order:'+str(i),lat=by_id[i]['latitude'],lon=by_id[i]['longitude']) for i in ids]]
    try:matrix=road_matrix(get_settings().OSRM_BASE_URL,nodes)
    except Unreachable:return {'status':'infeasible','notice':notice,'basis':'Local road network reports unreachable points'}
    except RouterUnavailable:matrix=straight_matrix(nodes,15)
    result=plan_batch(matrix.durations,matrix.distances,len(stores),[o.verified_load_kg for o in payload.orders],rider['capacity_kg'],[o.max_minutes for o in payload.orders])
    if result['status']=='feasible':
        result['stops']=[{'id':nodes[i].id,'arrival_min':t} for i,t in zip(result.pop('node_order'),result.pop('arrival_minutes'))]
    return {**result,'notice':notice,'basis':matrix.basis,'distance_type':'straight_line' if matrix.basis.startswith('straight-line') else 'road_network'}


def assign_batch(db,payload):
    """Atomically assign the two orders after recomputing live feasibility."""
    evidence={'rider_id':str(payload.rider_id),'orders':sorted([
      {'order_id':str(o.order_id),'verified_load_kg':format(o.verified_load_kg,'.3f'),'max_minutes':o.max_minutes}
      for o in payload.orders],key=lambda o:o['order_id'])}
    orders={};deliveries={}
    for oid in sorted(o.order_id for o in payload.orders):
        orders[oid]=order_lock(db,oid)
    prior=one(db,"SELECT * FROM public.delivery_batches WHERE id=:id",id=payload.batch_id)
    if prior:
        if prior['request_json']!=evidence:raise CommerceError(409,'Batch identifier already used')
        return {'batch_id':str(payload.batch_id),'status':'already_created','replayed':True,'plan':prior['plan']}
    # Both order rows are locked before inspecting delivery rows. A replay
    # never acquires a group lock while waiting for the sibling order.
    for oid in orders:
        deliveries[oid]=one(db,"SELECT * FROM public.commerce_deliveries WHERE order_id=:id FOR UPDATE",id=oid)
    if any(o['status']!='prepared' or not deliveries[oid] or deliveries[oid]['status']!='awaiting_assignment' or deliveries[oid]['batch_id'] is not None for oid,o in orders.items()):
        raise CommerceError(409,'Both orders must be prepared and unassigned')
    rider=one(db,"SELECT user_id FROM public.commerce_riders WHERE user_id=:id FOR UPDATE",id=payload.rider_id)
    if not rider:raise CommerceError(409,'Rider not found')
    plan=preview(db,payload)
    if plan['status']!='feasible':raise CommerceError(409,'Batch is not feasible: '+plan['status'])
    drops=[s['id'][6:] for s in plan['stops'] if s['id'].startswith('order:')]
    if len(drops)!=2 or set(drops)!=set(map(str,orders)):raise CommerceError(409,'Invalid batch route evidence')
    plan['notice']='Assigned batch estimate. Accept both before pickups; settle first delivery before second arrival. No delivery-time guarantee.'
    found=run(db,"""INSERT INTO public.delivery_batches(id,rider_id,first_order_id,second_order_id,request_json,plan)
      VALUES(:id,:rider,:first,:second,CAST(:evidence AS jsonb),CAST(:plan AS jsonb))
      ON CONFLICT(id) DO NOTHING RETURNING id""",id=payload.batch_id,rider=payload.rider_id,
      first=drops[0],second=drops[1],evidence=json.dumps(evidence),plan=json.dumps(plan)).scalar_one_or_none()
    if not found:raise CommerceError(409,'Batch identifier already used')
    for o in payload.orders:
        oid=o.order_id
        own_stores={str(s['id']) for s in stores_for_order(db,oid)}
        own=[]
        for s in plan['stops']:
            ident=s['id']
            if ident=='rider':own.append(s)
            elif ident.startswith('store:') and ident[6:] in own_stores:own.append({**s,'id':ident[6:]})
            elif ident=='order:'+str(oid):own.append({**s,'id':'customer'})
        route={'basis':'Batch arrival estimate: '+plan['basis'],'distance_type':plan['distance_type'],
          'stops':own,'estimated_travel_and_wait_minutes':own[-1]['arrival_min'],
          'batch_id':str(payload.batch_id),'drop_rank':drops.index(str(oid))+1,
          'batch_estimated_minutes':plan['estimated_minutes']}
        run(db,"""UPDATE public.commerce_deliveries SET rider_id=:rider,load_kg=:load,batch_id=:batch,
          route=CAST(:route AS jsonb),status='assigned',updated_at=now() WHERE order_id=:id""",
          rider=payload.rider_id,load=o.verified_load_kg,batch=payload.batch_id,route=json.dumps(route),id=oid)
        run(db,"""INSERT INTO public.delivery_assignment_history(order_id,rider_id,status,route)
          VALUES(:id,:rider,'assigned',CAST(:route AS jsonb))""",id=oid,rider=payload.rider_id,route=json.dumps(route))
        notify(db,payload.rider_id,oid,'rider_assigned')
        notify(db,orders[oid]['customer_id'],oid,'rider_assigned')
    return {'batch_id':str(payload.batch_id),'status':'assigned','replayed':False,'plan':plan}
