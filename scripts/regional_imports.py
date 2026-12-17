"""Reconcile regional records, source identities and published histories in memory."""
from calendar import monthrange
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
import math
import re
from unicodedata import normalize
from urllib.parse import parse_qs, urlsplit
from zoneinfo import ZoneInfo


def number(value):
    return type(value) in (int, float) and math.isfinite(value)


def months(labels, first, last):
    from import_checks import month_index
    return (bool(labels) and labels[0] == first and labels[-1] == last
            and all(month_index(label) == month_index(first) + i for i, label in enumerate(labels)))


def toronto_events(d):
    from import_checks import count, instant
    stamp = instant(d['checked_at'])
    first = stamp.astimezone(ZoneInfo('America/Toronto')).date()
    return (date.fromisoformat(d['first']) == first
            and date.fromisoformat(d['last']) == first + timedelta(days=29)
            and (d['source_modified'] is None or instant(d['source_modified']) <= stamp)
            and count(d['count']) > 0 and count(d['ambiguous_rows']) >= 0)


def civic_events(d):
    from import_checks import count, instant
    sources = d['sources']
    # A city can be refreshed independently. Report the older successful check.
    return ({'whitehorse-civic', 'edmonton-civic'} <= sources.keys()
            and min(instant(r['checked_at']) for r in sources.values()) == instant(d['checked_at'])
            and all(count(r['count']) >= 0 for r in sources.values()))


def schedule(d):
    from import_checks import count, unique
    shows = d['shows'] + d['unconfirmedShows']
    unique(r['id'] for r in shows)
    for show in shows:
        if show['station'] not in d['stations'] or not show['slots']:
            return False
        # A Sunday slot is day zero, and a show can end after midnight.
        starts = set()
        for slot in show['slots']:
            for k in ('start', 'end'):
                if not re.fullmatch(r'(?:[01][0-9]|2[0-3]):[0-5][0-9]', slot[k]):
                    return False
            if not slot['days'] or slot['start'] == slot['end']:
                return False
            for day in slot['days']:
                key = (count(day), slot['start'])
                if day > 6 or key in starts:
                    return False
                starts.add(key)
    return bool(d['shows'])


def episodes(d):
    from import_checks import instant, unique
    retrieved = date.fromisoformat(d['retrieved'])
    rows = d['episodes']
    unique((r['feed'], r['url']) for r in rows)
    counts = Counter(r['feed'] for r in rows)
    # A feed can contain fewer than fifteen items but must contribute at least one.
    return (bool(counts) and counts.keys() == d['feeds'].keys() and max(counts.values()) <= 15
            and all(instant(r['published']).date() <= retrieved for r in rows)
            and rows == sorted(rows, key=lambda r: (r['published'], r['url']), reverse=True))


def recordings(d):
    from import_checks import count, unique
    rows = d['recordings']
    if not unique((count(r['reel']), count(r['number']), r['cue']) for r in rows):
        return False
    for row in rows:
        link = urlsplit(row['url'])
        if (link.netloc != urlsplit(d['source']).netloc
                or not re.fullmatch(r'[0-9]{2}:[0-5][0-9]:[0-5][0-9]', row['cue'])
                or parse_qs(link.query) != {'Search': [str(row['reel'])], 't': [row['cue']]}):
            return False
    return True


def landings(d):
    from import_checks import count, unique
    rows = d['rows']
    unique((count(r['year']), r['region']) for r in rows)
    years = defaultdict(dict)
    for r in rows:
        years[r['year']][r['region']] = r
        for field in ('kg', 'cad'):
            status = field + 'Status'
            if r[field] is None:
                if r[status] not in ('withheld', 'unreported'):
                    return False
            elif status in r or count(r[field]) < 0:
                return False
    if not years or len(years) != max(years) - min(years) + 1:
        return False
    if str(min(years)) != d['firstYear'] or str(max(years)) != d['lastYear']:
        return False
    atlantic = {'New Brunswick', 'Newfoundland and Labrador', 'Nova Scotia', 'Prince Edward Island', 'Quebec'}
    for regions in years.values():
        for whole, parts in (('Atlantic', atlantic), ('Canada', {'Atlantic', 'British Columbia'})):
            for field in ('kg', 'cad'):
                reported = regions[whole][field]
                values = [regions[p][field] for p in parts]
                # DFO withholds some provincial cells. Never derive them by subtraction.
                # The published dollar amounts are rounded independently.
                tolerance = (len(parts) + 1) // 2 if field == 'cad' else 0
                if None not in values and reported is not None and abs(reported - sum(values)) > tolerance:
                    return False
    return True


