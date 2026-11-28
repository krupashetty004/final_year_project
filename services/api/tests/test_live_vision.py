import pytest
from app.modules.inventory.vision_matching import Feature,fuse,tokens

def feature(**kwargs):
    return Feature(bbox=[0,0,1,1],**kwargs)

def catalogue():
    return [{'id':'a','name':'Rice 1kg','brand':'Brand','aliases':'ಅಕ್ಕಿ','barcode':'123','unit_type':'kg','inventory_id':'i'},
            {'id':'b','name':'Oil 1l','brand':'Brand','aliases':'ಎಣ್ಣೆ','barcode':'456','unit_type':'l','inventory_id':'j'}]

def test_barcode_and_unknown():
    assert fuse(catalogue(),feature(barcodes=['123']),{})['unknown'] is False
    assert fuse(catalogue(),feature(ocr_text='unrelated'),{})['unknown'] is True

def test_duplicate_barcode():
    rows=catalogue();rows[1]['barcode']='123'
    assert fuse(rows,feature(barcodes=['123']),{})['unknown'] is True

def test_vector_validation():
    with pytest.raises(ValueError):feature(embedding=[1]*512,embedding_model='a'*64)
    with pytest.raises(ValueError):Feature(bbox=[0,0,2,1])
    assert feature(embedding=[1]+[0]*511,embedding_model='a'*64).embedding is not None

def test_indic_tokens():
    assert 'ಅಕ್ಕಿ' in tokens('ಅಕ್ಕಿ rice')

def test_tie_requires_review():
    result=fuse(catalogue(),feature(ocr_text='Brand'),{'a':.9,'b':.9})
    assert result['unknown'] and result['requires_merchant_confirmation']
