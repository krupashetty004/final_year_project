"""Optional offline multilingual sentence encoder; no automatic model download."""
import hashlib
import math
from pathlib import Path
from functools import lru_cache
from threading import BoundedSemaphore
from app.core.config import get_settings

DIMENSION=384
_slot=BoundedSemaphore(1)

class EncoderUnavailable(RuntimeError):pass

@lru_cache(maxsize=1)
def load_encoder(directory):
    path=Path(directory).resolve()
    if not path.is_dir():raise EncoderUnavailable('Local sentence encoder not installed')
    # Fingerprint the complete local artifact; do not compare embeddings from different models.
    digest=hashlib.sha256()
    files=sorted(p for p in path.rglob('*') if p.is_file() and '.cache' not in p.relative_to(path).parts)
    if not files:raise EncoderUnavailable('Empty model directory')
    for p in files:
        digest.update(p.relative_to(path).as_posix().encode()+b'\0')
        with p.open('rb') as f:digest.update(hashlib.file_digest(f,'sha256').digest())
    try:
        from sentence_transformers import SentenceTransformer
        model=SentenceTransformer(str(path),device='cpu',local_files_only=True,trust_remote_code=False)
        if model.get_sentence_embedding_dimension()!=DIMENSION:raise EncoderUnavailable('Expected 384-dimensional encoder')
    except Exception as e:raise EncoderUnavailable('Local encoder could not be loaded') from e
    return model,digest.hexdigest()

def encode(texts):
    path=get_settings().TEXT_EMBEDDING_MODEL_DIR
    if not path:raise EncoderUnavailable('Semantic search not configured')
    if not _slot.acquire(blocking=False):raise EncoderUnavailable('Encoder busy')
    try:
        model,fingerprint=load_encoder(path)
        try: vectors=model.encode(texts,batch_size=16,normalize_embeddings=True,show_progress_bar=False).tolist()
        except Exception as e:raise EncoderUnavailable('Local embedding inference failed') from e
        for v in vectors:
            if len(v)!=DIMENSION or not all(math.isfinite(x) for x in v) or not .99<=sum(x*x for x in v)<=1.01:
                raise EncoderUnavailable('Invalid embedding')
        return vectors,fingerprint
    finally:_slot.release()

def literal(vector):
    return '['+','.join(format(x,'.9g') for x in vector)+']'
