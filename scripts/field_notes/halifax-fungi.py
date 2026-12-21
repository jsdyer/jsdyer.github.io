"""By Jeffrey Dyer. Recreate halifax-fungi.csv in the current directory with Python 3.10+.
python3 halifax-fungi.py          # Fixed CoolCode editions + archived aggregate overlap
python3 halifax-fungi.py --live   # Also recheck ECCC and both iNaturalist project joins
No packages required. Live records and project boundaries may change.
Only publish aggregates. Never infer more precise locations or missing dates.

Data Source: Environment and Climate Change Canada. Contains information licenced
under the Data Server End-use Licence of Environment and Climate Change Canada.
https://eccc-msc.github.io/open-data/en/licence/
iNaturalist observations by their respective contributors. Follow the individual
records in Mushroom Calendar for credits and terms (CC0, CC BY or CC BY-NC).
https://coolcode.ca/mushroomcalendar/?area=halifax&month=9
"""
import argparse
from collections import Counter, defaultdict
import csv
from decimal import Decimal
from hashlib import sha256
import json
from urllib.request import Request, urlopen

ROOT = 'https://raw.githubusercontent.com/jsdyer/'
FUNGI = ROOT + 'mushroomcalendar/db0c2f54ed4444c038ee4042470ad4de1d591275/data/current.json'
RAIN = ROOT + 'rainbarrel/0370c4ad8d35835934ccc9ac193c429da508c01d/web/rain-2026-12-18.json'
WEATHER = ('https://api.weather.gc.ca/collections/climate-daily/items?f=json&LOCAL_YEAR={}'
           '&CLIMATE_IDENTIFIER=8202251&limit=366&properties=CLIMATE_IDENTIFIER,'
           'STATION_NAME,PROVINCE_CODE,LOCAL_DATE,TOTAL_RAIN,TOTAL_RAIN_FLAG,STN_ID')
PROJECT = ('https://api.inaturalist.org/v1/observations?project_id={}&taxon_id=47170'
           '&quality_grade=research&per_page=200&order_by=id&order=asc')
# Counts of IDs matching the corresponding Dal Biodiversity Day project in September.
# Freeze just the totals and dates, not user identities or coordinates.
DAL = Counter({'2024-09-27': 57, '2025-09-23': 1})


def fetch(url, digest=None):
    with urlopen(Request(url, headers={'User-Agent': 'CoolCode.ca Halifax field note'}), timeout=110) as f:
        raw = f.read()
    if digest and sha256(raw).hexdigest() != digest:
        raise ValueError('Input edition changed')
    return json.loads(raw)


def crosscheck(rain, eligible):
    observed = {}
    for year in (2024, 2025):
        data = fetch(WEATHER.format(year))
        assert len(data['features']) == data['numberMatched'] == data['numberReturned']
        for feature in data['features']:
            props = feature['properties']
            stamp = props['LOCAL_DATE'][:10]
            if stamp in rain:
                assert props['CLIMATE_IDENTIFIER'] == '8202251' and stamp not in observed
                flag = props['TOTAL_RAIN_FLAG']
                assert flag in (None, 'T')
                observed[stamp] = 'T' if flag == 'T' else props['TOTAL_RAIN']
    assert observed == rain, 'Compare ECCC data to Rain Barrel'
    matched = Counter()
    for year, project in [(2024, 213193), (2025, 260921)]:
        query = PROJECT.format(project) + f'&d1={year}-09-01&d2={year}-09-30'
        data = fetch(query)
        assert len(data['results']) == data['total_results'] <= 200
        records = {str(r['id']): r for r in data['results']}
        assert len(records) == data['total_results']
        for key in records.keys() & eligible.keys():
            stamp = eligible[key]['date']
            assert records[key]['observed_on'] == stamp and stamp.startswith(f'{year}-09')
            matched[stamp] += 1
        print(year, len(records), 'Dal project records,', len(records.keys() & eligible.keys()), 'matched')
    assert matched == DAL, 'Compare live iNaturalist project matches to archived counts'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--live', action='store_true')
    args = parser.parse_args()
    m = fetch(FUNGI, '3f7c2a651d6520bde89d3497fe2972b5c6907ba4474943ad78f315036bfa74e0')
    r = fetch(RAIN, 'bed06ed4e8309c17610b81119d1a381b43e133f50365e248550e295ef1183df9')
    station, = [s for s in r['stations'] if s['id'] == '8202251']
    rain = {}
    for name, month in sorted(station['months'].items()):
        if name[:4] in ('2024', '2025') and None not in month:
            rain.update({f'{name}-{i:02}': mm for i, mm in enumerate(month, 1)})
    assert len(rain) == 276 and not any(s.startswith('2025-06') for s in rain)
    halifax = [x for x in m['records'] if x['area'] == 'halifax'
               and not x['captive'] and x['quality'] == 'research']
    assert sum(x['date'] == '2024-09' for x in halifax) == 1
    eligible = {x['id']: x for x in halifax if x['date'] in rain}
    assert len(eligible) == 231
    if args.live:
        crosscheck(rain, eligible)
    records = defaultdict(list)
    for x in eligible.values():
        records[x['date']].append(x)
    measured = {k: Decimal('0' if v == 'T' else str(v)) for k, v in rain.items()}
    focus = '2024-09-27'
    assert len({x['observer'] for x in records[focus]}) == 54
    for month, total, n, peak, days in [('2024-09', '91.4', 81, 62, 13), ('2025-09', '37.6', 40, 5, 17)]:
        dates = [k for k in rain if k.startswith(month)]
        counts = [len(records[d]) for d in dates]
        assert len(dates) == 30 and sum(measured[d] for d in dates) == Decimal(total)
        assert (sum(counts), max(counts), sum(x > 0 for x in counts)) == (n, peak, days)
        print(month, total, 'mm,', n, 'records,', n - peak, 'after dropping one busiest day')
    for wet, expected in [(True, (93, 118, 60, 36)), (False, (183, 113, 113, 63))]:
        dates = [k for k, v in measured.items() if (v > 0) == wet]
        n = sum(len(records[d]) for d in dates)
        without = n - sum(DAL[d] for d in dates)
        assert (len(dates), n, without, sum(bool(records[d]) for d in dates)) == expected
        print('Positive rain' if wet else 'Zero or trace', len(dates), 'days,',
              n, 'records,', without, 'after excluding Dal project matches')
    with open('halifax-fungi.csv', 'w', newline='', encoding='utf-8') as out:
        writer = csv.writer(out, lineterminator='\n')
        writer.writerow(['date', 'station', 'rain_mm', 'rain_flag', 'fungi_records',
                         'observer_accounts', 'dal_september_matches', 'records_without_matches'])
        for d in rain:
            n = len(records[d])
            writer.writerow([d, '8202251', measured[d], 'T' if rain[d] == 'T' else '', n,
                             len({x['observer'] for x in records[d]}), DAL[d], n - DAL[d]])


if __name__ == '__main__':
    main()
