"""Evaluate independently labelled regions; fixed IoU operating point, not mAP."""
from collections import Counter
from math import isfinite


def box(value):
    if not isinstance(value, list) or len(value) != 4:
        raise ValueError('Expected normalized xyxy box')
    if any(type(v) not in (int, float) or not isfinite(v) or not 0 <= v <= 1 for v in value):
        raise ValueError('Invalid box coordinates')
    if value[0] >= value[2] or value[1] >= value[3]:
        raise ValueError('Degenerate box')
    return value


def iou(a, b):
    a,b=box(a),box(b)
    overlap=max(0,min(a[2],b[2])-max(a[0],b[0]))*max(0,min(a[3],b[3])-max(a[1],b[1]))
    return overlap/((a[2]-a[0])*(a[3]-a[1])+(b[2]-b[0])*(b[3]-b[1])-overlap)


def ratio(a,b):
    return a/b if b else None


def evaluate_regions(images, threshold=.5):
    if not 0 < threshold <= 1 or not images:
        raise ValueError('Test images and positive IoU threshold required')
    c=Counter(); seen=set(); hashes=set(); sessions={}
    for image in images:
        for key in ('image_id','image_sha256','capture_session','permission_id','source_kind','split'):
            if not isinstance(image.get(key),str) or not image[key].strip():
                raise ValueError('Missing provenance')
        digest=image['image_sha256'].lower()
        if len(digest)!=64 or any(x not in '0123456789abcdef' for x in digest):
            raise ValueError('Invalid image hash')
        if image['image_id'] in seen or digest in hashes:
            raise ValueError('Duplicate image')
        seen.add(image['image_id']); hashes.add(digest)
        session=image['capture_session']; split=image['split']
        if split not in ('reference','train','validation','test') or sessions.setdefault(session,split)!=split:
            raise ValueError('Capture-session leakage or invalid split')
        if split!='test':continue
        if image['source_kind'] not in ('consented_field','licensed_public','synthetic_fixture'):
            raise ValueError('Unknown source kind')
        truth=image['truth']; pred=image['predictions']
        for region in truth:
            box(region['bbox'])
            if region['sku'] is not None and (not isinstance(region['sku'],str) or not region['sku']):
                raise ValueError('Invalid SKU label')
        for region in pred:
            box(region['bbox'])
            score=region['confidence']; ranked=region['ranked_skus']
            if type(score) not in (int,float) or not isfinite(score) or not 0<=score<=1 or type(region['unknown']) is not bool:
                raise ValueError('Invalid prediction')
            if not isinstance(ranked,list) or len(ranked)>5 or any(not isinstance(k,str) or not k for k in ranked) or len(set(ranked))!=len(ranked):
                raise ValueError('Invalid ranking')
            if not region['unknown'] and not ranked:raise ValueError('Accepted prediction needs SKU')
        remaining=set(range(len(truth))); c['images']+=1;c['truth']+=len(truth);c['predicted']+=len(pred)
        c['count_absolute_error']+=abs(len(pred)-len(truth))
        c['known_truth']+=sum(r['sku'] is not None for r in truth)
        c['unknown_truth']+=sum(r['sku'] is None for r in truth)
        for j in sorted(range(len(pred)),key=lambda j:(-pred[j]['confidence'],j)):
            p=pred[j]; candidates=[(iou(p['bbox'],truth[i]['bbox']),-i,i) for i in remaining]
            if not candidates or max(candidates)[0]<threshold:continue
            _,_,i=max(candidates);remaining.remove(i);c['matched']+=1
            label=truth[i]['sku'];rank=p['ranked_skus']
            if label is None:c['unknown_correct']+=int(p['unknown'])
            else:
                c['known_matched']+=1;c['top1_correct']+=int(not p['unknown'] and rank[0]==label)
                c['top5_retrieved']+=int(label in rank)
        c['missed']+=len(remaining)
    if not c['images']:raise ValueError('No test images')
    return {**dict(c),'iou_threshold':threshold,'detection_precision':ratio(c['matched'],c['predicted']),
        'detection_recall':ratio(c['matched'],c['truth']),'sku_top1_end_to_end':ratio(c['top1_correct'],c['known_truth']),
        'sku_top5_retrieval_end_to_end':ratio(c['top5_retrieved'],c['known_truth']),
        'unknown_recall_end_to_end':ratio(c['unknown_correct'],c['unknown_truth']),
        'visible_count_mae':ratio(c['count_absolute_error'],c['images']),
        'scope':'Fixed IoU confidence-ordered one-to-one region matching; not detector mAP or independent accuracy unless input provenance establishes it.'}
