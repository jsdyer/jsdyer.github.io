"""Reconcile transport and park records within one already-downloaded document."""
from calendar import monthrange
from datetime import date, timedelta
import math
import re
from urllib.parse import parse_qs, urlsplit


def number(value):
    return type(value) in (int, float) and math.isfinite(value)


def ferries(d):
    from import_checks import count, unique
    reports = d['quarters']
    unique(q['url'] for q in reports)
    previous, total = None, 0
    for report in reports:
        day = date.fromisoformat(report['end'])
        quarter = day.year * 4 + day.month // 3
        if (day.month % 3 or day.day != monthrange(day.year, day.month)[1]
                or previous is not None and quarter != previous + 1
                or not count(report['tripPage']) or not count(report['paxPage'])
                or '08' not in report['routes']):
            return False
        previous = quarter
        for code, r in report['routes'].items():
            if (not re.fullmatch('[0-9]{2}', code) or not r['name'].strip()
                    or not number(r['trips']) or r['trips'] < 0):
                return False
            count(r['passengers'])
            capacity = count(r['capacity'])
            used, pct = r['carried'], r['utilization']
            if not capacity:
                # Route 13 carries passengers only. Blank vehicle figures are intentional.
                if code != '13' or used is not None or pct is not None:
                    return False
            elif (not number(pct) or pct < 0
                  # Car equivalents are printed as integers and percentages to one decimal.
                  or abs(count(used) - capacity * pct / 100) > 1 + capacity * .0005):
                return False
            total += 1
    return (total == count(d['count']) > 0 and d['start'] == reports[0]['end']
            and d['end'] == reports[-1]['end'])


def structure(code):
    # NS inspection PDFs and the registry pad the same structure number differently.
    prefix, digits, suffix = re.fullmatch(r'(ANN|HFX)([0-9]+)([A-Z]?)', code.strip().upper()).groups()
    return prefix, int(digits), suffix


def bridges(d):
    from import_checks import count, unique
    structures = d['bridges']
    unique(structure(b['id']) for b in structures)
    sources = {int(key) for key in d['sources']}
    if min(sources) != d['start'] or max(sources) != d['end']:
        return False
    releases, total = set(), 0
    for b in structures:
        if 'registryId' in b or 'location' in b:
            lat, lon = b['location']
            if (structure(b['id']) != structure(b['registryId'])
                    or not 42 < lat < 48 or not -67 < lon < -59):
                return False
        # Two releases can correct an inspection while retaining its level and date.
        visits = b['visits']
        if not unique((v['level'], v['date'], v['rating'], v['finalised']) for v in visits):
            return False
        for v in visits:
            day = date.fromisoformat(v['date'])
            limit = {'1': 3, '2': 9, '2v': 9}[v['level']]
            if (type(v['finalised']) is not bool or v['rating'] is not None and count(v['rating']) > limit
                    or not unique((e['release'], e['page'], e['inError']) for e in v['evidence'])):
                return False
            for e in v['evidence']:
                year = count(e['release'])
                if (year not in sources or day.year > year or not count(e['page'])
                        or e['inError'] is not None and type(e['inError']) is not bool):
                    return False
                releases.add(year)
            total += 1
    return total == count(d['count']) > 0 and sources == releases


def junctions(d):
    from import_checks import count, unique
    years = list(map(count, d['years']))
    if (not years or years != sorted(set(years)) or str(years[0]) != d['start']
            or str(years[-1]) != d['end']):
        return False
    total = 0
    # Equal street names in different municipalities are independent junctions.
    for area in (d, *d['areas'].values()):
        sites = area['sites']
        if ('example' in area and area['example'] not in sites
                or not area['locations'] or not area['locations'].keys() <= sites.keys()):
            return False
        for points in area['locations'].values():
            if not points or any(not (48 < lat < 50 and -124 < lon < -121) for lat, lon in points):
                return False
        for name, series in sites.items():
            if (not name or len(series) != len(years) or not any(pair[0] for pair in series)
                    or any(count(casualty) > count(all_crashes) for all_crashes, casualty in series)):
                return False
        total += len(sites)
    profiles = d['projectProfiles']
    unique(p['path'] for p in profiles.values())
    for name, profile in profiles.items():
        before, after = profile['pairedYears']
        if (name not in d['sites'] or name not in d['projects']
                or profile['year'] != d['projects'][name]['year']
                or before not in years or after not in years or not before < profile['year'] < after):
            return False
    return total == count(d['count']) > 0 and d['projects'].keys() <= d['sites'].keys()


