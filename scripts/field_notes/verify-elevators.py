"""Run python3 verify-elevators.py with the two companion CSVs in the same folder.
Downloads two fixed CoolCode files from GitHub. No external packages required.
Optional --city checks the archived columns against live Toronto Open Data, which
can change. Data sources:
 https://open.toronto.ca/dataset/apartment-building-evaluation/
 https://open.toronto.ca/dataset/apartment-building-registration/
 Contains information licensed under the Open Government Licence – Toronto.
 Technical Standards and Safety Authority (Ontario), public elevator outage records
 https://ea.tssa.org/view-elevator-outage-records via Elevator Diary (16 Dec 2026).
Times use published wall clocks. Reports can overlap and must not be summed.
"""
import csv
from collections import defaultdict, Counter
from datetime import datetime, timedelta
from hashlib import sha256
import json
from pathlib import Path
import sys
from urllib.parse import urlencode
from urllib.request import urlopen

HERE = Path(__file__).resolve().parent


def fetch(path, digest):
    with urlopen('https://raw.githubusercontent.com/jsdyer/' + path, timeout=90) as f:
        data = f.read()
    if sha256(data).hexdigest() != digest:
        raise ValueError('Snapshot differs: ' + path)
    return json.loads(data)


def key(address):
    return ' '.join(address.upper().split())


def candidates():
    sites = fetch('buildingreport/3c9f739ed2f6908d9cce886bfee63e27730983c7/web/data/toronto.json',
                  '6ffbae8b57e24f7e7e002878c002b8763a469bd5fb8ae9a36bc8004ece8f949f')['records']
    diary = fetch('elevatordiary/7a87218c4702cf311f6ba44a8112401ac96ada89/web/data/outages.json',
                  '03465fe907a27a1be511657b9bc893968354f8c22c840b9b496cacb95a1e5b06')['rows']
    assert len(sites) == 3610 and len(diary) == 1279
    counts = Counter(key(s['address']) for s in sites)
    pairs = {}
    for site in sites:
        address = key(site['address'])
        visits = sorted(site['evaluations'], key=lambda v: v['date'])
        if counts[address] == 1 and len(visits) == 2 and visits[0]['id'] == visits[1]['id']:
            pairs[address] = visits

    hits = defaultdict(list)
    for row in diary:
        street, _, postal, installation, start, end, _, reason, lifts = row[:9]
        address = key(street)
        if address not in pairs or not postal.upper().startswith('M'):
            continue
        first, last = pairs[address]
        span = datetime.fromisoformat(end) - datetime.fromisoformat(start)
        if first['date'] < start[:10] and end[:10] < last['date'] and span > timedelta(hours=48):
            hits[address].append((postal[:3].upper(), str(lifts), span.days, installation, start, end, reason))
    assert len(hits) == 127
    assert len(pairs) == 3545
    return {a: (pairs[a], hits.get(a, [])) for a in sorted(pairs)}


def city(resource, columns):
    query = urlencode(dict(id=resource, limit=10000, fields=columns))
    with urlopen('https://ckan0.cf.opendata.inter.prod-toronto.ca/api/3/action/datastore_search?' + query,
                 timeout=90) as f:
        table = json.load(f)['result']
    assert table['total'] == len(table['records'])
    return table['records']


def extract(pairs, evaluations, registrations):
    reg = {str(r['RSN']): r for r in registrations}
    marks = {(str(r['RSN']), r['EVALUATION COMPLETED ON']): r for r in evaluations}
    assert len(marks) == len(evaluations) and len(reg) == len(registrations)
    for address, (visits, reports) in pairs.items():
        rsn = visits[0]['id']
        # Only the 127 address-and-date candidates need registration checks.
        data = dict(rsn=rsn, postal_prefix='', elevators='')
        if reports:
            entry = reg[rsn]
            assert key(entry['SITE_ADDRESS']) == address
            data.update(postal_prefix=entry['PCODE'] or '', elevators=entry['NO_OF_ELEVATORS'])
        for index, visit in enumerate(visits, 1):
            row = marks[rsn, visit['date']]
            assert key(row['SITE ADDRESS']) == address
            data['date_' + str(index)] = visit['date']
            data['maintenance_' + str(index)] = row['ELEVATOR MAINTENANCE'].strip()
        yield data


def read(name):
    with (HERE / name).open(encoding='utf-8', newline='') as f:
        return list(csv.DictReader(f))


def summarize(pairs, rows):
    by_id = {r['rsn']: r for r in rows}
    assert len(rows) == len(by_id) == len(pairs)
    result, all_scored = [], []
    for address, (visits, reports) in pairs.items():
        row = by_id[visits[0]['id']]
        assert [row['date_1'], row['date_2']] == [v['date'] for v in visits]
        if all(row[name] in ('1', '2', '3') for name in ('maintenance_1', 'maintenance_2')):
            all_scored.append(row['maintenance_1'] + row['maintenance_2'])
        if not reports:
            continue
        if any(r[:2] != (row['postal_prefix'], row['elevators']) for r in reports):
            continue
        if address == '805 BLOOR ST W':
            assert row['rsn'] == '4250262' and row['maintenance_1'] == row['maintenance_2'] == '3'
            assert reports == [('M6G', '1', 50, '62656', '2023-10-16T08:00', '2023-12-05T16:00', 'Elevator Modernization')]
        result.append((row['maintenance_1'] + row['maintenance_2'], max(r[2] for r in reports)))
    assert len(all_scored) == 2111 and all_scored.count('33') == 2032
    print('Two top marks among all pairs rated 1–3:', all_scored.count('33'), 'of', len(all_scored))
    assert len(result) == 122 and sum(m == '33' for m, days in result) == 114
    for threshold in (2, 7, 14, 30):
        yield dict(minimum_whole_days=str(threshold),
                   addresses=str(sum(days >= threshold for _, days in result)),
                   top_maintenance_both_times=str(sum(m == '33' and days >= threshold for m, days in result)))


if __name__ == '__main__':
    pairs = candidates()
    rows = read('city-elevator-checks.csv')
    if '--city' in sys.argv:
        evaluations = city('244f7a02-da5c-425b-b55f-fbdd133dd732',
                           'RSN,SITE ADDRESS,EVALUATION COMPLETED ON,ELEVATOR MAINTENANCE')
        registrations = city('3ad76a8c-0518-4df2-b94e-8c747d62f8c1',
                             'RSN,SITE_ADDRESS,PCODE,NO_OF_ELEVATORS')
        assert rows == list(extract(pairs, evaluations, registrations)), 'City tables changed'
    summary = list(summarize(pairs, rows))
    assert summary == read('elevator-intervals.csv')
    assert [int(r['top_maintenance_both_times']) for r in summary] == [114, 89, 63, 18]
    for row in summary:
        print(row)
