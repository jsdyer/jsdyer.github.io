"""Match scheduled summary files to the published rows used by each tool."""
from datetime import date
import math
import re
from urllib.parse import parse_qs, urlsplit


def number(value):
    return type(value) in (int, float) and math.isfinite(value) and value >= 0


def pregrants(status, doc):
    from import_checks import count, digest, unique
    rows = doc['rows']
    if (status['date'] != doc['updated'] or doc['workbook'] != status['source']
            or status['retrieved_at'] != doc['retrieved_at']
            or not digest(doc['sha256']) or status['sha256'] != doc['sha256']
            or not len(rows) == count(status['count']) == count(doc['count']) > 0):
        return False
    # CIPO's queue order can differ from row order. A missing fee date,
    # title or applicant is permitted even for a valid queue position.
    unique(row[0] for row in rows)
    positions = unique(count(row[5]) for row in rows)
    edition = date.fromisoformat(doc['updated'])
    return (max(positions) == len(rows)
            and all(re.fullmatch(r'[0-9]{7}', ident) and isinstance(title, str)
                    and (day == '' or date.fromisoformat(day) <= edition)
                    for ident, title, applicant, ipc, day, position, stage in rows))


def lights(status, doc):
    from import_checks import count, unique
    rows = doc['lights']
    sections = doc['sections']
    if (status['retrieved'] != doc['retrieved']
            or not len(unique(row['id'] for row in rows)) == count(status['lights']) > 0
            or len(sections) != count(status['sections'])):
        return False
    for row in rows:
        if (not row['name'].strip() or row['section'] not in sections
                or not number(row['lat']) or row['lat'] > 90
                or type(row['lon']) not in (float, int) or not -180 <= row['lon'] < 0):
            return False
        # Only explicit sequences can be reconciled against a published cycle.
        if 'durations' in row:
            seq = row['durations']
            if (not seq or not all(number(t) and t for t in seq)
                    or not number(row['period']) or not math.isclose(sum(seq), row['period'], abs_tol=.01)):
                return False
    return True


def federal(status, doc):
    from import_checks import count, instant, unique
    rows = doc['records']
    stamp = instant(status['checked_at'])
    if status['checked_at'] != doc['checked_at'] or len(rows) != count(status['count']):
        return False
    unique((r['department'], r['listed_url'].lower()) for r in rows)
    departments = {'eccc', 'ssc-spc', 'statcan', 'tbs-sct', 'tc'}
    if not departments <= {r['department'] for r in rows}:
        return False
    public = False
    for row in rows:
        if (not row['name'].strip() or not row['listed_url'].startswith('https://github.com/')
                or row.get('listing_state', 'resolved') not in {'resolved', 'unavailable', 'different_id'}):
            return False
        if row['status'] == 'public':
            public = True
            if row['last_public'] != status['checked_at']:
                return False
        elif row['status'] != 'unavailable':
            return False
        # A missing repo can retain a last-known identity. A renamed repo can
        # remain public even when the old listed name has a different owner.
        fields = {'current_url', 'archived', 'provider_id', 'last_public', 'previous_urls'}
        if row['status'] == 'public' or fields.intersection(row):
            if (not count(row['provider_id']) or type(row['archived']) is not bool
                    or instant(row['last_public']) > stamp or not row['current_url'].startswith('https://github.com/')
                    or row['current_url'] in unique(row['previous_urls'])):
                return False
    return public


def openings(status, doc):
    from import_checks import count, unique
    if (any(doc[k] != status[k] for k in ('edition', 'checked_at', 'count'))
            or len(doc['counties']) < 2):
        return False
    total = 0
    for county, rows in doc['counties'].items():
        if not county.strip() or not unique(row['area'].strip() for row in rows):
            return False
        for row in rows:
            n = count(row['count'])
            if not n or any(sum(count(v) for v in row[k].values()) != n
                            for k in ('commodities', 'types', 'ratings')):
                return False
            total += n
    return total == count(doc['count']) == count(status['count'])


