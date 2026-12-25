"""Read compressed public check responses with independent wire and expansion limits."""
import zlib


def decode_body(raw, encoding, limit, *, sample=False):
    """Require a complete, single gzip stream unless explicitly sampling an HTML prefix."""
    encoding = encoding.strip().lower()
    if encoding == 'identity':
        body = raw
    elif encoding == 'gzip':
        stream = zlib.decompressobj(16 + zlib.MAX_WBITS)
        try:
            body = stream.decompress(raw, limit + 1)
        except zlib.error as exc:
            raise ValueError('Invalid gzip response') from exc
        if len(body) <= limit and (not stream.eof or stream.unused_data or stream.unconsumed_tail):
            raise ValueError('Incomplete or ambiguous gzip response')
    else:
        raise ValueError('Unexpected response encoding')
    if len(body) > limit and not sample:
        raise ValueError(f'Expanded response exceeds the {limit:,}-byte limit')
    return body


def read_document(response, limit):
    """Check the advertised byte length before decoding. Never accept a partial JSON or XML file."""
    headers = response.headers
    if headers.get('Content-Range') is not None:
        raise ValueError('Expected a complete published file')
    if any(len(headers.get_all(key, [])) > 1 for key in ('Content-Length', 'Content-Encoding')):
        raise ValueError('Ambiguous published file headers')
    size = headers.get('Content-Length')
    raw = response.read(limit + 1)
    if len(raw) > limit:
        raise ValueError(f'Published file exceeds the {limit:,}-byte limit')
    if size is not None and (not size.isdecimal() or int(size) != len(raw)):
        raise ValueError('Incomplete published file')
    body = decode_body(raw, headers.get('Content-Encoding', 'identity'), limit)
    return body, len(raw)
