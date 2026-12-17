"""Reconcile published histories and indexes using only the monitor's existing response."""
from calendar import monthrange
from datetime import date, timedelta
import math
import re


def month(value):
    if not re.fullmatch(r'[0-9]{4}-[0-9]{2}', value):
        raise ValueError('invalid month')
    return date.fromisoformat(value + '-01')


def number(value):
    return type(value) in (int, float) and math.isfinite(value)


def lobbying(d):
    from import_checks import count, unique
    # These are zero-based references into two independent dictionaries.
    # A valid subject need not have been used by a reporting organization.
    if not (date.fromisoformat(d['from']) <= date.fromisoformat(d['to']) <= date.fromisoformat(d['sourceDate'])):
        return False
    if not unique(d['institutions']) or not d['subjects'] or not all(d['subjects']):
        return False
    unique(count(row[0]) for row in d['entries'])
    total = 0
    for _, name, reports, aliases, institutions, subjects in d['entries']:
        if not name.strip() or not count(reports) or name in unique(aliases):
            return False
        for codes, labels in [(institutions, d['institutions']), (subjects, d['subjects'])]:
            if codes != sorted(set(codes)) or any(count(i) >= len(labels) for i in codes):
                return False
        total += reports
    return total == count(d['reports']) and total > 0


def grants(d):
    from import_checks import count, unique
    # The exporter numbers files from one after sorting location labels.
    groups = d['groups']
    names = sorted(unique(row['label'] for row in groups))
    return (bool(names) and [row['label'] for row in groups] == names
            and all(row['file'] == f'group-{i}.json' and count(row['count'])
                    for i, row in enumerate(groups, 1))
            and sum(row['count'] for row in groups) == count(d['count']))


def cordis(d):
    from import_checks import count
    # Older or out-of-scope Canadian projects survive in a separate supplement.
    checked = date.fromisoformat(d['checked'])
    total = count(d['additional'])
    for program, row in d['releases'].items():
        key = program if program == 'HORIZON' else program.lower()
        if (row['url'] != f'https://cordis.europa.eu/data/cordis-{key}projects-csv.zip'
                or date.fromisoformat(row['edition']) > checked):
            return False
        total += count(row['canada'])
    return 'HORIZON' in d['releases'] and total == count(d['projects']) and total > 0


def rain(d):
    from import_checks import count, instant, unique
    hours, places = d['hours'], d['places']
    leads = list(range(0, 55, 3))
    run = instant(d['run'])
    if (run != run.replace(hour=0, minute=0, second=0, microsecond=0)
            or run.date() != instant(d['checked']).date() or not places
            or list(map(count, hours)) not in (leads, leads[1:])):
        return False
    # Locally supplied places have ID zero. Do not collapse them to a single city.
    unique(tuple(p[:-1]) for p in places)
    unique(p[0] for p in places if p[0])
    coverage = [0] * len(hours)
    for code, name, lat, lon, country, _, values in places:
        if (type(code) is not int or code < 0 or not name or not country
                or not number(lat) or not -90 <= lat <= 90
                or not number(lon) or not -180 <= lon <= 180 or len(values) != len(hours)):
            return False
        for i, rate in enumerate(values):
            if rate is None:
                continue
            if not number(rate) or not 0 <= rate <= 1000 or round(rate, 2) != rate:
                return False
            coverage[i] += 1
    return min(coverage) * 10 >= len(places) * 9


def beaches(d, metro):
    from import_checks import unique
    sites = d['sites']
    if not unique(s['slug'] for s in sites):
        return False
    if metro:
        unique(s['tag'] for s in sites)
    else:
        unique(s['name'] for s in sites)
        start, end = map(int, d['sheet'].split('-'))
    for site in sites:
        previous, measured = None, False
        for stamp, value in site['rows']:
            day = date.fromisoformat(stamp)
            if previous and day <= previous:
                return False
            previous = day
            if not metro:
                if not start <= day.year <= end:
                    return False
                if value is None:  # Ottawa explicitly records closures and missing tests.
                    continue
            if not number(value) or value < 0:
                return False
            measured = True
        if not measured:
            return False
    return True


