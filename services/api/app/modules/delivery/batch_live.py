"""Read-only admin batch feasibility; never creates assignments or modifies orders."""
from app.modules.commerce.lifecycle import one,rows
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