def ferry(d):
    from import_checks import count
    latest = date.fromisoformat(d['sourceLatest'])
    after = latest.replace(day=1)
    # The last partial source month is deliberately omitted.
    return (date.fromisoformat(d['start']) == after.replace(year=after.year - 1)
            and date.fromisoformat(d['end']) == after - timedelta(days=1)
            and latest <= date.fromisoformat(d['retrieved'])
            and {'FerryDH', 'FerryHD', 'FerryWH', 'FerryHW'} <= d['routes'].keys()
            and count(d['records']) > 0 and count(d['missing']) >= 0 and count(d['boardings']) >= 0)


def snow(d):
    from import_checks import count
    return (0 < count(d['manual']) + count(d['automated']) == count(d['count']) <= count(d['readings'])
            and date.fromisoformat(d['latest']) <= date.fromisoformat(d['retrieved']))


def spills(d):
    from import_checks import count, unique
    rows = d['records']
    if len(unique(r['key'] for r in rows)) != count(d['count']) or not rows:
        return False
    for r in rows:
        label = ' '.join(r[k] for k in ('name', 'date', 'place', 'province'))
        plain = normalize('NFKD', label).encode('ascii', 'ignore').decode().lower()
        if (re.sub('[^a-z0-9]+', '-', plain).strip('-') != r['key']
                or r['place'] != r['description'][0] or not r['claims']
                or date.fromisoformat(r['date']).year > count(d['end'])):
            return False
        # One incident can have several claims, including rows continuing on the next page.
        page = count(r['page'])
        for claim in r['claims']:
            if count(claim['page']) < page or not claim['submission'] or not claim['decision']:
                return False
            page = claim['page']
    return True


def price(value):
    return number(value) and value > 0


def price_table(t):
    from import_checks import count, digest, month_index, unique
    if t['frequency'] not in ('monthly', 'annual') or not t['packages']:
        return False
    if 'id' in t:
        code = t['id']
        if (parse_qs(urlsplit(t['source']).query).get('pid') != [code + '01']
                or not t['archive'].endswith('/' + code + '-eng.zip') or not digest(t['archiveSha256'])):
            return False
    labels, used, vectors, total = set(), set(), [], 0
    for region in t['regions'].values():
        periods, values = region['periods'], region['values']
        # Year Book figures are selective benchmarks. Northern scanner series start later.
        if (not periods or sorted(unique(periods)) != periods or values.keys() != t['packages'].keys()
                or (t['frequency'] == 'monthly' and not all(month_index(p) for p in periods))
                or (t['frequency'] == 'annual' and not all(re.fullmatch('[0-9]{4}', p) for p in periods))):
            return False
        labels.update(periods)
        for key, cells in values.items():
            if len(cells) != len(periods):
                return False
            for period, value in zip(periods, cells):
                if value is None:
                    continue
                if not price(value):
                    return False
                total += 1
                used.add((period, key))
        if 'id' in t:
            codes = region['vectors']
            if (not codes.keys() <= values.keys()
                    or any(k not in codes and any(cells) for k, cells in values.items())):
                return False
            vectors.extend(codes.values())
    if 'references' in t:
        cited = {(p, k) for p, refs in t['references'].items() for k in refs}
        if cited != used:
            return False
    unique(vectors)
    return (total == count(t['count']) > 0 and min(labels) == t['start'] and max(labels) == t['end']
            and all(re.fullmatch('v[0-9]+', code) for code in vectors))


def pantry(d):
    from import_checks import count
    years = list(map(count, d['years']))
    if not years or years[0] != count(d['start']) or any(b != a + 1 for a, b in zip(years, years[1:])):
        return False
    for item in d['items'].values():
        values = item['prices']
        if values.keys() != set(map(str, years)) or not all(map(price, values.values())):
            return False
    tables = d['tables']
    scanner = tables['scanner']
    return (bool(d['items']) and all(map(price_table, tables.values()))
            and (d['recentStart'], d['recentEnd']) == (scanner['start'], scanner['end'])
            and count(d['end']) == int(scanner['end'][:4])
            and len(d['items']) * len(years) + sum(t['count'] for t in tables.values()) == count(d['count']))


