#!/usr/bin/env python3
"""Read-only verification of the deployed visitor Worker's accepted tool and public page IDs."""
import json
import re
from hashlib import sha256
from pathlib import Path
from urllib.request import Request, urlopen
from measurement import measurement_ids

ROOT = Path(__file__).resolve().parents[1]


def verify_registry(result, wanted):
    """Manual dashboard edits can reorder IDs; membership and uniqueness must agree."""
    actual = result.get('tool_ids') if isinstance(result, dict) else None
    if (not isinstance(result, dict) or result.get('schema') != 'coolcode.tool-registry.v1'
            or not isinstance(actual, list) or not all(isinstance(item, str) for item in actual)
            or len(actual) != len(set(actual)) or sorted(actual) != sorted(wanted)):
        raise ValueError('Deployed Worker registry differs from public and unlisted measured tool IDs; regenerate, deploy, and verify.')


def verify_pages(result, pages):
    """Compare what the live event handler accepts with what the live report can name."""
    if not isinstance(result, dict) or result.get('schema') != 'coolcode.page-registry.v1':
        raise ValueError('Missing deployed page registry')
    if result.get('state') != 'ready' or result.get('issue') is not None:
        raise ValueError(f"Worker page lookup is {result.get('state')} ({result.get('issue')})")
    actual = result.get('page_ids')
    if (not isinstance(pages, dict) or not pages or not isinstance(actual, list)
            or not all(isinstance(key, str) and re.fullmatch('[0-9a-f]{16}', key) for key in actual)
            or sorted(actual) != sorted(pages)):
        raise ValueError('Worker page IDs differ from the published dashboard labels. Check again after the page cache refreshes.')
    for key, page in pages.items():
        path = page.get('path') if isinstance(page, dict) else None
        if not isinstance(path, str) or sha256(path.encode()).hexdigest()[:16] != key:
            raise ValueError('Invalid published page label')
    if pages.get(sha256(b'/').hexdigest()[:16], {}).get('path') != '/':
        raise ValueError('Homepage missing from page registry')


def read(url):
    request = Request(url, headers={'User-Agent': 'CoolCode registry audit'})
    with urlopen(request, timeout=20) as response:
        return json.load(response)


def main():
    wanted = measurement_ids(ROOT, json.loads((ROOT / 'data/tools.json').read_text()))
    registry = 'https://coolcode-visitor-api.jeffdyer.workers.dev/registry'
    try:
        verify_registry(read(registry), wanted)
        pages = read('https://coolcode.ca/assets/site-pages.json')
        verify_pages(read(registry + '/pages'), pages)
    except ValueError as error:
        raise SystemExit(str(error)) from error
    print(f'Deployed Worker accepts {len(wanted)} measured tool IDs and {len(pages)} published page IDs. No events or reports were submitted.')


if __name__ == '__main__':
    main()
