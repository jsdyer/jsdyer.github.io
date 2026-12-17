"""Cross-check download summaries with the files actually used by the browser."""
from collections import Counter
from datetime import date, datetime
from hashlib import sha256
import json
import math
import re


def numeric(n):
    return type(n) in (float, int) and math.isfinite(n)


def atlas(status, index):
    from import_checks import count, unique
    captures = index['captures']
    if not unique(c['id'] for c in captures):
        return False
    for row in captures:
        at = datetime.fromisoformat(row['at'].replace('Z', '+00:00'))
        if (at.strftime('%Y-%m-%dT%H%MZ') != row['id']
                or row['file'] != 'runs/' + row['id'] + '.json'
                or not count(row['targets'])
                or not count(row['left_country']) <= count(row['eligible']) <= count(row['traces'])):
            return False
    latest = max(captures, key=lambda r: r['at'])
    return (latest['at'] == status['last_success'] and count(status['targets']) == latest['targets']
            and count(status['traces']) == latest['traces'] > 0)


def feeds(status, archive):
    from import_checks import count, unique
    checked = archive['checked_at']
    sources = archive['captures']
    # Only sites with at least one published headline appear in the menu.
    selected = sum(bool(row['items']) for row in sources.values())
    if not selected or selected != count(status['sites']) or checked[:10] != status['checked_at']:
        return False
    unavailable = total = 0
    published = ''
    for source in sources.values():
        items = source['items']
        last = source['last_success_at']
        if source['checked_at'] != checked or len(unique(i['url'] for i in items)) != len(items):
            return False
        if source['status'] == 'unavailable':
            unavailable += 1
            if (items and not last) or (last and last > checked):
                return False
        elif source['status'] != 'ok' or last != checked or not items:
            return False
        total += len(items)
        for item in items:
            published = max(published, item['published'])
    return (unavailable == count(status['unavailable']) < len(sources)
            and total == count(status['headlines'])
            and (published[:10] or None) == status['latest_publisher_date'])


def packages(status, data):
    from import_checks import count, unique
    repos = unique(r['id'] for r in data['repositories'])
    projects = data['projects']
    config = data['config']
    # Use the collector's serialization, including whitespace and the final LF.
    encoded = (json.dumps(data, ensure_ascii=False, indent=2) + '\n').encode()
    return (len(repos) == count(status['repository_count']) > 0
            and len(projects) == count(status['count']) > 0
            and data['checked_at'] == status['checked_at']
            and unique(config['default_projects']) <= projects.keys()
            and unique(config['default_repositories']) <= repos
            and all(key == p['project'] and all(r['repo'] in repos for r in p['packages'])
                    for key, p in projects.items())
            and sha256(encoded).hexdigest() == status['sha256'])


def market(status, data):
    from import_checks import count, digest, unique
    rows = data['records']
    windows = data['definitions'].keys()
    # A source spelling with trailing whitespace can add an input row while
    # contributing a different sales window to the same canonical extension.
    if (not windows or not digest(data['source_sha256']) or status['checked_at'] != data['checked_at']
            or not count(data['source_rows']) >= count(status['extensions']) == len(rows)
            or not unique(row['extension'].strip().casefold() for row in rows)
            or not unique(row['slug'] for row in rows)):
        return False
    for row in rows:
        if row['periods'].keys() != windows:
            return False
        for v in row['periods'].values():
            n = count(v['sale_count'])
            total, avg, high = v['price_sum'], v['price_avg'], v['price_max']
            if not all(numeric(x) and x >= 0 for x in (total, avg, high)):
                return False
            if n == 0:
                if total or avg or high:
                    return False
            elif not high <= total <= high * n or abs(total / n - avg) > 0.00501:
                return False
    return True


