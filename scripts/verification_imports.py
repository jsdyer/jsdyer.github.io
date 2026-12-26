"""Compare source accounting with the files used in earlier visitor-facing repairs.

The monitor fetches only the fixed public paths listed below. These rules
never publish downloaded details, GPS points, material names or well numbers.
"""
from datetime import date, datetime, timedelta
from hashlib import sha256
import json
import math
import re
from zoneinfo import ZoneInfo


# Pins cover canonical JSON, independent of object key order. Reconcile
# changed assets against the official source before updating a value.
CARD_EDITION = 'dd375c63bf5da2edbadef2bb2427632eb85edf48b7d4802d87c17646901892e4'
MEAL_BACKUP = '2f39c6888b850f5ddf90ade304f327d2cda9f366932d007ef548e8538678af25'
MATERIAL_CODES = '60468c0477fe5a123230d915a7cdcc7538f7ddeadd3d11b64f145f5605f3dc0c'
NS_CROSSINGS = '9b5e622e2591a9251635502ba2b910b901139720ec34ffc155a06b99c55f587d'


def fingerprint(value):
    data = json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(',', ':'), allow_nan=False)
    return sha256(data.encode()).hexdigest()


def camping(status, parks):
    """Rebuild park and equipment totals from the all-months comparison file."""
    from import_checks import count
    quality = status['quality']
    accepted, rejected = quality['includedByEquipment'], quality['excludedByReason']
    if (set(parks) != set(status['parks']) or set(accepted) != {'Tent', 'RV'}
            or set(rejected) != {'notCampsite', 'unclassifiedEquipment', 'badDateOrNights',
                                 'missingPark', 'createdAfterArrival', 'noOvernightStay'}
            or count(quality['multiTentMarkedRV']) > count(accepted['Tent'])
            or sum(map(count, accepted.values())) != count(status['count'])
            or status['count'] + sum(map(count, rejected.values())) != count(status['sourceRows'])):
        return False
    # Independently audited 2011–24 edition. A broad equipment flag used to
    # put 50,081 multi-tent bookings into RV, preserving every grand total.
    if (status['years'] == list(range(2011, 2025)) and status['sourceRows'] == 523822
            and (accepted != {'Tent': 259893, 'RV': 247034} or quality['multiTentMarkedRV'] != 50081)):
        return False
    totals = {'Tent': 0, 'RV': 0}
    for cells in parks.values():
        parts = {}
        for key, values in cells.items():
            n, low, median, high, *bins = map(count, values)
            if not n or len(bins) != 5 or sum(bins) != n or not low <= median <= high:
                return False
            # The quartile is the first value reaching the requested rank.
            for rank, days in enumerate((low, median, high), 1):
                i = sum(days >= start for start in (1, 8, 31, 91))
                if not 4 * sum(bins[:i]) < rank * n <= 4 * sum(bins[:i+1]):
                    return False
            parts[key] = bins
        if 'all/all' not in cells:
            return False
        # A missing subgroup is valid when no reservation qualified.
        zeros = [0]*5
        gear, days = ('Tent', 'RV', 'all'), ('weekday', 'weekend', 'all')
        if not parts.keys() <= {f'{g}/{d}' for g in gear for d in days}:
            return False
        for kit in gear:
            work, weekend, all_days = [parts.get(f'{kit}/{day}', zeros) for day in days]
            if list(map(sum, zip(work, weekend))) != all_days:
                return False
            if kit != 'all':
                totals[kit] += sum(all_days)
        for day in days:
            tents, rvs, all_gear = [parts.get(f'{kit}/{day}', zeros) for kit in gear]
            if list(map(sum, zip(tents, rvs))) != all_gear:
                return False
    return totals == accepted