def shops(status, rows):
    from import_checks import count, unique
    if not len(unique(row['id'] for row in rows)) == count(status['count']) > 0:
        return False
    for row in rows:
        if (not row['name'].strip() or not row['menu'].startswith('https://')
                or not all(count(row['prices'][size]) for size in ('entry', 'medium', 'large'))
                or not all(count(item['cents']) for item in row['sauces'])):
            return False
        week = row['week']
        if week is not None:
            if not isinstance(week, list) or len(week) != 7:
                return False
            for window in week:
                if window is None:
                    continue
                start, end = window
                if count(start) >= 1440 or (end is not None and not start < count(end) <= start + 1440):
                    return False
    return date.fromisoformat(status['verified']) == min(date.fromisoformat(r['checked']) for r in rows)


def crossing(status, doc):
    from import_checks import count
    # Hidden Water's linked case study is a separate download from its map.
    layers = {'design': 11, 'assessment': 15, 'habitat': 3, 'completion': 1}
    if (count(doc['id']) != 1474 or doc['retrieved'] != status['crossing_retrieved']
            or layers.keys() != doc['stages'].keys()):
        return False
    for key, item in doc['stages'].items():
        url = urlsplit(item['source'])
        if (url.hostname != 'delivery.maps.gov.bc.ca' or not url.path.endswith(f'/MapServer/{layers[key]}/query')
                or parse_qs(url.query).get('where') != ['STREAM_CROSSING_ID=1474']):
            return False
        if item['date'] is not None:
            date.fromisoformat(item['date'])
    completed = doc['stages']['completion']
    return (bool(doc['stages']['design']['CROSSING_FIX_DESC'].strip())
            and bool(doc['stages']['assessment']['BARRIER_RESULT_DESCRIPTION'].strip())
            and number(completed['REMEDIATION_COST']) and bool(completed['STREAM_NAME'].strip())
            and number(doc['stages']['habitat']['HABCONF_VERIFIED_HABITAT_LEN']))


def calendar(status, doc):
    from import_checks import unique
    if any(doc[k] != status[k] for k in ('start', 'end', 'version', 'retrieved')):
        return False
    start, end = date.fromisoformat(doc['start']), date.fromisoformat(doc['end'])
    days, events = doc['calendar'], doc['events']
    if not events or len(days) != (end - start).days + 1:
        return False
    used = set()
    for day, services in days.items():
        when = date.fromisoformat(day)
        if when.isoformat() != day or not start <= when <= end or not isinstance(services, list):
            return False
        used.update(unique(services))
    # GTFS can retain trips for service outside the current calendar.
    return bool(used) and used <= events.keys()


def transfers(status, doc):
    from import_checks import count, unique
    labels = doc['labels']
    if (not calendar(status, doc) or not unique(tuple(row) for row in labels)
            or len({row[1] for row in labels}) != count(status['routes'])):
        return False
    directions = set()
    for hub, route, destination, bay, role in labels:
        if not hub.strip() or not route.strip() or not bay.strip() or role not in ('in', 'out'):
            return False
        if route == '555':
            directions.add((hub, role))
    if not {(hub, role) for hub in ('Carvolth', 'Lougheed') for role in ('in', 'out')} <= directions:
        return False
    used = set()
    for events in doc['events'].values():
        if not events:
            return False
        for key, times in events.items():
            if not times or times != sorted({count(t) for t in times}):
                return False
            used.add(key)
    return used == {str(i) for i in range(len(labels))}


def crossings(status, doc):
    from import_checks import count, unique
    if not calendar(status, doc):
        return False
    terminals = set()
    for events in doc['events'].values():
        if not events or events != sorted(events):
            return False
        unique((start, origin) for start, end, origin in events)
        for start, end, origin in events:
            # GTFS times after midnight can exceed 1,440 minutes.
            if count(start) >= count(end):
                return False
            terminals.add(origin)
    return terminals == {'Waterfront', 'Lonsdale Quay'}