def trademarks(status, data):
    from import_checks import count, unique
    records = data['records']
    numbers = unique(r['number'] for r in records)
    if not numbers or count(status['record_count']) != len(numbers) or status['checked_at'] != data['checked_at']:
        return False
    for row in records:
        # Older CIPO records can lack a filing date. Never coerce padded IDs to integers.
        dates = [date.fromisoformat(row[k]) for k in ('filed', 'advertised', 'registered') if row[k]]
        if not row['number'].isdigit() or not row['name'].strip() or dates != sorted(dates):
            return False
    return True


def fee(value):
    if isinstance(value, list):
        value, flag = value
        if not flag.strip():
            raise ValueError('Missing tuition qualifier')
    if type(value) is int and value >= 0:
        return True
    if value is None or isinstance(value, str) and value.strip():
        return False
    raise ValueError('Unexpected tuition value')


def tuition(status, data):
    from import_checks import count
    domestic, comparison = data['tuition'], data['comparison']
    if (comparison.keys() != {'Undergraduate', 'Graduate'}
            or any(data[k] != status[k] for k in ('checked_at', 'revenue_checked_at'))
            or len(domestic) != count(status['tuition_fields'])
            or len(data['earnings']) != count(status['graduate_fields'])
            or len(data['revenue']) != count(status['revenue_areas'])):
        return False
    total = pairs = 0
    places = set()
    # Domestic field fees come from table 37-10-0003. The all-field
    # comparison uses 37-10-0045, whose independent totals can differ.
    all_fields = 'Total, field of study'
    for field, areas in domestic.items():
        places.update(areas)
        for place, years in areas.items():
            for year, value in years.items():
                total += fee(value)
                if field.strip() != all_fields and comparison['Undergraduate'][field.strip()][place][year][0] != value:
                    return False
    for level in comparison.values():
        if all_fields not in level:
            return False
        for areas in level.values():
            for years in areas.values():
                for year, (local, foreign) in years.items():
                    start, end = year.split('/')
                    if int(start) + 1 != int(end):
                        return False
                    pairs += all((fee(local), fee(foreign)))
    return (len(places) == count(status['tuition_places']) and total == count(status['tuition_values']) > 0
            and pairs == count(status['international_pairs']) > 0)


def rebates(status, data):
    from import_checks import count, REGIONS, unique
    programs = data['programs']
    ids = unique(row['id'] for row in programs)
    if (not ids or not len(ids) == count(data['count']) == count(status['count'])
            or status['edition'] != data['updatedAt'] or not data['changes'].keys() <= ids):
        return False
    if data['changes'] or data['removed']:
        if date.fromisoformat(data['comparedWith']) > date.fromisoformat(data['updatedAt']):
            return False
    for changes in data['changes'].values():
        if not changes:
            return False
        for label, values in changes.items():
            if label == 'New listing':
                if values != [] or len(changes) != 1:
                    return False
            elif not isinstance(values, list) or len(values) != 2 or values[0] == values[1]:
                return False
    return all(row['url'] == 'https://rebatehub.ca/rebates/' + row['id']
               and bool(row['jurisdictions']) and set(row['jurisdictions']) <= REGIONS | {'CA'}
               for row in programs)


def places(status, rows):
    from import_checks import count, REGIONS, unique
    # Many Canadian places share a name even within the same province.
    ids = unique((r['p'], r['n'], r['lat'], r['lon']) for r in rows)
    return (len(ids) == count(status['place_count']) > 0
            and all(r['p'] in REGIONS and r['n'].strip() and numeric(r['lat']) and numeric(r['lon'])
                    and 41 <= r['lat'] <= 84 and -142 <= r['lon'] <= -52 and count(r['population']) >= 0
                    for r in rows))


def rotation(status, data):
    if any(data[k] != status[k] for k in ('first', 'last', 'checked')):
        return False
    days = (date.fromisoformat(data['last']) - date.fromisoformat(data['first'])).days + 1
    return (days == len(data['offset']) == len(data['error']) > 0
            and all(type(v) is int for v in data['offset'])
            and all(type(e) is int and e >= 0 for e in data['error']))


