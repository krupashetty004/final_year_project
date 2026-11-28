from app.database.autogenerate import include_object
from app.models.entities import ProductImage

def test_preserve_existing_unmapped_objects():
    assert include_object(None,'existing_idx','index',True,None) is False
    assert include_object(None,'existing_column','column',True,None) is False
    assert include_object(None,'new_idx','index',False,None) is True

def test_clip_embedding_dimension():
    assert ProductImage.__table__.c.embedding.type.dim==512
