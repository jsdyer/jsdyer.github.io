"""Reconcile displayed rows with the metadata from the corresponding publication."""
from collections import Counter
from datetime import date, datetime
from hashlib import sha256
import re


def number(v):
    if type(v) is not int or v < 0:
        raise ValueError('Expected a count')
    return v


def checksum(v):
    return bool(re.fullmatch('[0-9a-f]{64}', v))


def winters(d, history):
    routes, source = history['routes'], history['source']
    if (not routes or len(routes) != number(d['routes']) or not checksum(source['sha256'])
            or source['issued'] != d['issued']):
        return False
    years = set(next(iter(routes.values()))['seasons'])
    dated = 0
    for route in routes.values():
        if not route['name'] or route['seasons'].keys() != years:
            return False
        for y, (start, end, days, flag) in route['seasons'].items():
            year = int(y)
            if start is None:
                if (end is not None or days is not None or
                        (flag != 'missing' and flag not in {'marker:' + k for k in source['marker_notes']})):
                    return False
                continue
            a, b = date.fromisoformat(start), date.fromisoformat(end)
            if not date(year, 7, 1) <= a <= b < date(year+1, 7, 1):
                expected = 'outside-season'
            else:
                expected = 'recorded' if (b-a).days == days else 'duration-differs'
            if type(days) is not int or flag != expected:
                return False
            dated += 1
    return (0 < dated == number(d['dated_records'])
            and len(routes)*len(years) == number(d['route_seasons']))


def elevators(d, listing):
    # Distinct outages can have the same unit and starting minute. Never
    # collapse them or swap conflicting dates reported in the source.
    fields = ('street city postal installation start end days reason elevators floors installed '
              'interval major control').split()
    rows = listing['rows']
    if (not rows or listing['fields'] != fields or len(rows) != number(d['count'])
            or not checksum(d['sha256']) or any(listing[k] != d[k] for k in ('count','sha256','checked_at','source'))):
        return False
    for row in rows:
        if len(row) != len(fields) or not row[3] or not row[7]:
            return False
        for stamp in row[4:6]:
            datetime.fromisoformat(stamp)
        number(row[6])
    return True


def register(d, editions):
    if (not editions or number(d['editions']) != len(editions) or d['files'] != editions[-1]['files']
            or not 0 <= number(d['dated']) <= number(d['targets']) <= number(d['count'])):
        return False
    prior = set()
    last = None
    for ed in editions:
        stamp = datetime.fromisoformat(ed['observed'])
        files = ed['files']
        if (not files or not prior.issubset(files) or not checksum(ed['source_sha256'])
                or last is not None and stamp <= last):
            return False
        for year, path in files.items():
            if not re.fullmatch('[0-9]{4}', year) or not re.fullmatch('years/'+year+'-[a-f0-9]{16}\\.json', path):
                return False
        prior, last = set(files), stamp
    first = number(d['first'])
    return min(map(int, prior)) == first and len(prior) == max(map(int, prior))-first+1


def banks(d, rows):
    # The register has both identical public names and repeated names
    # in different classes. Its unit is a row, not a distinct name.
    classes = {'Banks','Loan Companies','Trust Companies','Foreign Bank Representative Offices'}
    return (checksum(d['sha256']) and 0 < len(rows) == number(d['count'])
            and {r['group'] for r in rows} == classes
            and all(r['name'].strip() and r['industry'].strip() and isinstance(r['trade'], str) for r in rows))


def permits(d, rows):
    if (not checksum(d['sha256']) or not 0 < len(rows) == number(d['count']) < 50000
            or date.fromisoformat(d['updated']) > datetime.fromisoformat(d['checked_at']).date()):
        return False
    # Address and town can be unreported. A repeated row may represent a second permit.
    for name, category, status, street, town in rows:
        if not (name.strip() and category.strip() and status in {'Active','Awaiting Application'}
                and isinstance(town, str) and isinstance(street, str)):
            return False
    return True


def petitions(d, index):
    items = index['items']
    if not items or len(items) != number(d['records']) or len({r['id'] for r in items}) != len(items):
        return False
    for r in items:
        if not re.fullmatch('e-[0-9]+',r['id']) or date.fromisoformat(r['opened']) > date.fromisoformat(r['deadline']):
            return False
        history = r['history']
        last = None
        for day, total in history:
            number(total)
            current = date.fromisoformat(day)
            if last and current < last:
                return False
            last = current
        # Corrections can lower counts and two captures can share one UTC day.
        # The House can omit signatures from its regional breakdown.
        if (not history or history[-1] != [r['checked'][:10], number(r['total'])]
                or sum(number(n) for n in r['regions'].values()) > r['total']):
            return False
    return True


def mergers(d, rows):
    # The two source tables have different date precision. Replay the
    # disambiguator within each report rather than merging names across years.
    seen = Counter()
    if not rows or len(rows) != number(d['records']) or {r['source'] for r in rows} != {0, 1}:
        return False
    for r in rows:
        start, end = r['start'], r['end']
        if number(r['source']) == 1:
            if start or len(end) != 7:
                return False
            date.fromisoformat(end+'-01')
        else:
            date.fromisoformat(start)
            if end:
                date.fromisoformat(end)
        fingerprint = '|'.join((r['parties'],start or end,r['industry']))
        key = sha256(fingerprint.encode()).hexdigest()[:14]
        seen[r['source'], key] += 1
        if r['id'] != key+'-'+str(seen[r['source'],key]):
            return False
    return len({r['id'] for r in rows}) == len(rows)


def outages(d, doc):
    # Archived events are still searchable. Only events seen in the current
    # source edition are counted in the headline.
    edition = doc['version']
    datetime.strptime(edition,'%Y%m%d%H%M%S')
    events = doc['events']
    if edition != d['edition'] or len({v['id'] for v in events}) != len(events):
        return False
    for v in events:
        at = None
        for stamp, estimate in v['history']:
            instant = datetime.strptime(stamp,'%Y%m%d%H%M%S')
            if estimate:
                datetime.fromisoformat(estimate)
            if at and instant <= at:
                return False
            at = instant
        if not at or not stamp <= v['last'] <= edition or not re.fullmatch('[a-f0-9]{16}',v['id']):
            return False
        number(v['customers'])
    return sum(v['last']==edition for v in events) == number(d['records'])


def prizes(d, rows):
    keys = {(r['id'],number(r['year']),r['field']) for r in rows}
    years = [r['year'] for r in rows]
    return (0 < len(keys) == len(rows) == number(d['records'])
            and len({r['id'] for r in rows}) == number(d['count'])
            and min(years) == number(d['first']) and max(years) == number(d['last'])
            and all(r['id'].isdigit() and r['field'] and r['name'] for r in rows))


COMPANIONS = {
    slug+'/data/status.json': (slug+'/data/'+path, label, check)
    for slug, path, label, check in [
        ('winterroadcalendar','history.json','winter road seasons, opening dates and reported duration flags',winters),
        ('elevatordiary','outages.json','outage file edition, column order and installation records',elevators),
        ('crtcfile','editions.json','CRTC file years, retained editions and decision coverage',register),
        ('bankfamily','institutions.json','institution row count, classes and trade name fields',banks),
        ('foodlicence','premises.json','permit rows, licence status and provincial export limit',permits),
        ('petitionpulse','index.json','petition numbers, regional subtotals and latest saved signatures',petitions),
        ('mergerdiary','index.json','review identifiers, archive months and individual report dates',mergers),
        ('powerreturn','index.json','outage histories and events present in the current edition',outages),
        ('prizepaths','awards.json','distinct laureates, award identities and year coverage',prizes),
    ]
}