def streets(index, rows):
    from import_checks import count, unique
    if not unique(r['id'] for r in rows) or len(rows) != count(index['count']):
        return False
    sources = Counter(r['sourceId'] for r in rows)
    for row in rows:
        source = row['sourceId']
        if source and sources[source] == 1:
            if row['id'] != source:
                return False
        elif not re.fullmatch(re.escape(source or 'place') + '-[0-9a-f]{16}', row['id']):
            return False
    return (index['types'] == sorted({r['type'] for r in rows})
            and all(index[key] == sorted({v for r in rows for v in r[key]}) for key in ('boroughs', 'topics')))


def cases(status, rows):
    from import_checks import count, digest, unique
    ids = unique(r['signature'] for r in rows)
    dates = [date.fromisoformat(r['date']) for r in rows]
    return (len(ids) == count(status['record_count']) > 0 and all(map(digest, ids))
            and min(dates) == date.fromisoformat(status['first_entry_date'])
            and max(dates) == date.fromisoformat(status['latest_entry_date'])
            and all(r['name'].strip() and r['links'] for r in rows))


def locks(status, route):
    from import_checks import count, unique
    stops, bridges = route['stops'], route['bridges']
    ids = unique(r['id'] for r in stops)
    if (len(ids) != count(status['stations']) or len(bridges) != count(status['bridges'])
            or route['default_stop'] not in ids or not unique(route['featured']) <= ids
            or any(route[k] != status[k] for k in ('retrieved_at', 'source_modified'))):
        return False
    # Lock 33 and the Scugog bridges have their own branch chainage.
    for rows in (stops, bridges):
        previous = {True: 0, False: 0}
        for row in rows:
            branch, km = row['branch'], row['km']
            if type(branch) is not bool or not numeric(km) or km < previous[branch]:
                return False
            previous[branch] = km
    return (all(r['id'] == r['number'].replace('/', '-') for r in stops)
            and all(b['clearance'] is None or numeric(b['clearance']) and b['clearance'] > 0 for b in bridges))


CHECKS = {}
COMPANIONS = {
    'atlas-canada/data/status.json': ('atlas-canada/data/index.json',
                                      'capture IDs, trace counts and eligible paths', atlas),
    'feedharbour/data/small-web-status.json': ('feedharbour/data/small-web.json',
                                               'feed IDs, headline counts and retained captures', feeds),
    'distropilot/data/status.json': ('distropilot/data/catalogue.json',
                                     'package catalogue checksum and repository links', packages),
    'domainalmanac/data/status.json': ('domainalmanac/data/market.json',
                                       'extension names, sale counts, averages and highs by period', market),
    'trademarktrail/data/status.json': ('trademarktrail/data/compare.json',
                                        'trademark application numbers, dates and record totals', trademarks),
    'tuitiontrail/data/status.json': ('tuitiontrail/data/edition.json',
                                      'tuition by subject, geography and year and paired fees', tuition),
    'rebateroutes/data/rebate-status.json': ('rebateroutes/data/rebatehub.json',
                                             'program links, jurisdictions and change references', rebates),
    'plantatlas/data/metadata.json': ('plantatlas/data/places.json',
                                     'place identities, locations and population fields', places),
    'measuredhere/data/rotation-check.json': ('measuredhere/data/rotation.json',
                                              'daily rotation and uncertainty series including leap days', rotation),
    'streetnamesakes/data/index.json': ('streetnamesakes/data/records.json',
                                        'municipal namesake IDs, boroughs, themes and types', streets),
    'fineprintledger/data/status.json': ('fineprintledger/data/index.json',
                                         'case signatures, record count and first and last dates', cases),
    'lockprofile/data/status.json': ('lockprofile/data/route.json',
                                     'lock IDs, branch distances and bridge count', locks),
}
