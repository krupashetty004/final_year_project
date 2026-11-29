from io import BytesIO

import pytest
from PIL import Image

from app.modules.portal.product_images import normalize_photo


@pytest.mark.parametrize("kind",["JPEG","PNG","WEBP"])
def test_product_photo_is_resized_and_reencoded(kind):
    source=BytesIO()
    Image.new("RGB",(1440,920),"gold").save(source,format=kind)
    with Image.open(BytesIO(normalize_photo(source.getvalue()))) as photo:
        assert photo.format=="WEBP"
        assert photo.size==(1100,703)
        assert not photo.getexif()


@pytest.mark.parametrize("data",[b"not an image",b"<svg xmlns='http://www.w3.org/2000/svg'/>"])
def test_product_photo_rejects_invalid_content(data):
    with pytest.raises(ValueError):
        normalize_photo(data)
