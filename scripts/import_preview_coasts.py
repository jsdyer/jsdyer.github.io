"""Prepare historical comparisons from CHS predictions and ECCC station lows."""
import argparse
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
import json
from pathlib import Path
from time import sleep
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
IWLS = 'https://api-iwls.dfo-mpo.gc.ca/api/v1/stations'
PORTS = {'00270': -3, '00490': -3, '00065': -3, '07735': -7, '07120': -7}
STATIONS = {'8202251':'Halifax', '1108395':'Vancouver', '8403505':'St. John’s',
            '7025251':'Montréal', '6158731':'Toronto', '4016699':'Regina', '2101310':'Whitehorse'}
DATES = (15, 21, 29)
YEARS = range(2021, 2026)


def tides(rows, start, series):
    samples = {}
    for r in rows:
        at = datetime.fromisoformat(r['eventDate'].replace('Z', '+00:00'))
        if (at in samples or r['timeSeriesId'] != series or r['qcFlagCode'] not in ('1','2')
                or type(r['value']) not in (int, float)):
            raise ValueError(f'Check tide sample at {at}')
        samples[at] = Decimal(str(r['value']))
    times = [start + timedelta(minutes=i*15) for i in range(97)]
    if set(times) != set(samples):
        raise ValueError('Need a complete 24 hours including both endpoints')
    values = [samples[t] for t in times]
    lo, hi = min(values), max(values)
    # Save only the relative illustration, in decimetres above this window’s low.
    levels = [int(((v-lo)*10).to_integral_value(rounding=ROUND_HALF_UP)) for v in values]
    if max(levels) > 160:
        raise ValueError('Increase the illustrated ruler before using this example')
    return dict(levels=levels, low=values.index(lo), high=values.index(hi))


def coast(get):
    result = {}
    for code, offset in PORTS.items():
        station, = get(code, IWLS+'?code='+code)
        if station['code'] != code:
            raise ValueError(code)
        series, = [s['id'] for s in station['timeSeries'] if s['code']=='wlp']
        windows = {}
        for day in DATES:
            start = datetime(2026,6,day,7,tzinfo=timezone.utc)
            end = start+timedelta(days=1)
            url = (f"{IWLS}/{station['id']}/data?time-series-code=wlp&from={start:%Y-%m-%dT%H:%M:%SZ}"
                   f"&to={end:%Y-%m-%dT%H:%M:%SZ}&resolution=FIFTEEN_MINUTES")
            windows[start.date().isoformat()] = dict(url=url, **tides(get(f'{code}-{day}',url),start,series))
        result[code] = dict(name=station['officialName'], province=station['provinceCode'], offset=offset, windows=windows)
    return result


def lows(features, station, year):
    days = [(date(year,7,1)+timedelta(days=n)).isoformat() for n in range(184)]
    observed, names = {}, set()
    for feature in features:
        p = feature['properties']
        day = p['LOCAL_DATE'][:10]
        value, flag = p['MIN_TEMPERATURE'], p['MIN_TEMPERATURE_FLAG']
        if (p['CLIMATE_IDENTIFIER'] != station or day not in days or day in observed or
                (value is not None and (type(value) not in (int,float) or not -80 <= value <= 60))):
            raise ValueError(f'Check {station} {day}')
        names.add(p['STATION_NAME'])
        observed[day] = [value,flag] if value is not None and flag in (None,'','E') else None
    if len(names)!=1 or not any(observed.values()):
        raise ValueError(f'Check station series {station} {year}')
    return dict(station=names.pop(), readings=[observed.get(d) for d in days])


def freeze(get):
    result = {}
    for code, city in STATIONS.items():
        years = {}
        for y in YEARS:
            url = ('https://api.weather.gc.ca/collections/climate-daily/items?CLIMATE_IDENTIFIER='+
                   f'{code}&datetime={y}-07-01/{y}-12-31&limit=200&f=json')
            raw = get(f'{code}-{y}',url)
            if any(link.get('rel')=='next' for link in raw.get('links',[])):
                raise ValueError('Unexpected pagination')
            years[y] = dict(url=url, **lows(raw['features'],code,y))
        result[code] = dict(city=city,years=years)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('panel',choices=['tides','freeze'])
    parser.add_argument('--cache',type=Path,help='Read previously downloaded responses by station and day or year')
    args = parser.parse_args()

    def get(name,url):
        if args.cache:
            return json.loads((args.cache/name).read_bytes())
        sleep(2.1 if args.panel=='tides' else .5)
        with urlopen(url,timeout=60) as response:
            return json.load(response)

    data = coast(get) if args.panel=='tides' else freeze(get)
    (ROOT/'data'/f'v2-{args.panel}.json').write_text(
        json.dumps(data,ensure_ascii=False,separators=(',',':'),allow_nan=False)+'\n',encoding='utf-8')


if __name__=='__main__':
    main()
