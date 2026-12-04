"""Refresh the two-coast shelf from Statistics Canada table 18-10-0245-01.

Pass the downloaded 18100245-eng.zip. The national vector is the Price Atlas
product key. Keep the no-script illustration in sync when advancing the year.
"""
import csv
import io
import json
from pathlib import Path
import sys
import zipfile

DESK = Path(__file__).resolve().parents[1] / 'v2/assets/desk.js'
REGIONS = {'Canada': 'ca', 'Nova Scotia': 'ns', 'British Columbia': 'bc'}
KEYS = {'Eggs, 1 dozen': 'eggs', 'Butter, 454 grams': 'butter',
        'Bananas, per kilogram': 'bananas', 'Milk, 2 litres': 'milk-2-litres'}


def shelf(archive, months):
    products = {}
    with zipfile.ZipFile(archive) as z, z.open('18100245.csv') as raw:
        for row in csv.DictReader(io.TextIOWrapper(raw, encoding='utf-8-sig')):
            area = REGIONS.get(row['GEO'])
            month = row['REF_DATE']
            if not area or month not in months:
                continue
            series = products.setdefault(row['Products'], {}).setdefault(area, {})
            if row['VALUE'] and row['UOM'] == 'Dollars':
                series[month] = (row['VECTOR'], float(row['VALUE']))
    result = {}
    for name, areas in sorted(products.items()):
        if any(set(areas.get(k, {})) != set(months) for k in REGIONS.values()):
            continue
        def vector(k):
            v, = {r[0] for r in areas[k].values()}
            return v
        key = KEYS.get(name, vector('ca'))
        result[key] = dict(name=name, bc=[areas['bc'][m][1] for m in months],
                           ns=[areas['ns'][m][1] for m in months], productId=vector('ca'),
                           vectors=[vector('bc'), vector('ns')])
    if not set(KEYS.values()) <= result.keys():
        raise ValueError('Check missing staples and the static example before refreshing')
    return {'eggs': result.pop('eggs'), **result}


if __name__ == '__main__':
    prefix, sep, rest = DESK.read_text().partition('const data = ')
    raw, end, suffix = rest.partition(';\n')
    data = json.loads(raw)
    data['products'] = shelf(sys.argv[1], data['months'])
    print(len(data['products']), 'complete product comparisons')
    DESK.write_text(prefix + sep + json.dumps(data, ensure_ascii=False, separators=(',', ':')) + end + suffix)
