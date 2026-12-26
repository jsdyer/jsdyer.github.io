"""Check paged 16colo.rs /v1/year/{year}?page={n} listings and keep public pack labels."""
import json
from pathlib import Path
import sys


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def extract(folder):
    rows = []
    for listing in read(folder / 'packs'):
        year = listing['year']
        prefix = folder / 'ansi_years'
        entries = {}
        pages = read(prefix / f'{year}-1.json')['page']['pages']
        for page in range(1, pages + 1):
            part = read(prefix / f'{year}-{page}.json')
            meta = part['page']
            if (meta['page'], meta['pages'], meta['total']) != (page, pages, listing['packs']):
                raise ValueError(f'Inconsistent totals for {year}, page {page}')
            for row in part['results']:
                name = str(row['name'])
                if name in entries or not name or '/' in name or row['year'] != year:
                    raise ValueError(f'Invalid ID or duplicate at {year}, page {page}')
                entries[name] = [str(g) for g in row.get('groups') or []]
        if len(entries) != listing['packs']:
            raise ValueError(f'Incomplete {year}')
        rows.extend([year, key, entries[key]] for key in sorted(entries))
    return rows


if __name__ == '__main__':
    folder, filename, date = sys.argv[1:]
    result = {'asOf': date, 'source': 'https://16colo.rs/api.php', 'rows': extract(Path(folder))}
    Path(filename).write_text(json.dumps(result, separators=(',', ':'), ensure_ascii=False)+'\n', encoding='utf-8')
