"""Fetch only the exact reviewed files at the pinned GitHub revisions."""
import hashlib
import json
import re
from pathlib import Path
from urllib.request import HTTPRedirectHandler, build_opener, Request


class RejectRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def stage(root, destination, read):
    for name, spec in json.loads((root/'manifest.json').read_text()).items():
        revision = spec['revision']
        if not re.fullmatch('[a-z0-9-]+', name) or not re.fullmatch('[0-9a-f]{40}', revision):
            raise ValueError('Invalid repository or revision')
        for path, digest in spec['files'].items():
            if not re.fullmatch(r'(?:[a-z0-9_-]+/)*[a-z0-9_-]+\.(?:py|json)', path):
                raise ValueError('Invalid source path')
            body = read(f'https://raw.githubusercontent.com/jsdyer/{name}/{revision}/{path}')
            if hashlib.sha256(body).hexdigest() != digest:
                raise ValueError('Unreviewed source ' + path)
            out = destination/name/path
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes(body)
        print('Verified', name, revision[:10], flush=True)


def fetch(url):
    with build_opener(RejectRedirect()).open(Request(url, headers={'User-Agent': 'CoolCode source adapter installer'}), timeout=45) as response:
        return response.read(2_000_001)


if __name__ == '__main__':
    import sys
    stage(Path(__file__).resolve().parent, Path(sys.argv[1]), fetch)
