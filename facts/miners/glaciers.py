"""Reproduce three comparisons from a fixed edition of the WGMS FoG database."""
import argparse
import csv
from decimal import Decimal
from hashlib import sha256
from io import TextIOWrapper
import json
from pathlib import Path
from urllib.parse import urlencode
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
EDITION = '2026-02-10'
ZIP = 'https://wgms.ch/downloads/DOI-WGMS-FoG-2026-02-10.zip'
ARCHIVE_SHA = '60e925b5ad7e319df6742790f02fa14b6012bea49a75b4c6a04b8f50ac30d612'
INPUT = ROOT / 'inputs' / f'glaciers-{EDITION}.json'
OUTPUT = ROOT / 'data/glaciers.json'
# Select by site ID and reporting year. A missing annual value is never a zero.
YEARS = {'57': range(1966, 2026), '41': range(2010, 2013), '16': [2011], '39': [2011]}


def extract(path):
    if sha256(path.read_bytes()).hexdigest() != ARCHIVE_SHA:
        raise ValueError('Expected the original WGMS ZIP for ' + EDITION)
    with ZipFile(path) as z:
        meta = json.loads(z.read('datapackage.json'))
        src = next(t for t in meta['resources'] if t['name'] == 'mass_balance')
        field = next(f for f in src['schema']['fields'] if f['name'] == 'annual_balance')
        if meta['version'] != EDITION or field['units'] != 'm w.e.':
            raise ValueError('Check the edition and annual balance units')
        sites = {}
        with TextIOWrapper(z.open(src['path']), encoding='utf-8-sig', newline='') as stream:
            for row in csv.DictReader(stream, strict=True):
                key, year = row['glacier_id'], row['year']
                if row['country'] != 'CA' or int(year) not in YEARS.get(key, ()):
                    continue
                site = sites.setdefault(key, dict(glacier_name=row['glacier_name'], annual_balance={}, flags={}))
                if year in site['annual_balance'] or not Decimal(row['annual_balance']).is_finite():
                    raise ValueError(f'Check site {key} in {year}')
                site['annual_balance'][year] = row['annual_balance']
                if '[flag]' in row['remarks']:
                    site['flags'][year] = row['remarks']
    return dict(citation=meta['citation'], terms=meta['usageTerms'], source=meta['id'],
                archive=ZIP, sha256=ARCHIVE_SHA, file=src['path'], country='CA',
                units='Metres of water equivalent per hydrological year', by_glacier_id=sites)