def coffee(d):
    from import_checks import digest, month_index, unique
    regions, rows = d['regions'], d['rows']
    keys = unique(r['key'] for r in regions)
    unique(r['vector'] for r in regions)
    if (not keys or not months([r['month'] for r in rows], d['start'], d['end'])
            or keys | {'usd', 'fx'} != d['latestBySource'].keys()
            or len(unique(s['url'] for s in d['sources'])) != 3
            or not all(digest(s['sha256']) for s in d['sources'])):
        return False
    for key, last in d['latestBySource'].items():
        # One province can stop reporting before the end of the shared table.
        if key in ('usd', 'fx') and last < d['end']:
            return False
        for row in rows:
            value = row[key]
            if (value is not None and (not price(value) or row['month'] > last)
                    or row['month'] == last and value is None):
                return False
        month_index(last)
    for row in rows:
        if row.keys() != keys | {'month', 'usd', 'fx', 'cad'}:
            return False
        if None in (row['usd'], row['fx']):
            if row['cad'] is not None:
                return False
        elif not price(row['cad']) or not math.isclose(row['cad'], row['usd'] * row['fx'], rel_tol=1e-12):
            return False
    return True


def international(d):
    from import_checks import digest, unique
    periods, products = d['months'], d['products']
    if (not months(periods, d['start'], d['end']) or not products
            or not {'bls-series', 'bls-food', 'mm23.csv'} <= d['sources'].keys()
            or not all(digest(s['sha256']) for s in d['sources'].values())):
        return False
    for country, pattern in (('us', 'APU0000[A-Z0-9]+'), ('uk', '[A-Z0-9]{4}')):
        unique(r[country + 'Code'] for r in products.values())
        for item in products.values():
            values = item[country]
            if (not re.fullmatch(pattern, item[country + 'Code'])
                    or len(values) != len(periods) or values[-1] is None
                    or not price(item[country + 'Size']) or not price(item['caSize'])
                    or any(v is not None and not price(v) for v in values)):
                return False
    # The ONS changed its egg series in February 2022.
    if 'eggs' in products:
        eggs = products['eggs']
        if (eggs['ukBefore'], eggs['change'], eggs['ukCode']) != ('CZNU', '2022-02', 'J428'):
            return False
    return True


def shops(d):
    from import_checks import count, unique
    keys = unique(tuple(r[k] for k in ('city', 'edition', 'address', 'name', 'trade')) for r in d['rows'])
    links = {}
    for r in d['rows']:
        page = r['page']
        ref = (r['city'], r['edition'], page)
        if links.setdefault(r['source'], ref) != ref:
            return False
        # A printed page can be offset from its scan number. A PDF page is explicit.
        if page.startswith('PDF page ') and urlsplit(r['source']).fragment != 'page=' + page[9:]:
            return False
    return len(keys) == count(d['count']) > 0


def dispatch(d):
    from import_checks import count, unique
    reports = d['reports']
    metrics = unique(k for names in d['groups'].values() for k in names)
    unique(r['id'] for r in reports)
    for r in reports:
        # The board revises previously reported periods. The two agencies'
        # published figures also need not sum to the separately reported combined figure.
        if set(r['values']) != {'Combined', 'RCMP', 'HRP'} or set(r['districts']) != {'RCMP', 'HRP'}:
            return False
        for unit, series in r['values'].items():
            if (series.keys() != metrics or r['detail_pages'][unit].keys() != d['groups'].keys()
                    or not all(count(page) for page in r['detail_pages'][unit].values())):
                return False
            for before, after in series.values():
                count(before)
                count(after)
        for unit, districts in r['districts'].items():
            for categories in districts.values():
                if len(categories) != 4 or sum(map(count, categories[:3])) != count(categories[3]):
                    return False
            if 'rates' not in r:
                continue
            # The population table has its own numerator and printed precision.
            rates = r['rates']['rows'][unit]
            if rates.keys() != districts.keys():
                return False
            for row in rates.values():
                population = count(row['population'])
                rate = row['rate']
                if not population or not re.fullmatch(r'[0-9]+(?:\.[0-9]+)?', rate):
                    return False
                tolerance = 0.5 * 10 ** -len(rate.partition('.')[2])
                if abs(1000 * count(row['count']) / population - float(rate)) > tolerance + 1e-9:
                    return False
    current = reports[0]
    return (d['districts'] == current['districts']
            and sum(len(rows) for rows in d['districts'].values()) == count(d['count']) > 0
            and d['calls'] == {unit: {k: v[k] for k in d['groups']['Service']}
                               for unit, v in current['values'].items()})