def alberta_wells(meta):
    from import_checks import count, digest, unique
    date.fromisoformat(meta['retrieved'])
    n, hashes = meta['counts'], meta['sha256']
    wells, reports, published = count(n['wells']), count(n['reports']), count(n['published_rows'])
    size = count(meta['chunk'])
    # IDs use integer offsets into this reviewed material dictionary. Reordering
    # the names can relabel every layer without changing a single row count.
    if (size != 10000 or wells < 450000 or reports < 450000
            or count(n['material_rows']) < 2600000
            or n['material_rows'] != published + count(n.get('invalid_bottoms', 0))
            or count(n.get('invalid_dates', 0)) > reports
            or not 200000 <= count(n['with_depth']) <= min(wells, reports)
            or not 200000 <= count(n['with_layers']) <= min(wells, reports, published)
            or fingerprint(meta['materials']) != MATERIAL_CODES
            or len(hashes) != (wells + size - 1)//size + 1):
        return False
    expected = {'index.json.gz'} | {f'{i}.json.gz' for i in range(len(hashes)-1)}
    return hashes.keys() == expected and all(map(digest, unique(hashes.values())))


def well_logs(status, rows):
    from import_checks import count, unique
    ids = unique((r['province'], r['id']) for r in rows)
    if len(ids) != count(status['count']) or {p for p, _ in ids} != {'BC', 'NS', 'ON'}:
        return False
    total = 0
    for r in rows:
        if not r['id'].strip() or not r['place'].strip() or not r['layers']:
            return False
        previous = 0
        for top, bottom, material, *notes in r['layers']:
            if (not all(type(v) in (float, int) and math.isfinite(v) for v in (top, bottom))
                    or not previous <= top < bottom or not material.strip() or len(notes) > 1):
                return False
            previous = top  # Real strata can overlap. Do not infer continuity.
            total += 1
    return total == count(status['intervals'])


def ontario_logs(status, rows):
    from import_checks import unique
    expected = unique((area['township'], code) for area in status['coverage'] for code in area['selected_ids'])
    return expected == unique((r['place'], r['id']) for r in rows if r['province'] == 'ON')


def ns_crossings(_bc, data):
    # These three fixed disclosures contain legitimate discrepancies. Preserve
    # both series, published units and missing cells. The independent BC
    # quarter probe cannot catch changes to this separate NS comparison.
    date.fromisoformat(data['retrieved'])
    return fingerprint({k: v for k, v in data.items() if k != 'retrieved'}) == NS_CROSSINGS


def gps(window, saved):
    from import_checks import count
    start, end = count(window['start']), count(window['end'])
    return (0 < start <= end < start + 86400 and end <= saved.timestamp()
            and count(window['matched']) <= count(window['eligible']))


def positions(status, index):
    from import_checks import count, instant
    providers = {r['name']: r for r in status['collection']['providers']}
    window = providers['TransLink · Metro Vancouver']['gps']
    checked = instant(status['collection']['checked_at'])
    saved = instant(index['checked'])
    if ('sample' not in providers['Halifax'] or not gps(window, checked)
            or not gps(index['coverage'], checked) or index['coverage'] != window
            or not 0 < count(index['first']) <= saved.timestamp() <= checked.timestamp()):
        return False
    # A valid empty sample can leave earlier visits online. Distinct matched
    # trips in a window are a different unit from the rolling stop history.
    return (0 < count(index['stops']) <= sum(map(count, index['routes'].values())) <= 500000
            and all(re.fullmatch('[A-Z0-9]+', route) and n for route, n in index['routes'].items()))


NETWORKS = {
    'halifax': ('America/Halifax', 'https://gtfs.halifax.ca/static/google_transit.zip'),
    'laval': ('America/Montreal', 'https://www.stlaval.ca/datas/opendata/GTF_STL.zip'),
    'translink': ('Etc/GMT+7', 'https://gtfs-static.translink.ca/gtfs/google_transit.zip'),
}


def network(book, agency):
    """A green collector receipt does not establish that a rider can find a stop."""
    from import_checks import digest, instant, unique
    zone_name, url = NETWORKS[agency]
    zone = ZoneInfo(zone_name)
    checked = instant(book['checked'])
    days = book['days']
    first = datetime.combine(date.fromisoformat(days[0]), datetime.min.time(), zone)
    end = first + timedelta(days=len(days))
    if (book['source'] != url or book['timezone'] != zone_name or not digest(book['sha256'])
            or not book['version'] or not 1 <= len(days) <= 22 or not first <= checked < end
            or days != [(first.date()+timedelta(days=i)).isoformat() for i in range(len(days))]
            or book['bounds'] != [int(first.timestamp()), int(end.timestamp())]):
        return False
    lines = set()
    for stop, (code, name, routes) in book['stops'].items():
        if not stop or not code.strip() or not name.strip() or not routes:
            return False
        lines.update(unique(routes))
    if not lines or lines != book['routes'].keys():
        return False
    if agency == 'translink':
        return True
    if agency == 'halifax' and book['sources'] != {
            'trips': 'https://gtfs.halifax.ca/realtime/TripUpdate/TripUpdates.pb',
            'vehicles': 'https://gtfs.halifax.ca/realtime/Vehicle/VehiclePositions.pb'}:
        return False
    saved = instant(book['snapshot'])
    if (book['agency'] != agency or not 0 <= (saved - checked).total_seconds() < 26*3600
            or not gps(book['coverage'], saved)
            or ('gps' in book['examples']) != bool(book['coverage']['matched'])):
        return False
    for line, direction, stop in book['examples'].values():
        if not direction or line not in book['stops'][stop][2]:
            return False
    return True


def laval(status, book):
    from import_checks import digest, instant
    saved = instant(status['checked'])
    if not network(book, 'laval') or instant(book['snapshot']) != saved:
        return False
    feeds = {'alerts': 'ServiceAlerts', 'trips': 'TripUpdates', 'vehicles': 'VehiculePositions'}
    for kind, name in feeds.items():
        src = book['sources'][kind]
        captured = instant(src['captured'])
        if (src['url'] != 'https://apps.stl.laval.qc.ca/googlefeedtempsreel/v2/' + name + '.pb'
                or not digest(src['sha256']) or not 0 <= (saved - captured).total_seconds() <= 300
                or not -60 <= (captured - instant(src['issued'])).total_seconds() <= 300):
            return False
    stamp = int(instant(book['sources']['vehicles']['captured']).timestamp())
    return book['coverage']['start'] == stamp == book['coverage']['end']


def translink(status, book):
    from import_checks import instant
    return network(book, 'translink') and instant(status['translink']) == instant(book['checked'])


# A one-cell revision can change a historical answer with no change to
# counts, date range or filenames. These files are deliberate fixed editions.
CHECKS = {
    'cardchronicle/data/sets.json': ('MTGJSON set dates, sizes and previews against the reviewed edition',
        lambda d: fingerprint(d) == CARD_EDITION),
    'priceatlas/mealreceipt/backup.json': ('saved Statistics Canada prices and package units against the reviewed backup',
        lambda d: fingerprint(d) == MEAL_BACKUP),
    'welllayers/data/ab/edition.json': ('Alberta log exclusions, material codes and chunk manifest', alberta_wells),
    'transitreceipt/data/world/halifax/index.json': ('Halifax timetable, route links and GPS window', lambda d: network(d, 'halifax')),
}

COMPANIONS = {
    'campcalendar/data/status.json': ('campcalendar/data/month-0.json',
        'equipment totals, excluded bookings, park groups, quartiles and lead-time bands', camping),
    'ferryrecord/data/edition.json': ('ferryrecord/data/ns-operations.json',
        'Nova Scotia traffic, funding and unit cost records against their reviewed fingerprint', ns_crossings),
    'welllayers/data/status.json': ('welllayers/data/logs.json',
        'provincial log IDs and material intervals', well_logs),
    'welllayers/data/ontario-status.json': ('welllayers/data/logs.json',
        'selected Ontario well IDs by township against the published logs', ontario_logs),
    'transitreceipt/data/status.json': ('transitreceipt/data/world/positions/index.json',
        'TransLink GPS counts, collection window and route history', positions),
    'transitreceipt/data/schedule-status.json': ('transitreceipt/data/world/translink/index.json',
        'TransLink timetable edition and boarding stop routes', translink),
    'transitreceipt/data/laval-status.json': ('transitreceipt/data/world/laval/index.json',
        'Laval timetable, stop links, GPS and feed observation dates', laval),
}
