"""Extract two small, dated Explorer exhibits from reviewed local copies."""
import argparse
from collections import defaultdict
from datetime import date
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
PORTS = ('VAN', 'VIC', 'SYD', 'LOU')


def minute(value):
    if value is None:
        return None
    if not re.fullmatch(r'(?:[01]\d|2[0-3]):[0-5]\d|24:00', value):
        raise ValueError(value)
    h, m = map(int, value.split(':'))
    return h * 60 + m


def harbour(data, ports=PORTS):
    result = {}
    for code in ports:
        port, = [p for p in data['ports'] if p['code'] == code]
        if not port['checked_at'] or not port['url'].startswith('https://'):
            raise ValueError(code)
        days = defaultdict(list)
        for row in data['calls']:
            if row['port'] != code:
                continue
            start, end = minute(row['arrival']), minute(row['departure'])
            if start is not None and end is not None and start >= end:
                raise ValueError(row)
            days[date.fromisoformat(row['date']).isoformat()].append([row['ship'], start, end])
        if not days or sum(map(len, days.values())) != port['count']:
            raise ValueError(code)
        result[code] = {k: port[k] for k in ('name','season','url','checked_at','edition','status')}
        result[code]['days'] = dict(sorted(days.items()))
    return result


def mail(data):
    if data['edition'] != '1874-07-01':
        raise ValueError('Review the edition')
    groups = defaultdict(list)
    for name, _, district, province, master, page, *_ in data['offices']:
        groups[name.removesuffix(', W. O.')].append([province, district, master, page, name.endswith(', W. O.')])
    # A playable letter needs an unambiguous clue and distinct sorting slots.
    places = {name: rows for name, rows in groups.items() if len(rows) > 1
              and all(all(row[:4]) for row in rows)
              and len({r[2] for r in rows}) == len({(r[0],r[1],r[4]) for r in rows}) == len(rows)}
    if len(places['Springfield']) != 6:
        raise ValueError('Review the opening letter')
    return dict(source=data['pageSource'], places=places)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('exhibit', choices=['harbour','mail'])
    parser.add_argument('input', type=Path)
    args = parser.parse_args()
    result = dict(harbour=harbour, mail=mail)[args.exhibit](json.loads(args.input.read_text(encoding='utf8')))
    (ROOT/'data'/f'v2-{args.exhibit}.json').write_text(
        json.dumps(result, ensure_ascii=False, indent=2)+'\n', encoding='utf8')
