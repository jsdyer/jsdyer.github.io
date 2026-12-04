"""Import a single Halifax Transit service day from the municipal APC table."""
import argparse
from datetime import date, datetime, timedelta, timezone
import json
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen

BASE = 'https://services2.arcgis.com/11XBiaBYA9Ep0yNJ/ArcGIS/rest/services/Transit_Automated_Passenger_Counts/FeatureServer/0'
OUT = Path(__file__).resolve().parents[1] / 'data/v2-halifax-bus.json'


def snapshot(day, numbers, source=None):
    if not numbers or not all(n.isalnum() for n in numbers):
        raise ValueError('Use alphanumeric route numbers')
    where = (f"Route_Date >= DATE '{day}' AND Route_Date < DATE '{day + timedelta(days=1)}'"
             + " AND Route_Number IN (" + ','.join(repr(n) for n in numbers) + ")")
    url = BASE + '/query?' + urlencode(dict(f='json', returnGeometry='false', where=where,
                                           outFields='*', orderByFields='Route_Number,Route_Hour'))
    if source is None:
        with urlopen(url, timeout=90) as response:
            source = json.load(response)
    if source.get('exceededTransferLimit') or 'features' not in source:
        raise ValueError('Incomplete municipal response')
    routes = {}
    for feature in source['features']:
        row = feature['attributes']
        number, direction = row['Route_Number'], row['Route_Direction']
        hour, count = row['Route_Hour'], row['Ridership_Total']
        if (datetime.fromtimestamp(row['Route_Date']/1000, timezone.utc).date() != day
                or number not in numbers or direction not in ('Ind','Oud') or hour*2 != int(hour*2)
                or not 0 <= hour < 48 or (count is not None and (not isinstance(count,int) or count < 0))):
            raise ValueError(f'Unexpected row {row}')
        route = routes.setdefault(number, dict(name=row['Route_Name'], Ind={}, Oud={}))
        key = str(int(hour*2))
        if route['name'] != row['Route_Name'] or key in route[direction]:
            raise ValueError(f'Ambiguous route or repeated interval {row}')
        route[direction][key] = count
    if set(routes) != set(numbers) or any(not r[k] for r in routes.values() for k in ('Ind','Oud')):
        raise ValueError('Review missing routes or directions')
    return dict(day=day.isoformat(), url=url, routes=routes)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('day', type=date.fromisoformat)
    parser.add_argument('routes', nargs='+')
    args = parser.parse_args()
    OUT.write_text(json.dumps(snapshot(args.day,args.routes),indent=2,ensure_ascii=False)+'\n')
