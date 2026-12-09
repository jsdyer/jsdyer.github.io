"""Join reviewed request paths to the public catalogue, without making requests."""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]


def reviews(document):
    start, end = '<!-- routes:start -->', '<!-- routes:end -->'
    if document.count(start) != 1 or document.count(end) != 1:
        raise ValueError('Expected one marked inventory table')
    rows = document.split(start)[1].split(end)[0].strip().splitlines()
    result = {}
    for row in rows[2:]:
        cells = [cell.strip() for cell in row.split('|')]
        if len(cells) != 6 or cells[0] or cells[-1] or not all(cells[1:-1]):
            raise ValueError('Malformed inventory row')
        _, key, worker, direct, note, _ = cells
        if key in result:
            raise ValueError(f'Duplicate review for {key}')
        result[key] = (None if worker == '-' else worker,
                       None if direct == '-' else direct, note)
    return result


def inventory(catalogue, document, template):
    tools = {t['id']: t for t in catalogue if t['access'] == 'browser'}
    reviewed = reviews(document)
    required = {k for k, t in tools.items() if t['data_info']['mode'] in ('live', 'mixed')}
    if missing := required - reviewed.keys():
        raise ValueError(f'Missing live/mixed reviews for {sorted(missing)}')
    if unknown := reviewed.keys() - tools.keys():
        raise ValueError(f'Unknown browser tools {sorted(unknown)}')

    allowlist = re.search(r'const monitoredRoutes\s*=\s*new Set\(\[(.*?)\]\)', template, re.S)
    if not allowlist:
        raise ValueError('Cannot read monitoredRoutes in the Worker template')
    monitored = set(re.findall(r"""['"]/api/([\w-]+)/""", allowlist[1]))
    mapped = {name.strip() for worker, _, _ in reviewed.values() if worker for name in worker.split(',')}
    if mapped != monitored:
        raise ValueError(f'Worker groups missing from inventory {sorted(monitored - mapped)}, '
                         f'missing from monitoredRoutes {sorted(mapped - monitored)}')

    for key, tool in sorted(tools.items()):
        worker, direct, note = reviewed.get(key, (None, None, None))
        if key not in reviewed:
            channel = 'unreviewed'
        elif worker and direct:
            channel = 'both'
        elif worker:
            channel = 'worker'
        elif direct:
            channel = 'browser'
        else:
            channel = 'no_live_lookup_seen'
        info = tool['data_info']
        yield dict(id=key, title=tool['title'], mode=info['mode'], channel=channel,
                   worker_group=worker, browser_sources=direct, note=note,
                   freshness_probes=len(info.get('probes', [])))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--json', action='store_true', help='Show each browser tool')
    args = parser.parse_args()
    try:
        rows = list(inventory(
            json.loads((ROOT / 'data/tools.json').read_text(encoding='utf-8')),
            (ROOT / 'docs/live-dependency-inventory.md').read_text(encoding='utf-8'),
            (ROOT / 'services/cloudflare-visitor/worker.template.js').read_text(encoding='utf-8')))
    except (OSError, ValueError, KeyError) as exc:
        print(f'Inventory check failed. {exc}', file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(rows, indent=2, ensure_ascii=False))
    else:
        print(f'{len(rows)} browser tools by reviewed lookup path (offline inventory)')
        for channel, count in sorted(Counter(r['channel'] for r in rows).items()):
            print(f'{channel:22} {count:4}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