def fiscal(label):
    first, last = re.fullmatch('([0-9]{4})-([0-9]{2})', label).groups()
    if (int(first) + 1) % 100 != int(last):
        raise ValueError('inconsistent fiscal label')
    return int(first)


def attendance(d):
    from import_checks import count
    years, sites = d['years'], d['sites']
    starts = [fiscal(label) for label in years]
    if (not starts or starts != list(range(starts[0], starts[-1] + 1))
            or years[0] != d['start'] or years[-1] != d['end']
            or d['coverageStart'] != years[0][:4] + '-04-01'
            or d['coverageEnd'] != str(starts[-1] + 1) + '-03-31'
            or set(years) != d['sources'].keys() or len(sites) != count(d['count'])):
        return False
    # One multi-year CSV has the same sites in every column, including blank cells.
    # Separate releases can change names, coverage and the number of sites.
    roster, by_file = {label: set() for label in years}, {}
    for name, readings in sites.items():
        if not name.strip() or not readings:
            return False
        for label, value in readings.items():
            if value not in ('Blank', 'TC', 'UR'):
                count(value)
            roster[label].add(name)
    for label, source in d['sources'].items():
        # Check dated filenames when present. Some releases cover several fiscal years.
        named = re.fullmatch(r'parks-canada-attendance-([0-9]{4}[-_][0-9]{2})'
                             r'(?:-to-([0-9]{4}[-_][0-9]{2}))?\.csv',
                             urlsplit(source).path.split('/')[-1].lower())
        if named:
            lo = fiscal(named[1].replace('_', '-'))
            hi = fiscal((named[2] or named[1]).replace('_', '-'))
            if not lo <= fiscal(label) <= hi:
                return False
        if (not source.startswith('https://') or not roster[label]
                or by_file.setdefault(source, roster[label]) != roster[label]):
            return False
    return True


def international(d):
    from import_checks import count, unique
    complete, listings = [], 0
    if (date.fromisoformat(d['checked']) < date.fromisoformat(d['exported'])
            or not d['parks'] or len(d['parks']) != count(d['count'])):
        return False
    # Parks Canada sometimes links separate camping pages from one attendance
    # series. A label and URL can be shared, so retain the original site name.
    if not d['canada']:
        return False
    for links in d['canada'].values():
        if not unique((link['site'], link['label'], link['url']) for link in links):
            return False
        for link in links:
            url = urlsplit(link['url'])
            if (not link['site'] or not link['label'] or url.scheme != 'https'
                    or url.netloc != 'parks.canada.ca'
                    or not url.path.startswith(('/pn-np/', '/lhn-nhs/', '/amnc-nmca/'))):
                return False
    for park in d['parks'].values():
        # A partial year has twelve slots with explicit gaps. Entirely missing
        # years are omitted. Only a complete April–March year can set the end.
        latest = None
        for label, months in park['months'].items():
            fiscal(label)
            if len(months) != 12 or all(x is None for x in months):
                return False
            for value in months:
                if value is not None:
                    count(value)
            if None not in months:
                latest = max(latest or label, label)
        if not latest:
            return False
        complete.append(latest)
        unique(item['id'] for item in park['listings'])
        for item in park['listings']:
            if not item['name'] or not item['kind'] or type(item['reserve']) is not bool:
                return False
            count(item['units'])
            listings += 1
    return max(complete) == d['end'] and listings == count(d['listings']) > 0


