"""Check archive identities, period boundaries and rollups in the response already fetched."""
from calendar import monthrange
from datetime import date
import math
import re
from unicodedata import normalize


def number(value):
    return type(value) in (float, int) and math.isfinite(value)


def aircheck(d):
    from import_checks import count, digest, unique
    stations, editions = d['stations'], d['editions']
    if not stations or not unique(e['month'] for e in editions):
        return False
    unique(e['sha256'] for e in editions)
    totals = [0, 0, 0]
    for e in editions:
        month = e['month']
        first = date.fromisoformat(month + '-01')
        days = monthrange(first.year, first.month)[1]
        dates = [first.replace(day=n).isoformat() for n in range(1, days + 1)]
        files = e['files']
        if (e['dates'] != dates or e['first'] != dates[0] or e['last'] != dates[-1]
                or set(files) != set(stations) or count(e['archiveLogs']) < len(files)
                or not digest(e['sha256']) or not count(e['archiveBytes'])
                or not e['url'].endswith(f"/{month[:4]}/{month}.zip")
                or date.fromisoformat(e['retrieved']) < date.fromisoformat(e['last'])):
            return False
        for station, path in files.items():
            # ZIP member paths use Windows separators in the CRTC archive.
            name = path.replace('\\', '/').split('/')[-1]
            if not name.startswith(f"{station}_{month.replace('-', '')}_") or not name.lower().endswith('.log'):
                return False
        # SEG continues a program. Only these three codes open a new slot.
        types = e['types']
        starts = sum(types.get(code, 0) for code in ('PGR', 'PFS', 'PGI'))
        cells = [sum(map(count, types.values())), starts, len(files) * days]
        if cells != [count(e[k]) for k in ('rows', 'count', 'stationDays')]:
            return False
        totals = [a + b for a, b in zip(totals, cells)]
    return (totals == [count(d[k]) for k in ('rows', 'count', 'stationDays')]
            and d['first'] == min(e['first'] for e in editions)
            and d['last'] == max(e['last'] for e in editions))


def charts(d):
    from import_checks import count, instant
    checked = instant(d['checked_at']).date()
    first, last, artists = map(date.fromisoformat, (d['earliest'], d['latest'], d['artist_latest']))
    # Only completed Monday–Sunday weeks count. Canada Pulse can have gaps.
    if (first.weekday() != 0 or last.weekday() != 6 or artists.weekday() != 6
            or not 0 < count(d['week_count']) <= ((last - first).days + 1) // 7
            or any(not 1 <= (checked - end).days <= 13 for end in (last, artists))):
        return False
    music = d['music']
    if not {'artists', 'recordings', 'releases'} <= music.keys():
        return False
    for chart in music.values():
        if (chart['latest'] != d['artist_latest'] or not count(chart['weeks'])
                or not 1 <= count(chart['entries']) <= 100):
            return False
    for period, step in (('month', 1), ('quarter', 3), ('half_yearly', 6), ('year', 12)):
        end = date.fromisoformat(d['calendar_latest'][period])
        if end >= checked or end.month % step or end.day != monthrange(end.year, end.month)[1]:
            return False
    return True


def launches(d):
    from import_checks import count, digest, instant, unique
    captures = d['captures']
    if not 0 < len(unique(c['file'] for c in captures)) <= count(d['retentionLimit']):
        return False
    times = []
    for c in captures:
        stamp = instant(c['capturedAt'])
        times.append(stamp)
        count(c['count'])  # A filtered launch window can legitimately be empty.
        if (c['partial'] is not False or not digest(c['sha256'])
                or c['file'] != f"{stamp:%Y%m%dT%H%M%SZ}-{c['sha256'][:8]}.json"):
            return False
    # The very first capture date survives eviction of its file.
    return (times == sorted(times, reverse=True) and instant(d['firstCapturedAt']) <= times[-1]
            and instant(d['lastSuccessfulAt']) == times[0])


def schools(d):
    from import_checks import count
    years = list(map(count, d['years']))
    if (not years or years != sorted(set(years))
            or (years[0], years[-1]) != (count(d['start']), count(d['end']))):
        return False
    observed, offsets, total = set(), set(), 0
    for school in d['schools'].values():
        # Printed and PDF page numbers use a common offset in this volume.
        offsets.add(count(school['printed']) - count(school['page']))
        if str(d['end']) not in school['years']:
            return False
        for year, row in school['years'].items():
            observed.add(year)
            if not number(row['daily']) or not 0 <= row['daily'] <= count(row['enrolled']):
                return False
            # Prior years contain attendance only. Some schools opened later.
            for key in ('salary', 'spending'):
                if row[key] is not None:
                    if year != str(d['end']):
                        return False
                    count(row[key])
            total += 1
    return len(offsets) == 1 and observed == set(map(str, years)) and total == count(d['count'])


def libraries(d):
    from import_checks import count, unique
    survey = d['survey']
    keys = unique((r['region'], r['year']) for r in survey)
    if not keys or len(keys) != count(d['count']):
        return False
    years = [r['year'] for r in survey]
    if not d['coverage'].startswith(f'NS {min(years)} to {max(years)} '):
        return False
    for r in survey:
        start = int(r['year'].split('-')[0])
        if not r['region'].strip() or r['year'] != f'{start:04d}-{start + 1:04d}':
            return False
        for field in ('hours_open', 'programs', 'program_attendance', 'annual_in_person_visits'):
            value = r[field]
            if value is not None and not (number(value) and 0 <= value < 1_000_000_000):
                return False
    # Annual reports and the provincial survey define activities separately.
    # A retained report keeps the date last verified, even after a new survey.
    retrieved = date.fromisoformat(d['retrieved'])
    sources = unique(r['url'] for r in d['documents'])
    if not {d[k].partition('#')[0] for k in ('vplSource', 'hplSource')} <= sources:
        return False
    for item in d['documents']:
        checked = date.fromisoformat(item['verified'])
        if checked > retrieved or (item['status'] == 'Verified' and checked != retrieved):
            return False
    labs = d['labs']
    # The VPL report includes a valid zero-use year for a studio closure.
    return (bool(unique((r['lab'], r['activity'], count(r['year'])) for r in labs))
            and all(number(r['hours']) and r['hours'] >= 0 and count(r['sessions']) >= 0 for r in labs))


