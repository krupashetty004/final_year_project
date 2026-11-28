"""Persistent store-scoped review; identity decisions never mutate stock."""
import base64
import binascii
import hashlib
import json
from uuid import UUID,uuid4
from sqlalchemy import text
from app.modules.commerce.service import CommerceError
from .vision_matching import vector_literal

def run(db,sql,**params):return db.execute(text(sql),params)
def row(db,sql,**params):return run(db,sql,**params).mappings().one_or_none()
def dump(v):return json.dumps(v,ensure_ascii=False,default=str)

def preview_bytes(features):
    try:data=base64.b64decode(features.preview_b64 or '',validate=True)
    except (ValueError,binascii.Error) as e:raise CommerceError(502,'Invalid worker preview') from e
    if not data.startswith(b'\xff\xd8') or not data.endswith(b'\xff\xd9') or len(data)>400000:
        raise CommerceError(502,'Invalid worker JPEG preview')
    return data

def lock_store(db,store_id,user):
    found=row(db,"""SELECT id FROM public.stores WHERE id=:id
      AND (:admin OR owner_id=:actor) FOR UPDATE""",id=store_id,admin=user.role=='admin',actor=user.id)
    if user.role not in ('owner','admin') or not found:raise CommerceError(404,'Store not found')

def persist_scan(db,user,store_id,source,features,result,consent):
    lock_store(db,store_id,user)
    # Bound retained storage; original image is never stored.
    count=run(db,"""SELECT count(*) FROM public.vision_scan_assets a
      JOIN public.inventory_image_uploads u ON u.id=a.upload_id WHERE u.store_id=:store
      AND a.preview IS NOT NULL""",store=store_id).scalar_one()
    if consent and count>=100:raise CommerceError(409,'Retained scan limit reached; remove old previews first')
    upload_id=uuid4();agent_id=uuid4()
    digest=hashlib.sha256(source).hexdigest()
    run(db,"""INSERT INTO public.agent_runs(id,agent_type,store_id,model_name,model_version,status,input_payload,output_payload,completed_at_utc)
      VALUES(:id,'inventory_vision',:store,'configured YOLO + OCR + CLIP','live-v2','completed',
      CAST(:input AS jsonb),CAST(:output AS jsonb),now())""",
      id=agent_id,store=store_id,input=dump({'source_sha256':digest}),output=dump({'regions':len(result['detections']),'truncated':result['truncated']}))
    run(db,"""INSERT INTO public.inventory_image_uploads(id,store_id,uploaded_by_user_id,image_url,storage_path,
      detector_model,status,detected_count,agent_run_id) VALUES(:id,:store,:actor,:url,:path,'configured_yolo',
      :status,:count,:agent)""",id=upload_id,store=store_id,actor=user.id,
      url='private-preview:'+str(upload_id),path='vision-scans/'+str(upload_id),
      status='ready_for_review' if result['detections'] else 'confirmed',count=len(result['detections']),agent=agent_id)
    run(db,"""INSERT INTO public.vision_scan_assets(upload_id,preview,source_sha256,width,height,detector_count,truncated,feedback_consent)
      VALUES(:id,:preview,:digest,:width,:height,:count,:truncated,:consent)""",id=upload_id,
      preview=preview_bytes(features) if consent else None,digest=digest,width=features.width,height=features.height,
      count=features.detector_count,truncated=features.truncated,consent=consent)
    for n,(d,f) in enumerate(zip(result['detections'],features.detections)):
        did=uuid4()
        run(db,"""INSERT INTO public.detected_products(id,upload_id,bbox_x1,bbox_y1,bbox_x2,bbox_y2,
          detection_confidence,ocr_text,top_matches_json,is_unknown)
          VALUES(:id,:upload,:x1,:y1,:x2,:y2,:confidence,:ocr,CAST(:matches AS jsonb),:unknown)""",
          id=did,upload=upload_id,x1=d['bbox'][0],y1=d['bbox'][1],x2=d['bbox'][2],y2=d['bbox'][3],
          confidence=d['detector_confidence'] or 0,ocr=d['ocr_text'],matches=dump(d['candidates']),unknown=d['unknown'])
        run(db,"""INSERT INTO public.vision_region_evidence(detection_id,ordinal,detector_class,barcodes,warnings,embedding_model)
          VALUES(:id,:ordinal,:class,CAST(:barcodes AS jsonb),CAST(:warnings AS jsonb),:model)""",
          id=did,ordinal=n,**{'class':f.detector_class},barcodes=dump(f.barcodes),warnings=dump(f.warnings),model=f.embedding_model)
        d.update(id=str(did),owner_action='pending',selected_product_id=None)
    return {**result,'upload_id':str(upload_id),'preview_retained':consent}

def details(db,store_id,upload_id):
    u=row(db,"""SELECT u.id,u.status,u.created_at_utc,a.width,a.height,a.detector_count,a.truncated,
      a.preview IS NOT NULL AS preview_retained FROM public.inventory_image_uploads u
      JOIN public.vision_scan_assets a ON a.upload_id=u.id WHERE u.store_id=:store AND u.id=:id""",store=store_id,id=upload_id)
    if not u:raise CommerceError(404,'Scan not found')
    rows=run(db,"""SELECT d.*,e.detector_class,e.barcodes,e.warnings FROM public.detected_products d
      JOIN public.vision_region_evidence e ON e.detection_id=d.id WHERE d.upload_id=:id ORDER BY e.ordinal""",id=upload_id).mappings().all()
    return {'upload_id':str(upload_id),'status':u['status'],'width':u['width'],'height':u['height'],
      'detector_count':u['detector_count'],'truncated':u['truncated'],'preview_retained':u['preview_retained'],
      'detections':[{'id':str(d['id']),'bbox':[float(d['bbox_'+k]) for k in ('x1','y1','x2','y2')],
        'detector_confidence':float(d['detection_confidence']),'detector_class':d['detector_class'],'ocr_text':d['ocr_text'],
        'barcodes':d['barcodes'],'warnings':d['warnings'],'candidates':d['top_matches_json'],'unknown':d['is_unknown'],
        'owner_action':d['owner_action'],'selected_product_id':str(d['selected_product_id']) if d['selected_product_id'] else None} for d in rows],
      'notice':'Identity review only. No physical stock quantities were changed.'}

