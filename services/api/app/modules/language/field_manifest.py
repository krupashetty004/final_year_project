"""Validate provenance and split isolation before any speech inference."""
import hashlib
from collections import Counter
from pathlib import Path


def validate_manifest(rows, root, max_bytes):
    root=Path(root).resolve(); speakers={}; digests=set(); paths=set(); test=[]
    for row in rows:
        for key in ('audio','language','transcript','source','license_or_consent','speaker_id','split'):
            if not isinstance(row.get(key),str) or not row[key].strip():raise ValueError('Missing speech provenance')
        split=row['split']; speaker=row['speaker_id']
        if split not in ('train','validation','test') or speakers.setdefault(speaker,split)!=split:
            raise ValueError('Speaker leakage or invalid split')
        if row['language'] not in ('en','kn','hi','te'):raise ValueError('Unsupported evaluation language')
        rel=Path(row['audio']); path=(root/rel).resolve()
        if rel.is_absolute() or not path.is_relative_to(root) or not path.is_file() or not 0<path.stat().st_size<=max_bytes:
            raise ValueError('Invalid audio path or size')
        digest=hashlib.sha256(path.read_bytes()).hexdigest()
        if path in paths or digest in digests:raise ValueError('Duplicate audio')
        if row.get('audio_sha256') and row['audio_sha256'].lower()!=digest:raise ValueError('Audio hash mismatch')
        paths.add(path);digests.add(digest)
        if split=='test':test.append((row,path))
    if not test:raise ValueError('No test rows; no metrics produced')
    return test


def component_counts(expected,predicted):
    """Multiset component recall: denominator includes missed expected entities."""
    def project(items,indices):
        counts=Counter()
        for key,n in items.items():counts[tuple(key[i] for i in indices)]+=n
        return counts
    def hits(indices):return sum((project(expected,indices)&project(predicted,indices)).values())
    return {'product_tp':hits((0,)), 'quantity_correct':hits((0,1)), 'unit_correct':hits((0,2)),
            'expected':sum(expected.values()),'predicted':sum(predicted.values())}
