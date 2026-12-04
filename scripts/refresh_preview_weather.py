"""Save one complete ECCC calendar month for the preview's newer station pairs."""
import argparse
import calendar
import datetime as dt
import json
from pathlib import Path
import re
from urllib.parse import urlencode
from urllib.request import urlopen

TEMPLATE = Path(__file__).resolve().parents[1] / 'templates/v2-weather.html'


def retrieve(station, field, start, end):
    query = urlencode(dict(CLIMATE_IDENTIFIER=station, datetime=f'{start}/{end}', limit=31, f='json'))
    with urlopen('https://api.weather.gc.ca/collections/climate-daily/items?' + query, timeout=45) as response:
        rows = json.load(response)['features']
    readings = {}
    for row in rows:
        data = row['properties']
        date = data['LOCAL_DATE'][:10]
        if data['CLIMATE_IDENTIFIER'] != station or not start <= date <= end or date in readings:
            raise ValueError('Unexpected record ' + row['id'])
        readings[date] = [data[field], data[field + '_FLAG'] or '']
    if not any(value is not None for value, _ in readings.values()):
        raise ValueError(f'No {field} measurements for {station}')
    return dict(sorted(readings.items()))


def refresh(month):
    start = dt.date.fromisoformat(month + '-01')
    end = start.replace(day=calendar.monthrange(start.year, start.month)[1])
    today = dt.datetime.now(dt.timezone.utc).date()
    if end >= today:
        raise ValueError('Choose a completed month')
    source = TEMPLATE.read_text()
    match = re.search(r'id="wx-recent">(.*?)</script>', source)
    pairs = json.loads(match[1])
    for pair in pairs:
        for station in pair['stations']:
            station['readings'] = retrieve(station['id'], pair['field'], str(start), str(end))
        def magnitude(day):
            date = str(start.replace(day=day))
            return sum(st['readings'].get(date, [None])[0] or 0 for st in pair['stations'])
        pair.update(start=str(start), end=str(end), retrieved=str(today),
                    focus=max(range(1, end.day + 1), key=magnitude))
    payload = json.dumps(pairs, separators=(',', ':')).replace('<', r'\u003c')
    TEMPLATE.write_text(source[:match.start(1)] + payload + source[match.end(1):])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('month', help='YYYY-MM')
    refresh(parser.parse_args().month)
