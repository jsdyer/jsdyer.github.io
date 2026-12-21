"""Recreate the Newfoundland Radio Shack price comparison. By Jeffrey Dyer.

Python 3.10+, standard library. Run in an empty directory. Reads two pinned
CoolCode datasets and the latest Statistics Canada monthly CPI ZIP (~16 MB).
To use a local copy put 18100004-eng.zip in the working directory.
Writes radio-shack.csv and computer-budgets.csv. Add --scans to verify both
Memorial University DAI issue files against the editions read (~70 MB).
The PDF digests check editions. Check the right page of the Lewisporte
flyer (PDF 41) and top of Gander section C, p. 3 (PDF 25) visually for prices.

CPI data adapted from Statistics Canada table 18-10-0004-01 (2002=100,
all-items, unadjusted), under https://www.statcan.gc.ca/en/reference/licence
"""
import argparse
import csv
from decimal import Decimal as D, ROUND_HALF_UP
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from urllib.request import Request, urlopen
from zipfile import ZipFile

RAW = 'https://raw.githubusercontent.com/jsdyer/'
STORE = RAW + 'retrocomputerstore/ecb5bc283639f6c5b468ddf6144e180bf190136c/web/data/machines.json'
BASKET = RAW + 'inflation-basket/82609ec18f1fe757d3f0493e01916ae0b6ee9cf1/web/data/dollars.json'
CPI = 'https://www150.statcan.gc.ca/n1/tbl/csv/18100004-eng.zip'
DAI = 'https://dai.mun.ca/pdfs/'
ISSUES = {
    '1983-05-18': (DAI + 'lewispilot/Pilot19830518.pdf#page=41',
                   'd65f9a6331991721ecd3c5223090364ac9c2be42c1ba550c3573da931a96018d'),
    '1985-11-06': (DAI + 'ganderbeacon/GanderBeacon19851106.pdf#page=25',
                   '36cd02d47519ae14170384fae9dd0bd6f69690b1cb8d87d187ddb247a1ff7c35')
}
# Catalogue numbers and prices were read from the scans. The two unkeyed
# lines come from the smaller print below the 8K model in 1983.
AD = [
    ('1983-05-18', '26-3801', 'Model 100 8K', '1099.00', 'm83'),
    ('1983-05-18', '26-3802', 'Model 100 24K', '1399.00', ''),
    ('1983-05-18', '26-3816', '8K RAM kit before installation', '150.00', ''),
    ('1985-11-06', '26-3801', 'Model 100 8K', '399.00', 'm85'),
    ('1985-11-06', '26-3802', 'Model 100 24K', '699.00', 'm24'),
    ('1985-11-06', '26-3134', 'Colour Computer 2 16K Standard BASIC', '89.95', 'cc2'),
    ('1985-11-06', '26-3136', 'Colour Computer 2 16K Extended BASIC', '99.95', 'cc2e')
]


def get(url):
    if url == CPI and Path('18100004-eng.zip').is_file():
        return Path('18100004-eng.zip').read_bytes()
    request = Request(url, headers={'User-Agent':'CoolCode.ca historical CPI check (https://coolcode.ca/)'})
    with urlopen(request, timeout=120) as response:
        return response.read()


def write(name, rows):
    with Path(name).open('w', newline='', encoding='utf-8') as out:
        csv.writer(out, lineterminator='\n').writerows(rows)


def index_values(basket):
    names = [n for n in basket['regions'] if ',' not in n]
    vectors = {basket['latest_month'][n]['vector']: n for n in names}
    series = {n: {} for n in names}
    with ZipFile(BytesIO(get(CPI))) as z, z.open('18100004.csv') as f:
        header = next(csv.reader([next(f).decode('utf-8-sig')]))
        for line in f:
            if line[:5] not in (b'"1983', b'"1985') or b'"All-items","2002=100"' not in line:
                continue
            row = dict(zip(header, next(csv.reader([line.decode()]))))
            region = vectors.get(row['VECTOR'])
            if region:
                date = row['REF_DATE']
                assert row['GEO'] == region and date not in series[region]
                series[region][date] = D(row['VALUE'])
    assert len(series) == 11
    for region, data in series.items():
        a, b = [sum(data[f'{y}-{m:02}'] for m in range(1, 13)) for y in ('1983', '1985')]
        for year, total in [('1983', a), ('1985', b)]:
            row = basket['annual'][region][year]
            assert row['months'] == 12 and abs(row['index'] - float(total / 12)) < 1e-10
        # Ratios of the sums equal ratios of the means, with no early rounding.
        yield region, 'annual', a, b
        yield region, 'May to November', data['1983-05'], data['1985-11']


def main(scans):
    if scans:
        for url, expected in ISSUES.values():
            assert sha256(get(url.split('#')[0])).hexdigest() == expected
    machines = {d['id']: d for d in json.loads(get(STORE))}
    prices = [('issue_date', 'catalogue_number', 'product', 'cad', 'store_id', 'scan')]
    for date, code, product, amount, key in AD:
        url = ISSUES[date][0]
        if key:
            item = machines[key]
            price, source = item['prices']['CAD']
            assert not item['approx'] and str(item['year']) == date[:4]
            assert D(str(price)) == D(amount) and source == url
        prices.append((date, code, product, amount, key, url))
    small, large, kit, newer, bigger, std, ext = (D(r[3]) for r in AD)
    assert large - small == bigger - newer == 2 * kit == 300
    assert large - bigger == small - newer == 700
    pair = newer + bigger
    assert pair == small - 1
    rows = [('geography', 'vector', 'period', 'cpi_sum_1983', 'cpi_sum_1985',
             'months_per_year', 'budget_cad', 'standard_total_cad', 'standard_left_cad',
             'extended_total_cad', 'extended_left_cad')]
    basket = json.loads(get(BASKET))
    for region, period, start, end in index_values(basket):
        budget = (small * end / start).quantize(D('.01'), rounding=ROUND_HALF_UP)
        rows.append((region, basket['latest_month'][region]['vector'], period, start, end,
                     12 if period == 'annual' else 1, budget, pair+std, budget-pair-std,
                     pair+ext, budget-pair-ext))
    for period in ('annual', 'May to November'):
        provinces = [r for r in rows[1:] if r[0] != 'Canada' and r[2] == period]
        print(period, 'provinces covering standard or extended', *(sum(r[k] >= 0 for r in provinces) for k in (8, 10)))
    write('radio-shack.csv', prices)
    write('computer-budgets.csv', rows)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--scans', action='store_true')
    main(parser.parse_args().scans)