def postmarks(d):
    from import_checks import count, unique
    if len(unique(r['id'] for r in d['offices'])) != count(d['count']) or not d['offices']:
        return False
    for office in d['offices']:
        # Year-only and month-only dates mark uncertainty. Accept any valid
        # chronology within those ranges and an unknown opening for the first name.
        if not office['names'] or any(not n['name'].strip() for n in office['names']):
            return False
        stamps = [n['from'] for n in office['names']]
        if office['closed'] is not None:
            stamps.append(office['closed'])
        earliest = date.min
        for i, stamp in enumerate(stamps):
            if stamp is None and i == 0:
                continue
            if not re.fullmatch(r'[0-9]{4}(?:-[0-9]{2}(?:-[0-9]{2})?)?', stamp):
                return False
            start = date.fromisoformat(stamp + {4: '-01-01', 7: '-01', 10: ''}[len(stamp)])
            end = (start.replace(month=12, day=31) if len(stamp) == 4
                   else start.replace(day=monthrange(start.year, start.month)[1]) if len(stamp) == 7
                   else start)
            if end < earliest:
                return False
            earliest = max(earliest, start)
    return True


def query(url):
    return parse_qs(urlsplit(url).query)


def solar(d):
    from import_checks import count, month_index, unique
    start, end = date.fromisoformat(d['start']), date.fromisoformat(d['end'])
    slugs = unique(s['slug'] for s in d['sources'].values())
    columns = ['month']
    for site in d['sources'].values():
        q = query(site['url'])
        if (q['parameters'] != ['ALLSKY_SFC_SW_DWN,CLRSKY_SFC_SW_DWN']
                or q['latitude'] != [str(site['latitude'])] or q['longitude'] != [str(site['longitude'])]
                or int(q['start'][0]) > start.year or int(q['end'][0]) < end.year):
            return False
        columns.extend([site['slug'] + '_all', site['slug'] + '_clear'])
    if (not slugs or columns != d['columns'] or len(d['rows']) != count(d['count'])
            or end >= date.fromisoformat(d['retrieved']) or end.day != monthrange(end.year, end.month)[1]):
        return False
    periods = []
    for row in d['rows']:
        if len(row) != len(columns) or any(not number(v) or not 0 <= v <= 16 for v in row[1:]):
            return False
        periods.append(month_index(row[0]))
    # The comparison baseline must be complete. Later missing NASA months are omitted.
    return (periods == sorted(set(periods)) and set(range(2001 * 12 + 1, 2021 * 12 + 1)) <= set(periods)
            and d['rows'][0][0] + '-01' == d['start'] and d['rows'][-1][0] == d['end'][:7])


def planet_papers(d):
    from import_checks import count
    # Only planets represented by at least two distinct paper URLs are included.
    return (0 < 2 * count(d['planets']) <= count(d['count']) <= count(d['source_rows'])
            and date.fromisoformat(d['latest_row_update']) <= date.fromisoformat(d['retrieved']))


def flybys(d):
    from import_checks import count, unique
    survey = query(d['survey'])
    through = date.fromisoformat(d['through'])
    limit = d['limitAU']
    if (not price(limit) or survey['body'] != ['Earth'] or float(survey['dist-max'][0]) != limit
            or survey['date-max'] != [d['through'] + 'T23:59:59']
            or through >= date.fromisoformat(d['retrieved'])):
        return False
    start = date.fromisoformat(survey['date-min'][0])
    # One object can make two passes. A featured encounter may lie outside the survey.
    keys = unique((r['spkid'], r['passTime']) for r in d['rows'])
    within = 0
    for r in d['rows']:
        approach, orbit = query(r['cad']), query(r['orbit'])
        day = datetime.fromisoformat(r['passTime']).date()
        if (approach['des'] != [r['name']] or orbit['sstr'] != [r['name']] or approach['body'] != ['Earth']
                or not date.fromisoformat(approach['date-min'][0]) <= day <= date.fromisoformat(approach['date-max'][0])
                or not all(number(r[k]) for k in ('low', 'distance', 'high')) or not price(r['speed'])
                or not 0 <= r['low'] <= r['distance'] <= r['high']):
            return False
        if start <= day <= through and r['distance'] <= limit:
            within += 1
    return len(keys) == count(d['count']) > 0 and within == count(d['surveyCount'])


