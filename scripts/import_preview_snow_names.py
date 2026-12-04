"""Refresh two fixed historical Explorer extracts. No network during site builds."""
import argparse
import calendar
import json
from pathlib import Path
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
MONTHS = [
    ('St. John’s', '8403505', '2020-01'), ('Halifax', '8202250', '2004-02'),
    ('Halifax', '8202251', '2015-03'), ('Halifax', '8202251', '2024-02'),
    ('Montréal', '7025250', '1971-03'), ('Toronto', '6158733', '1999-01'),
    ('Vancouver', '1108447', '2008-12'), ('Whitehorse', '2101300', '2011-03'),
]
AREAS = ['nova-scotia', 'british-columbia', 'ontario', 'canada']


def snow(cache):
    results = []
    for city, station, month in MONTHS:
        days = calendar.monthrange(*map(int, month.split('-')))[1]
        url = ('https://api.weather.gc.ca/collections/climate-daily/items?CLIMATE_IDENTIFIER=' +
               station + '&datetime=' + month + '-01/' + month + f'-{days}&limit=31&f=json')
        if cache:
            body = (cache / f'snow-{station}-{month}.json').read_bytes()
        else:
            with urlopen(url, timeout=40) as response:
                body = response.read()
        rows, names = {}, set()
        for feature in json.loads(body)['features']:
            p = feature['properties']
            day = p['LOCAL_DAY']
            value, flag = p['SNOW_ON_GROUND'], p['SNOW_ON_GROUND_FLAG']
            if (p['CLIMATE_IDENTIFIER'] != station or p['LOCAL_DATE'][:10] != f'{month}-{day:02}'
                    or day in rows or flag not in (None, '', 'T', 'E', 'M')
                    or (value is not None and (type(value) not in (int,float) or not 0 <= value <= 230))):
                raise ValueError(f'Check {station} {month} {day}')
            rows[day] = [value, flag]
            names.add(p['STATION_NAME'])
        if len(names) != 1 or set(rows) != set(range(1,days+1)) or not any(
                v is not None and f in (None, '', 'E') for v,f in rows.values()):
            raise ValueError(f'Incomplete dates or readings in {url}')
        results.append(dict(city=city, station=station, name=names.pop(), month=month, url=url,
                            days=[rows[i] for i in sorted(rows)]))
    return results


def names(web):
    meta = json.loads((web / 'data/index.json').read_text())
    sources = {s['id']:s for s in json.loads((web / 'config.json').read_text())['sources']}
    result = {}
    for area in AREAS:
        s = sources[area]
        ranges = [meta['coverage'][area + '/' + sex] for sex in 'FM']
        start, end = min(r[0] for r in ranges), max(r[1] for r in ranges)
        result[area] = dict(label=s['label'], source=s['source'], url=s['url'], also=s.get('also'),
                            licence=s['licenseUrl'], note=s['note'], start=start, end=end,
                            years={year:dict(F=[],M=[]) for year in range(start,end+1)})
    for path in sorted((web / 'data/names').glob('*.json')):
        for name, groups in json.loads(path.read_text()).items():
            for key, rows in groups.items():
                area, sex = key.split('/')
                if area not in result:
                    continue
                for year, count, rank, *_ in rows:
                    if rank and rank <= 5:
                        if type(count) is not int or count < 1 or rank < 1:
                            raise ValueError(f'Check {name} {year}')
                        result[area]['years'][year][sex].append([name.title(), count, rank])
    for region in result.values():
        for year, series in region['years'].items():
            for rows in series.values():
                rows.sort(key=lambda r:(r[2],r[0]))
                if rows and (any(r[2] != 1 + sum(x[1]>r[1] for x in rows) for r in rows)):
                    raise ValueError(f'Check ranks in {region["label"]} {year}')
    return dict(checked=meta['checked_at'][:10], areas=result)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('exhibit', choices=['snow','classroom'])
    parser.add_argument('--cache',type=Path)
    parser.add_argument('--web',type=Path)
    args = parser.parse_args()
    if args.exhibit == 'classroom' and not args.web:
        parser.error('Supply --web pointing to the Name Waves web directory')
    data = snow(args.cache) if args.exhibit == 'snow' else names(args.web)
    (ROOT / 'data' / f'v2-{args.exhibit}.json').write_text(
        json.dumps(data, ensure_ascii=False, separators=(',', ':'), allow_nan=False)+'\n')