def review(db,user,store_id,upload_id,detection_id,payload):
    lock_store(db,store_id,user)
    u=row(db,"""SELECT u.id FROM public.inventory_image_uploads u JOIN public.vision_scan_assets a ON a.upload_id=u.id
      WHERE u.id=:id AND u.store_id=:store FOR UPDATE OF u""",id=upload_id,store=store_id)
    if not u:raise CommerceError(404,'Scan not found')
    d=row(db,'SELECT * FROM public.detected_products WHERE id=:id AND upload_id=:upload FOR UPDATE',id=detection_id,upload=upload_id)
    if not d:raise CommerceError(404,'Detection not found')
    if d['owner_action']!='pending':
        if d['owner_action']==payload.action and d['selected_product_id']==payload.product_id:
            return {'status':d['owner_action'],'replayed':True}
        raise CommerceError(409,'Already reviewed; existing audit record preserved')
    if payload.product_id:
        inv=row(db,'SELECT id FROM public.store_inventory WHERE store_id=:store AND product_id=:product',store=store_id,product=payload.product_id)
        if not inv:raise CommerceError(422,'Select a product from this store catalogue')
    if payload.action=='confirmed':
        candidates=d['top_matches_json']
        if d['is_unknown'] or not candidates or candidates[0]['product_id']!=str(payload.product_id):
            raise CommerceError(422,'Ambiguous or alternate match requires correction')
    run(db,"""UPDATE public.detected_products SET owner_action=:action,selected_product_id=:product,reviewed_at_utc=now()
      WHERE id=:id""",action=payload.action,product=payload.product_id,id=detection_id)
    decision={'confirmed':'confirmed','corrected':'edited','rejected':'rejected'}[payload.action]
    run(db,"""INSERT INTO public.owner_approvals(store_id,user_id,entity_type,entity_id,decision,original_value_json,final_value_json,notes)
      VALUES(:store,:actor,'detected_product',:id,:decision,CAST(:original AS jsonb),CAST(:final AS jsonb),:notes)""",
      store=store_id,actor=user.id,id=detection_id,decision=decision,
      original=dump({'candidates':d['top_matches_json'],'unknown':d['is_unknown']}),
      final=dump({'product_id':str(payload.product_id) if payload.product_id else None,'action':payload.action}),notes=payload.notes)
    run(db,"""UPDATE public.inventory_image_uploads SET status='confirmed' WHERE id=:id
      AND NOT EXISTS(SELECT 1 FROM public.detected_products WHERE upload_id=:id AND owner_action='pending')""",id=upload_id)
    return {'status':payload.action,'replayed':False}

def register_reference(db,user,store_id,product_id,source,features,provenance):
    lock_store(db,store_id,user)
    if not row(db,'SELECT id FROM public.store_inventory WHERE store_id=:store AND product_id=:product',store=store_id,product=product_id):
        raise CommerceError(404,'Store product not found')
    if len(features.detections)!=1 or features.detections[0].embedding is None:
        raise CommerceError(503,'Compatible local CLIP reference embedding unavailable')
    f=features.detections[0];digest=hashlib.sha256(source).hexdigest()
    existing=row(db,"""SELECT a.reference_id,p.product_id,p.embedding_model FROM public.vision_reference_assets a
      JOIN public.product_images p ON p.id=a.reference_id WHERE a.store_id=:store AND a.source_sha256=:hash""",store=store_id,hash=digest)
    if existing:
        if existing['product_id']==product_id and existing['embedding_model']==f.embedding_model:
            return {'reference_id':str(existing['reference_id']),'replayed':True}
        raise CommerceError(409,'Image already registered under a different product or model; review existing reference')
    if run(db,'SELECT count(*) FROM public.vision_reference_assets WHERE store_id=:store',store=store_id).scalar_one()>=100:
        raise CommerceError(409,'Store reference limit reached')
    rid=uuid4()
    run(db,"""INSERT INTO public.product_images(id,product_id,store_id,image_url,storage_path,is_reference,embedding,embedding_model,ocr_extracted_text)
      VALUES(:id,:product,:store,:url,:path,true,CAST(:vector AS public.vector),:model,:ocr)""",
      id=rid,product=product_id,store=store_id,url='private-reference:'+str(rid),path='vision-references/'+str(rid),
      vector=vector_literal(f.embedding),model=f.embedding_model,ocr=f.ocr_text)
    run(db,"""INSERT INTO public.vision_reference_assets(reference_id,store_id,actor_id,source_sha256,preview,provenance)
      VALUES(:id,:store,:actor,:hash,:preview,:source)""",id=rid,store=store_id,actor=user.id,
      hash=digest,preview=preview_bytes(features),source=provenance)
    return {'reference_id':str(rid),'replayed':False}
