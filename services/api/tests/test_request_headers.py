import pytest
from app.core.request_headers import HeaderError,inspect_headers

@pytest.mark.parametrize('name',[b'authorization',b'content-type',b'content-length',b'content-encoding',b'transfer-encoding'])
def test_duplicate_singletons(name):
    with pytest.raises(HeaderError) as e:inspect_headers([(name,b'x'),(name.upper(),b'y')])
    assert e.value.status==400

@pytest.mark.parametrize('raw',[b'-1',b'1,2',b'',b'9'*21,b' 1'])
def test_invalid_length(raw):
    with pytest.raises(HeaderError) as e:inspect_headers([(b'content-length',raw)])
    assert e.value.status==400

def test_conflicting_framing():
    with pytest.raises(HeaderError) as e:inspect_headers([(b'content-length',b'5'),(b'transfer-encoding',b'chunked')])
    assert e.value.status==400

def test_encoding_and_normal_request():
    with pytest.raises(HeaderError) as e:inspect_headers([(b'content-encoding',b'gzip')])
    assert e.value.status==415
    assert inspect_headers([(b'Content-Length',b'12'),(b'content-encoding',b'identity')])[1]==12
    assert inspect_headers([])==({},None)
