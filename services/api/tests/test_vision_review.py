import pytest
from uuid import uuid4
from app.modules.inventory.vision_router import Review
from app.modules.inventory.vision_review import preview_bytes
from app.modules.commerce.service import CommerceError
from types import SimpleNamespace
import base64

def test_review_contract():
    with pytest.raises(ValueError):Review(action='confirmed')
    with pytest.raises(ValueError):Review(action='rejected',product_id=uuid4())
    with pytest.raises(ValueError):Review(action='corrected',product_id=uuid4())
    assert Review(action='corrected',product_id=uuid4(),notes='Different pack').action=='corrected'

def test_preview_validation():
    with pytest.raises(CommerceError):preview_bytes(SimpleNamespace(preview_b64='invalid'))
    data=b'\xff\xd8sample\xff\xd9'
    assert preview_bytes(SimpleNamespace(preview_b64=base64.b64encode(data).decode()))==data