def requests(d):
    from import_checks import count, unique
    through = date.fromisoformat(d['sourceThrough'])
    periods = d['periods']
    if not unique(p['start'] for p in periods) or periods[0]['start'] != '2025-04-01':
        return False
    communities, ids = set(), []
    for p in periods:
        start, end = date.fromisoformat(p['start']), date.fromisoformat(p['end'])
        if end - start != timedelta(days=6) or not p['rows']:
            return False
        for key, category, place, when, _, days, resolved, fields, order, litter in p['rows']:
            if (not count(key) or not category or not start <= date.fromisoformat(when) <= end
                    or days is not None and (not number(days) or days < 0)
                    or type(resolved) is not bool or type(order) is not bool
                    or fields != sorted(set(fields)) or litter != sorted(set(litter))
                    or litter and 'type of litter/issue' not in {s.casefold() for s in fields}):
                return False
            ids.append(key)
            communities.add(place)
    # Last full Monday–Sunday week precedes the latest source day, even on Sunday.
    if (len(periods) != 2 or end != through - timedelta(days=through.weekday() + 1)
            or not d['communities'] or not d['communities'].keys() <= communities):
        return False
    for geo in d['communities'].values():
        if geo['type'] not in ('Polygon', 'MultiPolygon') or not geo['coordinates']:
            return False
        polygons = [geo['coordinates']] if geo['type'] == 'Polygon' else geo['coordinates']
        for polygon in polygons:
            if not polygon or any(len(ring) < 4 or ring[0] != ring[-1] for ring in polygon):
                return False
    return len(unique(ids)) == count(d['count']) > 0


def air_pair(d):
    from import_checks import count, instant, unique
    info, stations, pairs = d['catalog'], d['stations'], set()
    as_of = instant(d['asOf'])
    if d['unit'] != 'µg/m³' or info['retrieved'] != as_of.date().isoformat():
        return False
    unique(s['stationId'] for s in stations.values())
    for slug, key in [('langley', 'langleyLatest'), ('lake-major', 'lakeMajorLatest')]:
        if info[key] != instant(stations[slug]['lastSourceHour']).date().isoformat():
            return False
    for slug, station in stations.items():
        latest = instant(station['lastSourceHour'])
        through = min(as_of, latest + timedelta(hours=1)).replace(hour=0, minute=0, second=0, microsecond=0)
        if latest > as_of or instant(station['windows'][0]['endUtcExclusive']) != through:
            return False
        for w in station['windows']:
            start, end = instant(w['startUtc']), instant(w['endUtcExclusive'])
            if (start != start.replace(hour=0, minute=0, second=0, microsecond=0)
                    or end - start != timedelta(days=7)):
                return False
            # Even correctly sized arrays can belong to another station or week.
            params = parse_qs(urlsplit(w['camsRequest']).query)
            if (params['start_date'] != [start.date().isoformat()]
                    or params['end_date'] != [(end.date() - timedelta(days=1)).isoformat()]
                    or params['timezone'] != ['GMT'] or params['hourly'] != ['pm2_5']
                    or list(map(float, params['latitude'])) != [station['lat']]
                    or list(map(float, params['longitude'])) != [station['lon']]):
                return False
            observed = list(w['monitor'].values())
            if (not any(x is not None for values in observed for x in values)
                    or any(len(values) != 168 or any(x is not None and not number(x) for x in values)
                           for values in [w['cams'], *observed])):
                return False
            # Only summary differences are published when the optional model is active.
            comparison = w.get('openweather', {})
            if comparison.get('status') == 'available':
                summaries = comparison['byInstrument']
                if summaries.keys() != w['monitor'].keys():
                    return False
                for instrument, summary in summaries.items():
                    differences, days = summary['hourlyDifferences'], summary['days']
                    readings = w['monitor'][instrument]
                    if (len(differences) != 168 or len(days) != 7
                            or any(x is not None and (not number(x) or readings[i] is None)
                                   for i, x in enumerate(differences))
                            or count(summary['week']['count']) != sum(x is not None for x in differences)):
                        return False
                    for i, day in enumerate(days):
                        measured = sum(x is not None for x in differences[i * 24:i * 24 + 24])
                        if (day['date'] != (start + timedelta(days=i)).date().isoformat()
                                or measured != count(day['count'])):
                            return False
            # Count a UTC hour once per station, even across overlapping instruments.
            for i, model in enumerate(w['cams']):
                if model is not None and any(values[i] is not None for values in observed):
                    pairs.add((slug, start + timedelta(hours=i)))
    return len(pairs) == count(info['pairedHours'])


