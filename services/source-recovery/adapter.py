"""Run a pinned adapter. Only an allowlisted exit code crosses on failure."""
from http.client import HTTPException
import json
from pathlib import Path
import socket
import ssl
import sys
from urllib.error import HTTPError, URLError
from zipfile import BadZipFile

# Keep below 126 and distinct from generic Python exit codes 1 and 2.
HTTP_EXITS = {status: number for number, status in enumerate(
    (400, 401, 403, 404, 408, 410, 413, 429, 451, 500, 502, 503, 504, 520,
     521, 522, 523, 524, 525, 526), 40)}
FAILURES = {
    20: 'dependency_missing', 21: 'file_missing', 22: 'permission_denied',
    23: 'dns_failed', 24: 'tls_failed', 25: 'source_timeout',
    26: 'connection_failed', 27: 'response_incomplete', 28: 'validation_failed',
    29: 'adapter_error', 30: 'memory_limit', 31: 'http_other',
    32: 'local_io_error', 33: 'http_redirect',
    **{number: f'http_{status}' for status, number in HTTP_EXITS.items()}
}
REASONS = {*FAILURES.values(), 'adapter_timeout', 'adapter_terminated', 'receipt_too_large'}


def failure_code(error):
    """Classify explicit causes without inspecting exception text or URLs."""
    for _ in range(8):
        if isinstance(error, HTTPError):
            if isinstance(error.code, int) and 300 <= error.code < 400:
                return 33
            return HTTP_EXITS.get(error.code, 31)
        if isinstance(error, URLError) and isinstance(error.reason, Exception):
            error = error.reason
        elif error.__cause__ is not None:
            error = error.__cause__
        else:
            break
    for kind, code in (
        (ImportError, 20), (FileNotFoundError, 21), (PermissionError, 22),
        (socket.gaierror, 23), (ssl.SSLError, 24), (TimeoutError, 25),
        ((ConnectionError, URLError), 26), (HTTPException, 27),
        ((ValueError, BadZipFile, KeyError), 28), (MemoryError, 30), (OSError, 32),
    ):
        if isinstance(error, kind):
            return code
    return 29


def run(tool, output):
    root = Path(__file__).resolve().parent / 'tools'
    if tool not in json.loads((root.parent/'manifest.json').read_text()):
        raise ValueError('Unknown source')
    sys.path.insert(0, str(root / tool / 'scripts'))
    import vps_recovery
    output.write_text(json.dumps(vps_recovery.collect(), allow_nan=False, separators=(',', ':')))


if __name__ == '__main__':
    try:
        run(sys.argv[1], Path(sys.argv[2]))
    except Exception as error:
        sys.exit(failure_code(error))