def mass_peaks(d):
    from import_checks import count, digest
    # Empty bins are not stored. Check opposite- and same-charge pairs separately.
    previous, opposite, same = -1, 0, 0
    for key, a, b in d['bins']:
        if count(key) <= previous or count(a) + count(b) == 0:
            return False
        previous = key
        opposite += a
        same += b
    return (list(map(count, d['totals'])) == [opposite, same]
            and opposite + same == count(d['count']) > 0 and digest(d['sha256']))


def water(d):
    from import_checks import count, digest, unique
    if not unique(e['id'] for e in d['editions']):
        return False
    statuses = {'matched', 'partial-year', 'term-unknown', 'outside-term',
                'source-name-differs', 'no-permit-source', 'ambiguous-source'}
    for edition in d['editions']:
        sources = edition['sources']
        unique(s['resource'] for s in sources)
        annual = {}
        permits = None
        for source in sources:
            year, rows = source['year'], count(source['count'])
            if not rows or not digest(source['sha256']):
                return False
            if year is None:
                if permits is not None or source['package'] != 'permit-to-take-water':
                    return False
                permits = rows
            elif (type(year) is not int or str(year) in annual
                  or source['package'] != 'water-taking'):
                return False
            else:
                annual[str(year)] = rows
        # Not every year is available. Every annual report, including one
        # with no permit match, contributes to exactly one outcome that year.
        if (permits != count(edition['permitCount']) or not annual
                or sum(annual.values()) != count(edition['annualCount'])
                or set(annual) != set(edition['matches'])):
            return False
        for year, outcomes in edition['matches'].items():
            if set(outcomes) - statuses or sum(map(count, outcomes.values())) != annual[year]:
                return False
    return True


def periods(d):
    from import_checks import count, instant, unique
    stamp = instant(d['checkedAt'])
    # Orbital elements may refer to an epoch up to a day after retrieval.
    if (d['fields'] != ['owner', 'type', 'launchYear', 'periodMinutes', 'count']
            or not stamp - timedelta(days=10, seconds=1) <= instant(d['earliestEpoch'])
            <= instant(d['latestEpoch']) <= stamp + timedelta(days=1)):
        return False
    unique(tuple(r[:-1]) for r in d['rows'])
    total = 0
    for owner, kind, year, minutes, n in d['rows']:
        if (not owner or kind not in ('PAY', 'DEB', 'R/B', 'UNK')
                or (count(year) and not 1957 <= year <= stamp.year)
                or not number(minutes) or not 72 <= minutes < 1_000_000 or not count(n)):
            return False
        total += n
    # Omitted records were excluded before grouping, not additional objects.
    return total == count(d['objects']) > 0 and count(d['omitted']) * 19 <= total


def electricity(d):
    from import_checks import REGIONS, count
    history = d['history']
    if (d['columns'] != ['Total all classes of electricity producer',
                         'Electricity producers, electric utilities',
                         'Electricity producers, industries']
            or set(history) != {'ca', *(r.lower() for r in REGIONS)}):
        return False
    months = sorted(history['ca'])
    if not months or any(set(series) != set(months) for series in history.values()):
        return False
    previous = None
    for key in months:
        stamp = month(key)
        if previous and (stamp - previous).days != monthrange(previous.year, previous.month)[1]:
            return False
        previous = stamp
        values = {}
        for region, series in history.items():
            cells = []
            for value, flag in series[key]:
                if not isinstance(flag, str):
                    return False
                cells.append(None if value is None else count(value))
            total, utilities, industry = cells
            if total is None or (None not in cells and total != utilities + industry):
                return False
            values[region] = cells
        # Suppressed or historically absent classes are not zero generation.
        canada = values.pop('ca')
        for national, parts in zip(canada, zip(*values.values())):
            if national is not None and None not in parts and sum(parts) != national:
                return False
    return True


