import pytest
from app.modules.inventory.field_metrics import evaluate_regions,iou


def image(**overrides):
    return dict(image_id='a',image_sha256='a'*64,capture_session='s',permission_id='fixture',source_kind='synthetic_fixture',split='test',truth=[{'bbox':[0,0,.5,.5],'sku':'rice'},{'bbox':[.5,.5,1,1],'sku':None}],predictions=[{'bbox':[0,0,.5,.5],'ranked_skus':['oil','rice'],'unknown':False,'confidence':.9},{'bbox':[.5,.5,1,1],'ranked_skus':[],'unknown':True,'confidence':.8}],**{}) | overrides


def test_identity_and_unknown():
    r=evaluate_regions([image()]);assert r['detection_precision']==r['detection_recall']==1
    assert r['sku_top1_end_to_end']==0 and r['sku_top5_retrieval_end_to_end']==1
    assert r['unknown_recall_end_to_end']==1 and r['visible_count_mae']==0


def test_duplicate_detection_not_double_counted():
    a=image();a['predictions'].append(a['predictions'][0].copy());r=evaluate_regions([a]);assert r['matched']==2 and r['detection_precision']==2/3 and r['visible_count_mae']==1


def test_missing_and_empty():
    r=evaluate_regions([image(predictions=[])]);assert r['detection_precision'] is None and r['detection_recall']==0 and r['sku_top5_retrieval_end_to_end']==0
    r=evaluate_regions([image(truth=[],predictions=[])]);assert r['detection_recall'] is None and r['sku_top1_end_to_end'] is None


def test_overlap():
    assert iou([0,0,.5,.5],[0,0,1,1])==.25
    assert iou([0,0,.5,.5],[.5,.5,1,1])==0

@pytest.mark.parametrize('overrides',[{'permission_id':''},{'image_sha256':'bad'},{'split':'other'},{'source_kind':'unknown'},{'predictions':[{'bbox':[0,0,.5,.5],'confidence':.5,'ranked_skus':[],'unknown':False}]},{'truth':[{'bbox':[0,0,0,.5],'sku':'rice'}]}])
def test_bad_records(overrides):
    with pytest.raises(ValueError):evaluate_regions([image(**overrides)])


def test_leakage():
    with pytest.raises(ValueError):evaluate_regions([image(),image(image_id='b',image_sha256='b'*64,split='reference')])
    with pytest.raises(ValueError):evaluate_regions([image(),image(image_id='b',capture_session='t')])
    with pytest.raises(ValueError):evaluate_regions([image(split='reference')])