def payments(d):
    from import_checks import count, digest
    programs = d['programs']
    # Labels repeat across departments. Keep leading zeros on both halves of the ID.
    return (months(d['months'], d['start'], d['through']) and digest(d['source_sha256'])
            and all(re.fullmatch('[0-9]{3}-[0-9]{10}', key) for key in programs)
            and len(programs) == count(d['program_count']) > 0
            and max(len(programs), len(d['months'])) <= count(d['row_count']) <= len(programs) * len(d['months']))


def decisions(d):
    from import_checks import count, digest
    # One decision may appear in several departure groups, and a single
    # decision may have several orders. The reporting window covers completions.
    orders, multiple = count(d['orders']), count(d['multiple'])
    latest, end = date.fromisoformat(d['latestCompletion']), date.fromisoformat(d['end'])
    return (0 <= multiple <= count(d['groups']) <= orders - multiple
            and 0 < count(d['decisions']) <= orders and digest(d['sha256'])
            and date.fromisoformat(d['start']) <= latest <= end <= date.fromisoformat(d['retrieved'])
            and date.fromisoformat(d['latestFlight']) <= latest)


def refill(d):
    from import_checks import count
    dates = d['dates']
    # Boundary and bikeway updates do not advance the inventory date.
    latest = max(date.fromisoformat(dates[k]) for k in ('fountains', 'washrooms'))
    return (count(d['unknown']) <= count(d['fountains'])
            and d['fountains'] + count(d['washrooms']) == count(d['count']) > 0
            and latest == date.fromisoformat(d['latest']) <= date.fromisoformat(d['retrieved']))


def meters(d):
    from import_checks import count
    # Only in-service meters with coordinates and a payment number qualify.
    return (0 < count(d['zones']) <= count(d['count']) <= count(d['sourceCount'])
            and date.fromisoformat(d['latest']) <= date.fromisoformat(d['retrieved']))


def drives(d):
    from import_checks import count
    start, end = date.fromisoformat(d['start']), date.fromisoformat(d['end'])
    span = (end.year - start.year) * 12 + end.month - start.month + 1
    # A model can enter or leave the fleet. Only one row per model per quarter.
    return (start.month % 3 == 1 and start.day == 1 and end.month % 3 == 0
            and end.day == monthrange(end.year, end.month)[1] and end < date.fromisoformat(d['retrieved'])
            and 0 < count(d['quarters']) * 3 <= span and count(d['models']) > 0
            and max(d['models'], d['quarters']) <= count(d['rows']) <= d['models'] * d['quarters'])


CHECKS = {
    'eventradar/data/library-status.json': ('Toronto programme dates against the local check time', toronto_events),
    'eventradar/data/municipal-status.json': ('calendar coverage and oldest municipal check', civic_events),
    'atlanticdial/schedule.json': ('radio programme IDs, station links and weekly slots', schedule),
    'atlanticdial/episodes.json': ('podcast feed coverage, publication dates and episode links', episodes),
    'atlanticdial/recordings.json': ('archive recording links against reel numbers and cue times', recordings),
    'clamground/data/records.json': ('annual clam landings and withheld provincial measures', landings),
    'ferrycountss/data/status.json': ('Halifax ferry routes and twelve complete months', ferry),
    'snowcourses/status.json': ('manual and automated station totals and readings', snow),
    'spillledger/data/edition.json': ('incident keys, locations and associated claim pages', spills),
    'pantryprices/data/edition.json': ('historical price tables, published cells and vector IDs', pantry),
    'pantryprices/data/coffee.json': ('monthly coffee prices, exchange rates and Canadian dollar conversions', coffee),
    'pantryprices/data/international.json': ('international food price months and series identifiers', international),
    'shopfrontdiary/data/edition.json': ('city directories, addresses and archival page links', shops),
    'dispatchledger/data/edition.json': ('police report metrics, district totals and published rates', dispatch),
    'postmarkplaces/data/edition.json': ('post office IDs and opening, renaming and closure dates', postmarks),
    'sunledger/data/solar.json': ('solar source coordinates, column pairs and baseline months', solar),
    'planetpapers/data/index.json': ('planet counts, multi-paper observations and source rows', planet_papers),
    'flybyfiles/data/edition.json': ('asteroid encounters, JPL links and distance limits', flybys),
    'paperchequetrail/data/index.json': ('department and product keys and monthly payment coverage', payments),
    'sameflight/status.json': ('decision and order counts by flight group and completion dates', decisions),
    'lastrefill/status.json': ('water and washroom totals, operational status and inventory dates', refill),
    'metermath/status.json': ('payment zones, eligible meters and city inventory size', meters),
    'drivecohort/data/status.json': ('quarter boundaries and drive model coverage', drives),
}


