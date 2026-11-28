import pytest
from app.modules.inventory.pack_evidence import explicit_pack,pack_conflict,guarded_score
from app.modules.inventory.review_metrics import summarize_reviews
from app.modules.language.list_order import normalize_product_first

@pytest.mark.parametrize('a,b,conflict',[
    ('rice 500 g','Rice 1kg',True),('1 kg rice','Rice 1000 g',False),
    ('Oil 500ml','Oil 1 L',True),('oil 1l','Oil 1000 ml',False),
    ('2 x 500g','Rice 1kg',False),('1/2 kg','Rice 1kg',False),
    ('Rice','Rice 1kg',False),('Rice 1kg','Rice 1l',False),
    ('1,000 g','Rice 1kg',False),('500g 1kg','Rice 1kg',False),
])
def test_pack_evidence(a,b,conflict):
    assert pack_conflict(a,b)==conflict
    assert guarded_score(1.,True,a,b)==(.49,True) if conflict else guarded_score(1.,True,a,b)==(1.,False)

@pytest.mark.parametrize('value,expected',[
    ('rice 2 kg\noil 1 l','2 kg rice\n1 l oil'),('rice 0.5 kg; oil 1 l','0.5 kg rice;1 l oil'),
    ('ಅಕ್ಕಿ 2 kg','2 kg ಅಕ್ಕಿ'),('rice -2 kg','rice -2 kg'),('rice 1/2 kg','rice 1/2 kg'),
    ('rice 1,000 g','rice 1,000 g'),('rice 2 kg and oil','rice 2 kg and oil'),
    ('2 kg rice','2 kg rice'),('oil .5 l','oil .5 l'),
])
def test_product_first(value,expected):
    assert normalize_product_first(value,r'(?:rice|oil|ಅಕ್ಕಿ)',r'\d+(?:\.\d+)?',r'(?:kg|g|l)')==expected


def test_review_metrics_and_consent():
    a={'owner_action':'confirmed','is_unknown':False,'selected_product_id':'a','top_matches_json':[{'product_id':'a'}],'image_eligible':True}
    b={**a,'owner_action':'corrected','is_unknown':True,'selected_product_id':'b','top_matches_json':[{'product_id':'a'},{'product_id':'b'}]}
    c={**a,'owner_action':'rejected','selected_product_id':None,'image_eligible':False}
    d={**a,'owner_action':'pending','selected_product_id':None}
    r=summarize_reviews([a,b,c,d])
    assert r['regions']==4 and r['reviewed']==3 and r['identity_labels']==2
    assert r['top1_review_agreement']==.5 and r['top5_review_agreement']==1
    assert r['consented_feedback_regions']==1 and r['abstained']==1


def test_empty_review_metrics():
    r=summarize_reviews([])
    assert r['top1_review_agreement'] is None and r['top5_review_agreement'] is None
    assert r['regions']==0