def gear(d):
    from import_checks import unique
    if not unique(r['id'] for r in d['devices']):
        return False
    for device in d['devices']:
        index = 'https://fccid.io/' + device['id']
        if device['index'] != index or not unique(e['id'] for e in device['exhibits']):
            return False
        for exhibit in device['exhibits']:
            # Both links must identify the same exhibit within this filing.
            key = exhibit['id']
            if (not re.fullmatch('[0-9]+', key)
                    or exhibit['official'] != 'https://apps.fcc.gov/eas/GetApplicationAttachment.html?id=' + key
                    or not exhibit['mirror'].startswith(index + '/')
                    or not exhibit['mirror'].endswith('-' + key)):
                return False
    return True


def craters(d):
    from import_checks import count, digest, unique
    if not digest(d['source_sha256']) or not unique(r['id'] for r in d['records']):
        return False
    unique(count(r['number']) for r in d['records'])
    for r in d['records']:
        if not number(r['diameter']) or r['diameter'] <= 0:
            return False
        # Independently recover each coordinate from the Canadian table labels.
        for field, hemisphere, limit, sign in (('latitude', 'N', 90, 1), ('longitude', 'W', 180, -1)):
            match = re.fullmatch(r'([0-9]{1,3})°([0-5][0-9])′' + hemisphere, r[field + '_label'])
            if not match or not number(r[field]):
                return False
            degrees, minutes = map(int, match.groups())
            expected = degrees + minutes / 60
            if expected > limit or abs(r[field] - sign * expected) > 0.00000051:
                return False
    return True


def screenplaces(d):
    from import_checks import count, unique
    if not unique(r['id'] for r in d['regions']):
        return False
    total = 0
    for r in d['regions']:
        lat, lon = r['center']
        west, south, east, north = r['bounds']
        if (not all(map(number, (lat, lon, west, south, east, north)))
                or not -180 <= west <= lon <= east <= 180 or not -90 <= south <= lat <= north <= 90
                or not re.fullmatch(r'Q[1-9][0-9]*', r['place_id'])
                or not re.fullmatch(r'\./data/regions/' + re.escape(r['id']) + r'-[0-9a-f]{12}\.json',
                                    r['records_url'])):
            return False
        # One record represents one production and place. Empty regions are kept.
        n, films, places = map(count, (r['records'], r['productions'], r['places']))
        if not max(films, places) <= n <= films * places:
            return False
        total += n
    return total == count(d['total_records'])


def ephemera(d):
    from import_checks import count, digest, instant, unique
    commit = d['sourceCommit']
    if (not re.fullmatch('[0-9a-f]{40}', commit)
            or date.fromisoformat(d['sourceEdition']) > instant(d['capturedAt']).date()):
        return False
    # The NYPL release uses two complete CSVs. Selection by genre or collection
    # changes the result count, but both input parts must come from one revision.
    base = f'https://raw.githubusercontent.com/NYPL-publicdomain/data-and-utilities/{commit}/items/'
    sources = d['sources']
    unique(r['sha256'] for r in sources)
    return (unique(r['url'] for r in sources) == {base + f'pd_items_{i}.csv' for i in (1, 2)}
            and all(digest(r['sha256']) and count(r['bytes']) for r in sources)
            and 0 < count(d['recordCount']) <= count(d['sourceRows'])
            and count(d['collectionCount']) <= d['recordCount']
            and count(d['compressedBytes']) and count(d['expandedBytes']) and digest(d['sha256']))


def public_art(d):
    from import_checks import count, unique
    groups = d['groups']
    if not unique(g['code'] for g in groups):
        return False
    unique(g['file'] for g in groups)
    for g in groups:
        name = normalize('NFKD', g['code']).encode('ascii', 'ignore').decode().lower()
        slug = re.sub('[^a-z0-9]+', '-', name).strip('-')
        if g['file'] != slug + '.json' or not count(g['count']):
            return False
    # Inventory-only refreshes leave the other municipalities at earlier dates.
    return (sum(g['count'] for g in groups) == count(d['count'])
            and max(date.fromisoformat(g['retrieved']) for g in groups) == date.fromisoformat(d['retrieved']))


CHECKS = {
    'aircheckdiary/data/archive.json': ('station log months, program starts and record totals', aircheck),
    'chartwatch/data/status.json': ('completed chart weeks and music calendar boundaries', charts),
    'launchledger/data/index.json': ('capture dates, filenames and launch history retention', launches),
    'schoolhouseledger/data/edition.json': ('school report pages, attendance and financial years', schools),
    'libraryworkbench/data/edition.json': ('library survey periods and verified report dates', libraries),
    'gearautopsy/catalogue.json': ('FCC device and exhibit identifiers in both links', gear),
    'cratershelf/data/catalogue.json': ('impact structure IDs and published coordinate conversions', craters),
    'screenplaces/data/catalogue.json': ('regional filming files, map bounds and production counts', screenplaces),
    'ephemeraatlas/data/status.json': ('both NYPL source files and their archive edition', ephemera),
    'publicartatlas/data/index.json': ('city art files, inventory dates and total records', public_art),
}