def fossils(status, snapshot):
    from import_checks import count, unique
    sites, rows = snapshot['collections'], snapshot['occurrences']
    ids = unique(count(c['id']) for c in sites)
    occurrence_ids = unique(count(r['id']) for r in rows)
    references = {str(count(r['ref'])) for r in sites + rows}
    if (len(ids) != count(status['collections']) or len(occurrence_ids) != count(status['count'])
            or len(references) != count(status['papers']) or snapshot['references'].keys() != references
            or any(count(row['col']) not in ids for row in rows)):
        return False
    by_id = {c['id']: c for c in sites}
    for site in sites:
        if (not number(site['old']) or not number(site['young']) or not 0 <= site['young'] <= site['old']):
            return False
    for formation, group in snapshot['presets'].items():
        if not unique(map(count, group)):
            return False
        for key in group:
            site = by_id[key]
            if site['formation'] != formation:
                return False
            for kind in ('age', 'environment'):
                for peer_id in unique(map(count, site['peers'][kind])):
                    peer = by_id[peer_id]
                    if (peer['formation'] == formation
                            or min(peer['old'], site['old']) <= max(peer['young'], site['young'])
                            or (kind == 'environment' and (not site['env'] or site['env'] != peer['env']))):
                        return False
    return bool(snapshot['presets']) and bool(occurrence_ids)


def drive_rows(status, snapshot):
    from import_checks import count, unique
    quarters = snapshot['quarters']
    if (not drives(status) or snapshot['status'] != status
            or len(quarters) != status['quarters'] or quarters[0]['start'] != status['start']
            or quarters[-1]['end'] != status['end']):
        return False
    models, total, previous = set(), 0, ''
    for q in quarters:
        start = date.fromisoformat(q['start'])
        month = start.month + 2
        if (start.month % 3 != 1 or start.day != 1 or q['start'] <= previous
                or q['id'] != f'{start.year}-Q{month // 3}'
                or date(start.year, month, monthrange(start.year, month)[1]).isoformat() != q['end']):
            return False
        previous = q['end']
        distinct = unique(r['model'] for r in q['rows'])
        if not distinct:
            return False
        total += len(distinct)
        models.update(distinct)
        for r in q['rows']:
            # Published AFR is a percentage rounded to two decimal places.
            days, failed = count(r['days']), count(r['failures'])
            if (not days or failed > days or not count(r['drives']) or not count(r['tb'])
                    or not number(r['afr']) or abs(r['afr'] - failed * 36500 / days) > 0.0051):
                return False
    return total == status['rows'] and len(models) == status['models']


def ferry_rows(status, rows):
    from import_checks import count, unique
    if not ferry(status) or not unique(tuple(row[:4]) for row in rows):
        return False
    starts = date.fromisoformat(status['start'])
    ends = date.fromisoformat(status['end'])
    routes, total, hours = set(), 0, 0
    for route, month, weekday, hour, passengers, days in rows:
        first = date.fromisoformat(month + '-01')
        if not starts <= first <= ends or count(weekday) > 6 or count(hour) > 23:
            return False
        # A route can have many individual sailings in a single local hour.
        week_start, length = monthrange(first.year, first.month)
        possible = (length + 6 - ((weekday - week_start) % 7)) // 7
        if not 0 < count(days) <= possible:
            return False
        routes.add(route)
        total += count(passengers)
        hours += days
    return routes == status['routes'].keys() and total == status['boardings'] and hours <= status['records']


COMPANIONS = {
    'fossilneighbours/data/index.json': ('fossilneighbours/data/records.json',
                                         'fossil occurrences, paper references and matching collection ages', fossils),
    'drivecohort/data/status.json': ('drivecohort/data/cohorts.json',
                                     'quarterly model identities and annualized drive failure rates', drive_rows),
    'ferrycountss/data/status.json': ('ferrycountss/data/profile.json',
                                      'scheduled ferry directions, operating days and total boardings', ferry_rows),
}