def rail(d):
    from import_checks import count, unique, digest, REGIONS, instant
    groups = d['groups']
    codes = unique(group['code'] for group in groups)
    if not {'BC', 'ON'} <= codes <= REGIONS or not digest(d['source_sha256']):
        return False
    year = re.search(r'/en-grade-crossing-inventory-(20[0-9]{2})(?:-update)?\.csv$',
                     urlsplit(d['download']).path).group(1)
    # An unchanged inventory keeps its retrieval date when the collector
    # rechecks the same URL and SHA-256 on a later day.
    if (d['edition'] != f'Transport Canada {year} inventory'
            or instant(d['checked_at']).date() < date.fromisoformat(d['retrieved'])):
        return False
    mapped, total = 0, 0
    for group in groups:
        stem = group['code'].lower()
        n = count(group['count'])
        if (not n or count(group['mapped']) > n or group['file'] != stem + '.json'
                or group['points'] != stem + '-points.json'):
            return False
        mapped += group['mapped']
        total += n
    # The importer requires at least 80% mapped overall, not in each province.
    return total == count(d['count']) and 5 * mapped >= 4 * total


ROADS = {
    '': 'https://api.open511.gov.bc.ca/events',
    'mb/': 'Manitoba_511', 'on/': 'Ontario_511', 'ab/': 'Alberta511', 'nb/': 'New_Brunswick_511',
}


def road_index(d, province):
    from import_checks import count, unique, digest, instant
    captures = d['captures']
    if (count(d['schemaVersion']) != 1 or not unique(c['file'] for c in captures)
            or len(captures) > count(d['retentionCaptures'])):
        return False
    previous, counts = None, {}
    for capture in captures:
        stamp, fingerprint = capture['capturedAt'], capture['sha256']
        at = instant(stamp)
        name = stamp.replace(':', '').replace('-', '') + '-' + fingerprint[:8] + '.json'
        source = capture['scope']['source']
        if (not digest(fingerprint) or name != capture['file'] or not source.startswith('https://')
                or previous is not None and at > previous):
            return False
        if province:
            if not urlsplit(source).path.endswith('/' + ROADS[province] + '/FeatureServer'):
                return False
        elif source != ROADS['']:
            return False
        # Identical event sets on successive checks are valid, yet their counts must match.
        n = count(capture['count'])
        if counts.setdefault(fingerprint, n) != n:
            return False
        previous = at
    return True


def washington(d):
    from import_checks import instant, count
    samples = d['samples']
    if not samples or samples[0]['checked'] != d['checked']:
        return False
    if any(len(lane) != 2 for lane in d['crossings'].values()):
        return False
    for _, _, km, _ in d['routes'].values():
        if km is not None and (not number(km) or km < 0):
            return False
    used = {'waits': set(), 'times': set()}
    previous = None
    for sample in samples:
        at = instant(sample['checked'])
        if previous is not None and at >= previous:
            return False
        previous = at
        for key, width, minimum in [('times', 3, 20), ('waits', 2, 4)]:
            readings = sample[key]
            if len(readings) < minimum:
                return False
            timed = False
            for code, values in readings.items():
                if (not code or key == 'times' and not code.isdigit() or len(values) != width
                        or any(n is not None and count(n) > 1440 for n in values[1:])):
                    return False
                stamp = values[0]
                if stamp is not None:
                    if not 1200000000 < count(stamp) < 4200000000:
                        return False
                    timed |= values[1] is not None
                used[key].add(code)
            if not timed:
                return False
    # A retired route can still be referenced by an older sample.
    return used['waits'] == d['crossings'].keys() and used['times'] == d['routes'].keys()


CHECKS = {
    'ferryrecord/data/edition.json': ('ferry report quarters, vehicle capacity and route totals', ferries),
    'bridgeledger/data/edition.json': ('bridge identifiers, inspection ratings and release evidence', bridges),
    'crossingrecord/data/edition.json': ('junctions by municipality, crash severity and project years', junctions),
    'parkvisits/data/edition.json': ('Parks Canada fiscal coverage and sites in each download', attendance),
    'parkvisits/data/international.json': ('park reporting months, complete fiscal years and facility totals',
                                          international),
    'streetworkdiary/data/requests.json': ('service weeks, request IDs and community boundaries', requests),
    'airpair/data/pairs.json': ('CAMS query locations, UTC weeks and paired station hours', air_pair),
    'railcrossings/data/index.json': ('rail crossing inventory year, provincial files and mapped totals', rail),
    'roadpulse/data/wa/archive.json': ('Washington route and crossing references across samples', washington),
    **{'roadpulse/data/' + province + 'index.json': (
        'road event source, capture order, filenames and repeated event totals',
        lambda d, key=province: road_index(d, key)) for province in ROADS},
}