def profile(status, doc, source):
    from import_checks import count
    years = doc['years']
    edition = str(count(doc['edition']))
    if (not years or years != sorted({count(y) for y in years})
            or (str(years[0]), str(years[-1])) != (status['start'], status['end'])
            or status['edition'] != edition or edition != status['end']
            or status['retrieved'] != doc['retrieved']
            or f'tspr{edition}_{source}_' not in doc['source'].lower()):
        return False
    seen = set()
    for key, entries in doc['entries'].items():
        year, season, day = key.split('|')
        if not season.strip() or not day.strip() or not entries:
            return False
        seen.add(year)
    return seen == set(map(str, years))


def passenger_hours(status, doc):
    from import_checks import count
    if not profile(status, doc, 'seabus'):
        return False
    total = 0
    for group in doc['entries'].values():
        if group.keys() != {'Northbound', 'Southbound'}:
            return False
        for hours in group.values():
            if not hours or any(not re.fullmatch(r'([0-9]|1[0-9]|2[0-3])', h)
                                or (v is not None and not number(v)) for h, v in hours.items()):
                return False
            total += len(hours)
    return total == count(status['records'])


def route_loads(status, doc):
    from import_checks import count
    if (not profile(status, doc, 'bus_peakload') or doc['annual'].keys() != set(map(str, doc['years']))
            or f"tspr{status['edition']}_bus_yearline.csv" not in doc['annual_source'].lower()):
        return False
    for routes in doc['annual'].values():
        if not routes:
            return False
        for route, pair in routes.items():
            if (not route.strip() or len(pair) != 2 or pair == [None, None]
                    or any(v is not None and not number(v) for v in pair)):
                return False
    low = high = 0
    for routes in doc['entries'].values():
        for route, group in routes.items():
            if not route.strip() or not group or not group.keys() <= {'WEST', 'EAST', 'NORTH', 'SOUTH'}:
                return False
            for pair in group.values():
                if len(pair) != 2 or any(v is not None and not number(v) for v in pair):
                    return False
                # A blank report and an absent peak both encode as null. Each
                # direction exists because at least one slot was in the source.
                low += max(1, sum(v is not None for v in pair))
                high += 2
    return low <= count(status['records']) <= high


CHECKS = {}
COMPANIONS = {
    'patentattic/manifest.json': ('patentattic/pregrants.json', 'CIPO workbook identity, application IDs and queue positions', pregrants),
    'lightkeeper/data-status.json': ('lightkeeper/data/lights.json', 'light IDs, section references, positions and flash cycles', lights),
    'lostcode/data/federal-status.json': ('lostcode/data/federal.json', 'departmental listings, repository identities and last public observations', federal),
    'coalbelow/data/openings-status.json': ('coalbelow/data/openings.json', 'mine openings by county, location, type, rating and commodity', openings),
    'donairafterdark/data/status.json': ('donairafterdark/data/shops.json', 'shop IDs, menu prices, opening hours and oldest review', shops),
    'hiddenwater/data/status.json': ('hiddenwater/data/crossing.json', 'crossing 1474 case study only, stage IDs and source layers', crossing),
    'transferwindow/data/status.json': ('transferwindow/data/schedule.json', 'GTFS calendar, route labels, transfer times and Route 555 directions', transfers),
    'ferrycountss/seabusclock/data/status.json': ('ferrycountss/seabusclock/data/schedule.json', 'GTFS calendar, sailing times and both terminals', crossings),
    'ferrycountss/data/seabus-status.json': ('ferrycountss/data/seabus.json', 'SeaBus passenger hours by year, season, day and direction', passenger_hours),
    'ferrycountss/seabusclock/data/seabus-status.json': ('ferrycountss/seabusclock/data/seabus.json', 'SeaBus passenger hours by year, season, day and direction', passenger_hours),
    'routemirror/data/loads-status.json': ('routemirror/data/loads.json', 'annual and directional route years, peak slots and count bounds', route_loads),
}
