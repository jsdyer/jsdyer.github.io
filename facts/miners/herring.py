"""Reproduce Herring Shore discoveries from the pinned DFO CSV, online or via --checkout."""
import argparse
from collections import Counter, defaultdict
import csv
from datetime import date
import gzip
from hashlib import sha256
import io
import json
from pathlib import Path
import subprocess
from urllib.request import urlopen

REV = '938a23d65965befb531f7327a3c835c2c90b0633'
FILE = 'data/source.csv.gz'
INPUT = f'https://raw.githubusercontent.com/jsdyer/herringshore/{REV}/{FILE}'
SHA = '93d32a60bacedfd28c6a0165a01b36e002a27b2baa478d24a2fd35463efd802a'
DEST = Path(__file__).resolve().parents[1] / 'data/herring.json'
BASE = 'https://coolcode.ca/herringshore/'
SOURCE = 'https://api-proxy.edh-cde.dfo-mpo.gc.ca/catalogue/records/d892511c-d851-4f85-a0ec-708bc05d2810/attachments/Pacific_herring_spawn_index_data_2026_EN.csv'


def mine(rows):
    places = defaultdict(list)
    for row in rows:
        places[row['LocationCode']].append(row)
    facts = []

    def add(key, title, fact, method, question, answer, others, url, values):
        choices = sorted([answer, *others], key=lambda s: sha256((key + s).encode()).digest())
        facts.append(dict(id='herring-' + key, topic='Pacific herring', title=title, fact=fact,
                          method=method + ' Survey coverage varies. Counts describe records, not fish abundance.',
                          question=question, options=choices, answer=answer, record=BASE + url,
                          source=SOURCE, publisher='Fisheries and Oceans Canada (CSV)', input=INPUT,
                          snapshot='DFO Pacific Herring Spawn Index Data, 2026 English edition. Seasons ending 1951–2026. Retrieved 2 December 2026. Open Government Licence – Canada.',
                          evidence=[dict(label=k, value=v, url=BASE + link) for k, v, link in values]))

    q = 'places/qualicum-beach/'
    b = 'places/big-bay/'
    dates = [date.fromisoformat(r['StartDate']) for r in places['810']]
    assert {d.month for d in dates} == {3}
    seasons = len({r['Year'] for r in places['810']})
    add('qualicum-march', 'One month, decade after decade',
        f'Every one of the {len(dates)} herring spawn records at Qualicum Beach in DFO’s 2026 archive starts in March. They span {seasons} distinct seasons.',
        'Take every row at location 810. Group StartDate by month and count distinct DFO season years separately.',
        'Which month contains every recorded herring spawn start at Qualicum Beach in the 2026 DFO edition?',
        'March', ['February', 'April', 'May'], q,
        [('March starts', f'{len(dates)} of {len(dates)}', q), ('Distinct seasons', str(seasons), q)])

    big = Counter(r['StartDate'] for r in places['260'] if r['Year'] == '1985')
    assert set(big) == {'1985-03-26', '1985-03-27'}
    by = '#region=PRD&place=260&season=1985'
    add('big-bay-two-dates', 'A busy pair of days at Big Bay',
        f'DFO logged {sum(big.values())} herring spawn records at Big Bay near Prince Rupert in 1985. All start on just two dates, March 26 and 27.',
        'Filter to location 260 and season 1985. Count rows per StartDate. Several distinct spawns can share a start date.',
        'How many distinct start dates account for all the 1985 Big Bay herring spawn records?',
        '2', ['7', '17', '31'], by,
        [(day, f'{n} records', by) for day, n in sorted(big.items())])

    lengths = sorted((r for r in rows if r['Length'] not in ('', 'NA')),
                     key=lambda r: float(r['Length']), reverse=True)
    a, runner = lengths[:2]
    assert (a['LocationCode'], a['StartDate'], a['SpawnNumber'], runner['LocationCode']) == ('615', '2004-03-29', '5', '587')
    assert float(a['Length']) > float(runner['Length'])
    long_url = '#region=NA&place=615&season=2004'
    km = float(a['Length']) / 1000
    add('moses-length', 'A spawn longer than a half marathon',
        f'One herring spawn at Moses Inlet in March 2004 stretched an estimated {km:.2f} km along shore, the longest single length in DFO’s 2026 B.C. archive.',
        f'Rank the {len(lengths):,} rows with a reported Length in metres. Divide the largest by 1,000. At location 615 select spawn 5 starting March 29. Do not add overlapping records.',
        'How much shoreline did the longest individual spawn record in DFO’s 2026 B.C. herring archive cover?',
        f'{km:.2f} km', ['2.42 km', '10.63 km', '42.20 km'], long_url,
        [('Moses Inlet, 2004 · spawn 5', f"{float(a['Length']):,.0f} m", long_url),
         ('Next longest · Kimsquit Bay, 1970', f"{float(runner['Length']):,.0f} m", '#region=NA&place=587&season=1970')])

    counts = {code: len({r['Year'] for r in group}) for code, group in places.items()}
    best = max(counts.values())
    assert [k for k in counts if counts[k] == best] == ['1144']
    n = len({r['Year'] for r in rows})
    mac = '#region=WCVI&place=1144'
    add('macoah-seasons', 'A long record on Vancouver Island',
        f'Macoah Pass has a herring spawn record in {best} of {n} seasons ending in 1951–2026, more seasons than any other B.C. location in DFO’s archive.',
        f'For each of {len(places):,} location codes count distinct Year values, even if a start date is missing. A gap does not establish that spawning stopped.',
        'Which B.C. location has herring spawn records in the most distinct seasons in DFO’s 2026 edition?',
        'Macoah Pass', ['Big Bay', 'Qualicum Beach', 'Poole Inlet'], mac,
        [('Macoah Pass · code 1144', f'{best} seasons', mac), ('Big Bay · code 260', f"{counts['260']} seasons", b),
         ('Qualicum Beach · code 810', f"{counts['810']} seasons", q)])

    def first(code):
        by_year = defaultdict(list)
        for r in places[code]:
            if r['StartDate'] != 'NA':
                by_year[r['Year']].append(r['StartDate'])
        return {y: min(ds) for y, ds in by_year.items()}

    x, y = first('810'), first('260')
    both = x.keys() & y.keys()
    tied = [x[s] for s in both if x[s] == y[s]]
    earlier = sum(x[s] < y[s] for s in both)
    assert tied == ['2014-03-31']
    add('shared-start', 'Two spawning places, one shared date',
        f'Qualicum Beach and Big Bay shared their first recorded herring spawn date just once in {len(both)} jointly dated seasons in DFO’s 2026 archive, on March 31, 2014.',
        'At codes 810 and 260 take the earliest nonmissing StartDate in each DFO season. Compare only seasons with a date at both places. The first recorded date can differ from the biological onset.',
        'Across the jointly dated seasons in DFO’s 2026 edition, how often did Qualicum Beach and Big Bay share the first recorded herring spawn date?',
        'Once', ['Never', 'Twice', 'Every season'], 'compare/#a=810&b=260',
        [('Qualicum Beach earlier', f'{earlier} seasons', q), ('Big Bay earlier', f'{len(both)-earlier-len(tied)} seasons', b),
         ('Qualicum Beach · earliest in 2014', x['2014'], '#place=810&season=2014'),
         ('Big Bay · earliest in 2014', y['2014'], '#region=PRD&place=260&season=2014')])
    return facts


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--checkout', type=Path)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    data = (subprocess.check_output(['git', '-C', args.checkout, 'show', f'{REV}:{FILE}'])
            if args.checkout else urlopen(INPUT, timeout=90).read())
    if sha256(data).hexdigest() != SHA:
        raise SystemExit('Unexpected Herring Shore input')
    rows = list(csv.DictReader(io.StringIO(gzip.decompress(data).decode('utf-8-sig'))))
    text = json.dumps(mine(rows), ensure_ascii=False, indent=2) + '\n'
    if args.check:
        if DEST.read_text(encoding='utf-8') != text:
            raise SystemExit('Herring findings differ from the pinned edition')
    else:
        DEST.write_text(text, encoding='utf-8')
