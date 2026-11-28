from collections import Counter
import hashlib
import pytest
from app.modules.language.field_manifest import validate_manifest,component_counts


def row(path='one.wav',**overrides):
    return dict(audio=path,language='en',transcript='two kg rice',source='fixture',license_or_consent='fixture',speaker_id='s',split='test') | overrides


def test_valid(tmp_path):
    p=tmp_path/'one.wav';p.write_bytes(b'one');r=row(audio_sha256=hashlib.sha256(b'one').hexdigest())
    assert validate_manifest([r],tmp_path,10)==[(r,p)]

@pytest.mark.parametrize('overrides',[{'license_or_consent':''},{'split':'invalid'},{'language':'xx'},{'audio_sha256':'bad'},{'audio':'../one.wav'},{'audio':'missing.wav'}])
def test_invalid(tmp_path,overrides):
    (tmp_path/'one.wav').write_bytes(b'one')
    with pytest.raises(ValueError):validate_manifest([row(**overrides)],tmp_path,10)


def test_speaker_leakage(tmp_path):
    (tmp_path/'one.wav').write_bytes(b'one');(tmp_path/'two.wav').write_bytes(b'two')
    with pytest.raises(ValueError):validate_manifest([row(),row('two.wav',split='train')],tmp_path,10)


def test_duplicate_bytes_and_size(tmp_path):
    (tmp_path/'one.wav').write_bytes(b'one');(tmp_path/'two.wav').write_bytes(b'one')
    with pytest.raises(ValueError):validate_manifest([row(),row('two.wav',speaker_id='t')],tmp_path,10)
    with pytest.raises(ValueError):validate_manifest([row()],tmp_path,2)


def test_components():
    expected=Counter({('rice','2','kg'):1,('oil','1','l'):1})
    predicted=Counter({('rice','2','g'):1,('oil','3','l'):1,('milk','1','l'):1})
    assert component_counts(expected,predicted)=={'product_tp':2,'quantity_correct':1,'unit_correct':1,'expected':2,'predicted':3}
    assert component_counts(expected,Counter())['quantity_correct']==0
