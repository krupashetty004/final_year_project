"""Reject ambiguous request framing and singleton credentials before parsing."""


class HeaderError(ValueError):
    def __init__(self, status, detail):
        super().__init__(detail)
        self.status = status


def inspect_headers(raw):
    groups = {}
    for key, value in raw:
        groups.setdefault(key.lower(), []).append(value)
    for key in (b'authorization', b'content-type', b'content-length', b'content-encoding', b'transfer-encoding'):
        if len(groups.get(key, [])) > 1:
            raise HeaderError(400, 'Ambiguous request headers')
    headers = {key: values[0] for key, values in groups.items()}
    if b'content-length' in headers and b'transfer-encoding' in headers:
        raise HeaderError(400, 'Ambiguous request framing')
    if headers.get(b'content-encoding', b'identity').lower() != b'identity':
        raise HeaderError(415, 'Compressed request bodies are not supported')
    declared = None
    if b'content-length' in headers:
        raw_length = headers[b'content-length']
        if not raw_length.isdigit() or len(raw_length) > 20:
            raise HeaderError(400, 'Invalid Content-Length')
        declared = int(raw_length)
    return headers, declared