def performance(d):
    from import_checks import count, unique
    if (not unique(row['month'] for row in d['rows'])
            or not any('winnipeg' in row for row in d['rows'])
            or not any('edmonton' in row for row in d['rows'])):
        return False
    for row in d['rows']:
        first = month(row['month'])
        # Edmonton publishes percentages. Winnipeg publishes event counts,
        # with independent rollups by day and by route and time of week.
        if 'edmonton' in row and (not number(row['edmonton']) or not 0 <= row['edmonton'] <= 100):
            return False
        if 'winnipeg' not in row:
            if 'edmonton' not in row:
                return False
            continue
        w = row['winnipeg']
        if len(w['days']) != monthrange(first.year, first.month)[1]:
            return False
        by_day, by_route = [0] * 6, [0] * 6
        for i, cells in enumerate(w['days']):
            if len(cells) != 3:
                return False
            offset = 3 if (first + timedelta(days=i)).weekday() >= 5 else 0
            for category, n in enumerate(cells):
                by_day[offset + category] += count(n)
        for code, (_, cells) in w['routes'].items():
            if not code or len(cells) != 30:
                return False
            # Five weekday and five weekend time bands, each early/on time/late.
            for i, n in enumerate(cells):
                by_route[3 * (i // 15) + i % 3] += count(n)
        used = sum(by_day)
        if (by_day != by_route or not used or used + count(w['omitted']) != count(w['rows'])
                or w['omitted'] * 50 > w['rows']):
            return False
    return True


def forecasts(d):
    from import_checks import count, instant, unique
    rows = d['receipts']
    if not unique(row['path'] for row in rows):
        return False
    captures = []
    total = 0
    for row in rows:
        station, provider = row['station'], row['provider']
        if station not in d['stations'] or provider not in d['providers']:
            return False
        captured = instant(row['capture'])
        captures.append(captured)
        # The filename uses the six-hour slot in UTC, not the time of day
        # when an individual airport was queried within the batch.
        slot = captured.replace(hour=captured.hour // 6 * 6)
        path = f'receipts/{slot:%Y-%m}/{slot:%Y%m%dT%H}-{station}-{provider}.json'
        points = count(row['count'])
        allowed = (8,) if provider == 'metoffice-global-spot' else (38, 39, 40)
        if row['path'] != path or points not in allowed:
            return False
        total += points
    return (total == count(d['forecast_points']) and min(captures) == instant(d['first_capture'])
            and max(captures) == instant(d['last_capture']) <= instant(d['checked']))


def quarters(d):
    from import_checks import count, digest, unique
    rows = d['quarters']
    for key in ('url', 'sha256', 'records_sha256'):
        unique(row[key] for row in rows)
    previous, total = None, 0
    for row in rows:
        period = row['quarter']
        if not re.fullmatch(r'[0-9]{4}Q[1-4]', period):
            return False
        year, q = map(int, period.split('Q'))
        current = year * 4 + q
        if (previous is not None and current != previous + 1
                or period.lower() not in row['url'].lower().rsplit('/', 1)[-1]
                or not digest(row['sha256']) or not digest(row['records_sha256'])
                or not count(row['row_count'])):
            return False
        previous = current
        total += row['row_count']
    return total == count(d['row_count']) and total > 0


def dollars(d):
    from import_checks import count, unique
    regions = unique(d['regions'])
    if 'Canada' not in regions or any(set(d[k]) != regions for k in ('annual', 'latest_month', 'coverage')):
        return False
    unique(row['vector'] for row in d['latest_month'].values())
    latest = month(d['latest_month']['Canada']['date'])
    for region in regions:
        coverage, recent, years = (d[k][region] for k in ('coverage', 'latest_month', 'annual'))
        first = month(coverage['first_month'])
        if (not number(recent['index']) or recent['index'] <= 0
                or month(recent['date']) != latest or month(coverage['last_month']) != latest
                or not years or len(years) != count(coverage['complete_years'])
                or min(years) != coverage['first_complete_year']
                or max(years) != coverage['last_complete_year']):
            return False
        # Only complete calendar years are eligible, even when the monthly
        # series starts partway through a year or ends in the current year.
        for year, entry in years.items():
            if (not first <= month(year + '-01') <= month(year + '-12') <= latest
                    or count(entry['months']) != 12 or not number(entry['index']) or entry['index'] <= 0):
                return False
    return True


def incidents(d):
    from import_checks import count, instant, unique
    first = date.fromisoformat(d['from'])
    refreshed = date.fromisoformat(d['refreshedFrom'])
    checked = instant(d['checked']).date()
    if first.day != 1 or refreshed.day != 1 or not first <= refreshed <= checked:
        return False
    unique((label, period) for label, period, _ in d['counts'])
    total = 0
    for label, period, n in d['counts']:
        if not label.strip() or not first <= month(period) <= checked or not count(n):
            return False
        total += n
    return (total == count(d['reports']) and total > 0
            and any(month(period) >= refreshed for _, period, _ in d['counts']))


def addresses(d):
    from import_checks import count, unique
    editions = d['editions']
    if not unique(e['date'] for e in editions):
        return False
    latest = date.fromisoformat(d['latest'])
    for row in editions:
        day = date.fromisoformat(row['date'])
        key = day.strftime('%Y%m%d')
        name = 'latest' if day == latest else key
        base = 'https://ftp.arin.net/pub/stats/arin/'
        suffix = 'delegated-arin-extended-latest' if day == latest else (
            f'archive/{key[:4]}/delegated-arin-extended-{key}.gz')
        if (day > latest or row['file'] != name + '.json.gz'
                or row['source'] != base + suffix
                or not count(row['ipv4']) or not count(row['ipv6'])):
            return False
    # The displayed count is the latest edition alone, not accumulated archives.
    return (editions[-1]['date'] == d['latest']
            and editions[-1]['ipv4'] + editions[-1]['ipv6'] == count(d['count']))


CHECKS = {
    'lobbytrail/index.json': ('organization report totals and subject and institution references', lobbying),
    'researchgrants/data/index.json': ('grant locations, numbered files and payment totals', grants),
    'researchgrants/cordis/canada-status.json': ('EU programme editions and additional Canadian projects', cordis),
    'weatherarchive/uk/data/rain.json': ('UK rain forecast hours and coverage by place', rain),
    'beachsheet/data/metro-vancouver.json': ('Metro Vancouver beach tags, dates and readings',
                                             lambda d: beaches(d, True)),
    'beachsheet/data/ottawa.json': ('Ottawa beaches, workbook years and readings', lambda d: beaches(d, False)),
    'masspeaks/data/edition.json': ('dimuon mass bins and charge totals', mass_peaks),
    'waterrights/data/index.json': ('permit rows and water report matches by year', water),
    'orbitalcensus/data/periods.json': ('orbital period groups, epochs and object totals', periods),
    'gridpulse/monthly-generation/producers.json': ('monthly electricity totals by region and producer', electricity),
    'transitreceipt/data/world/performance.json': ('Winnipeg daily and route counts and Edmonton rates', performance),
    'forecastreceipt/data/index.json': ('forecast station files, capture windows and point totals', forecasts),
    'lmiatrail/data/index.json': ('quarterly workbooks, fingerprints and total rows', quarters),
    'inflation-basket/data/dollars.json': ('regional CPI coverage and complete calendar years', dollars),
    'recallradar/us/data/reports.json': ('U.S. incident reports by category and month', incidents),
    'prefixdiary/ip/status.json': ('ARIN archive dates and latest IPv4 and IPv6 counts', addresses),
}