def cards(data):
    series = {}
    for key, years in YEARS.items():
        raw = data['by_glacier_id'][key]['annual_balance']
        if set(map(int, raw)) != set(years):
            raise ValueError(f'Incomplete or changed year selection for {key}')
        series[key] = {int(y): Decimal(v) for y, v in raw.items()}

    def record(site, year, **query):
        return 'https://coolcode.ca/glacierledger/?' + urlencode(dict(site=site, **query, year=year, edition=EDITION))

    def card(slug, title, fact, method, question, options, answer, link, evidence):
        return dict(id='glaciers-' + slug, topic='Glaciers and ice caps', title=title, fact=fact,
                    method=method, question=question, options=options, answer=answer, record=link,
                    publisher='World Glacier Monitoring Service', source=data['source'],
                    snapshot=data['citation'], input='https://coolcode.ca/facts/inputs/' + INPUT.name,
                    evidence=[dict(label=k, value=v, url=href) for k, v, href in evidence])

    def signed(value):
        return f'{value:+.3f}'.replace('-', '−')

    peyto, place = series['57'], series['41']
    gains = sorted(y for y, v in peyto.items() if v > 0)
    common = sorted(place)
    meighen, devon = series['16'][2011], series['39'][2011]
    if (gains != [1966, 1967, 1968, 1973, 1974, 1976, 1996, 2000]
            or 'Preliminary' not in data['by_glacier_id']['57']['flags']['2025']
            or not all(place[y] > 0 > peyto[y] for y in common)
            or (meighen, devon) != (Decimal('-1.31'), Decimal('-0.683'))):
        raise ValueError('Revisit the wording and quiz choices for this edition')
    latest = gains[-1]
    pair = {'compare': 41, 'from': common[0], 'to': common[-1]}
    litres = int(-1000 * meighen)
    return [
        card('peyto', 'Peyto Glacier’s last gain through 2025',
             f'Peyto Glacier gained mass in {len(gains)} of {len(peyto)} years from 1966 to 2025, most recently in {latest}. The 2025 value is preliminary.',
             'In data/mass_balance.csv, count positive annual_balance values for glacier_id 57, then read the last positive year. A gain measures mass added over a full seasonal cycle. It cannot tell us whether the glacier’s front advanced.',
             'In the 1966–2025 record, when did Peyto Glacier last finish a year with a net gain in mass?',
             ['1976', '1996', '2000', '2011'], str(latest), record(57, latest),
             [('Years with gains', ', '.join(map(str, gains)), record(57, latest)),
              (str(latest), signed(peyto[latest]) + ' m of water equivalent', record(57, latest)),
              ('2025 · preliminary', signed(peyto[2025]) + ' m of water equivalent', record(57, 2025))]),
        card('opposites', 'Three years on opposite sides of zero',
             'In 2010, 2011 and 2012, Place Glacier in BC gained mass each year while Peyto Glacier in Alberta lost mass each year.',
             'Read annual_balance in data/mass_balance.csv for Place (41) and Peyto (57). Compare the signs for each reporting year. Values are metres of water equivalent. Survey dates can differ between glaciers.',
             'Which of these two glaciers gained mass in 2010, 2011 and 2012?',
             ['Peyto Glacier only', 'Place Glacier only', 'Both glaciers', 'Neither glacier'], 'Place Glacier only', record(57, 2011, **pair),
             [(f'{year} · Peyto and Place', f'{signed(peyto[year])}\u00a0m · {signed(place[year])}\u00a0m',
               record(57, year, **pair)) for year in common]),
        card('arctic', 'A square metre on Meighen Ice Cap',
             f'In 2011, Meighen Ice Cap lost the equivalent of {litres:,} litres of water per square metre. The loss for Devon Ice Cap’s northwest sector was {int(-1000 * devon)} litres per square metre.',
             'Read annual_balance in data/mass_balance.csv for IDs 16 and 39. Over one square metre, one metre of water equals 1,000 litres. Multiply each loss by 1,000. These averages describe mass change per unit area. Runoff would need a separate measurement.',
             'Meighen Ice Cap’s 2011 balance was −1.310 m of water equivalent. How much water does that loss represent per square metre?',
             ['131 litres', '683 litres', '1,000 litres', '1,310 litres'], f'{litres:,} litres', record(16, 2011, compare=39),
             [('Meighen Ice Cap · 2011', signed(meighen) + ' m of water equivalent', record(16, 2011)),
              ('Devon Ice Cap NW · 2011', signed(devon) + ' m of water equivalent', record(39, 2011)),
              ('Meighen loss ÷ Devon NW loss', f'{meighen / devon:.2f}', record(16, 2011, compare=39))])
    ]


def output(file, data, check):
    text = json.dumps(data, ensure_ascii=False, indent=2) + '\n'
    if check:
        if file.read_text(encoding='utf-8') != text:
            raise SystemExit(f'{file.name} differs from the reviewed edition')
    else:
        file.write_text(text, encoding='utf-8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    parser.add_argument('--archive', type=Path, help='Original unmodified WGMS ZIP')
    args = parser.parse_args()
    if args.archive:
        output(INPUT, extract(args.archive), args.check)
    output(OUTPUT, cards(json.loads(INPUT.read_text(encoding='utf-8'))), args.check)
