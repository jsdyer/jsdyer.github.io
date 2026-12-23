"""Reconcile the published economic data in the existing monitor response."""
from collections import Counter
from datetime import date
from hashlib import sha256
import json
import re
from urllib.parse import urlsplit

from history_imports import month, number


def rate_tracks(d):
    from import_checks import instant, unique
    days = d['dates']
    if (not days or days != sorted(set(days))
            or max(map(date.fromisoformat, days)) > instant(d['built']).date()):
        return False
    url = urlsplit(d['source'])
    match = re.fullmatch(r'/valet/observations/([^/]+)/json', url.path)
    if (url.hostname != 'www.bankofcanada.ca' or not match or not d['tracks']
            or unique(match[1].split(',')) != d['tracks'].keys()):
        return False
    # Prime is weekly and other series can have different holidays. A missing
    # observation must retain its slot on the common axis.
    for code, series in d['tracks'].items():
        values = series['data']
        fx = code.startswith('FX')
        if (series['group'] != ('fx' if fx else 'rates') or len(values) != len(days)
                or not any(v is not None for v in values)
                or any(not number(v) or (fx and v <= 0) for v in values if v is not None)):
            return False
    # Announcement dates may be in the future. They are not rate observations.
    return bool(unique(date.fromisoformat(e['date']) for e in d['calendar']['events']))


def international_rates(d):
    """Validate each series against its own publication clock and observation window."""
    from datetime import timedelta
    from zoneinfo import ZoneInfo
    from import_checks import instant
    if set(d) != {'chile', 'turkiye', 'repo'}:
        return False
    for source, row in d.items():
        if set(row) != {'checkedAt', 'lastSuccessAt', 'status', 'observations'} or not row['lastSuccessAt']:
            return False
        checked, success = instant(row['checkedAt']), instant(row['lastSuccessAt'])
        if (row['status'] not in ('ok','missing','quota','upstream','invalid','rejected')
                or checked < success or (row['status'] == 'ok') != (checked == success)):
            return False
        points = row['observations']
        if not isinstance(points, list) or not 1 <= len(points) <= 366:
            return False
        zone = 'America/Santiago' if source == 'chile' else 'Europe/Istanbul'
        end = success.astimezone(ZoneInfo(zone)).date()
        start = end - timedelta(days=365)
        days = []
        for day, rate in points:
            observed = date.fromisoformat(day)
            if (observed.isoformat() != day or observed > end or (days and observed <= days[-1])
                    or not number(rate) or not -10 <= rate <= 250):
                return False
            days.append(observed)
        if source == 'repo':
            # A policy setting can be in force before the daily series begins.
            if days[0] > start or any(day < start for day in days[1:]):
                return False
        elif (len(days) < 180 or days[0] < start or (end-days[-1]).days > 9
              or any((b-a).days > 14 for a,b in zip([start] + days, days))):
            return False
    return True


def scorecard(d):
    from import_checks import count, unique
    checked = date.fromisoformat(d['retrieved'])
    bank = 'https://www.bankofcanada.ca/'
    decisions = d['decisions']
    if not decisions or d['announcements'].keys() != decisions.keys():
        return False
    by_month = {}
    for day, rate in decisions.items():
        expected = bank + day[:4] + '/' + day[5:7] + '/fad-press-release-' + day + '/'
        if (not number(rate) or date.fromisoformat(day) > checked or day[:7] in by_month
                or d['announcements'][day] != expected):
            return False
        by_month[day[:7]] = day
    surveys = {}
    unique((r['edition'], r['target']) for r in d['receipts'])
    for r in d['receipts']:
        target, edition = r['target'], r['edition']
        published = date.fromisoformat(r['published'])
        values = [r['low'], r['median'], r['high']]
        identity = (published, r['source'])
        if (published > checked or surveys.setdefault(edition, identity) != identity
                or not all(map(number, values)) or values != sorted(values)
                or not count(r['respondents']) or not re.fullmatch(r'\d{4} Q[1-4]', edition)):
            return False
        # The Bank used both "market" and "markets" in its archived release URLs.
        quarter = ("first", "second", "third", "fourth")[int(edition[-1]) - 1]
        if not re.fullmatch(re.escape(bank) + rf"\d{{4}}/\d{{2}}/markets?-participants-survey-{quarter}-quarter-of-{edition[:4]}/", r['source']):
            return False
        day = by_month.get(target)
        if day is None:
            # The source cannot establish precedence for an undated same-month decision.
            if (month(target) < checked.replace(day=1) or month(target) <= published
                    or r['decision'] is not None or r['actual'] is not None):
                return False
        elif (r['decision'] != day or published >= date.fromisoformat(day)
              or not number(r['actual']) or r['actual'] != decisions[day]):
            return False
    quarters = sorted(4 * int(e[:4]) + int(e[-1]) for e in surveys)
    return bool(quarters) and quarters[-1] - quarters[0] + 1 == len(quarters)


def contiguous(months):
    dates = list(map(month, months))
    return bool(dates) and all(
        (b.year - a.year) * 12 + b.month - a.month == 1 for a, b in zip(dates, dates[1:]))


def metro(d):
    from import_checks import count, instant, unique
    months, metros = d['months'], d['metros']
    # Published per-city arrays use this column order. A swap silently changes units.
    required = {'001', '205', '932', '933'}
    return (required <= {c['id'] for c in metros}
            and contiguous(months) and months[0] == d['start'] and months[-1] == d['through']
            and month(d['through']) <= date.fromisoformat(d['retrieved']) <= instant(d['checked_at']).date()
            and d['measures'] == ['Unemployment rate', 'Employment rate', 'Participation rate',
                                 'Employment', 'Unemployment', 'Labour force', 'Population']
            and len(unique(c['id'] for c in metros)) == count(d['count']) > 0
            and len(unique((c['name'], c['province']) for c in metros)) == len(metros)
            and all(re.fullmatch(r'[0-9]{3}', c['id']) and c['name'].strip() and c['province'].strip()
                    and type(c['smallSample']) is bool for c in metros))


def price_signature(source, prices):
    from import_checks import unique
    if not unique(r['id'] for r in prices):
        raise ValueError('empty price table')
    for r in prices:
        prefix, zone, fuel, service = r['id'].split('-')
        if ((prefix, r['province'], fuel, service) != (source, source.upper(), r['fuel'], r['service'])
                or (source == 'ns' and zone != r['zone'].lower().replace(' ', ''))
                or (source == 'pei' and zone != 'island') or (source == 'nb' and zone != 'standard')
                or date.fromisoformat(r['effective_date']).year < 2020):
            raise ValueError('price identity or date mismatch')
        lo, hi = r['min'], r['max']
        if (not number(hi) or not 20 <= hi <= 1000
                or lo is not None and (not number(lo) or not 20 <= lo <= hi)):
            raise ValueError('invalid regulated range')
    return sha256(json.dumps(prices, sort_keys=True).encode()).hexdigest()


def regulated_fuel(d):
    from import_checks import count, instant, unique
    sources = d['sources']
    checked = instant(d['last_attempt_at'])
    if (not unique(s['id'] for s in sources)
            or sum(len(s['prices']) for s in sources) != count(d['row_count'])):
        return False
    revisions = {}
    for h in d['history']:
        key = h['source'], h['signature']
        if key in revisions or price_signature(h['source'], h['prices']) != h['signature']:
            return False
        revisions[key] = instant(h['captured_at'])
    for s in sources:
        # The collector deduplicates complete snapshots independently by source.
        # A return to an earlier schedule can match an entry other than the last one.
        key = s['id'], price_signature(s['id'], s['prices'])
        if key not in revisions or not revisions[key] <= instant(s['checked_at']) <= checked:
            return False
    return True


# Reviewed vector identities from tables 18-10-0001 and 18-10-0004. Check
# known pairs independently of ordering. New places need no fixed row count.
GASOLINE = {
    'Calgary, Alberta': 'v735087',
    'Charlottetown and Summerside, Prince Edward Island': 'v735092',
    'Edmonton, Alberta': 'v735086',
    'Halifax, Nova Scotia': 'v735093',
    'Montréal, Quebec': 'v735096',
    'Ottawa-Gatineau, Ontario part, Ontario/Quebec': 'v735097',
    'Québec, Quebec': 'v735095',
    'Regina, Saskatchewan': 'v735084',
    'Saint John, New Brunswick': 'v735094',
    'Saskatoon, Saskatchewan': 'v735085',
    "St. John's, Newfoundland and Labrador": 'v735082',
    'Thunder Bay, Ontario': 'v735099',
    'Toronto, Ontario': 'v735098',
    'Vancouver, British Columbia': 'v735088',
    'Victoria, British Columbia': 'v735089',
    'Whitehorse, Yukon': 'v735090',
    'Winnipeg, Manitoba': 'v735083',
    'Yellowknife, Northwest Territories': 'v735091',
}

CPI = {
    'Alberta': 'v41692327',
    'British Columbia': 'v41692462',
    'Canada': 'v41690973',
    'Iqaluit, Nunavut': 'v41713432',
    'Manitoba': 'v41692055',
    'New Brunswick': 'v41691648',
    'Newfoundland and Labrador': 'v41691244',
    'Nova Scotia': 'v41691513',
    'Ontario': 'v41691919',
    'Prince Edward Island': 'v41691379',
    'Quebec': 'v41691783',
    'Saskatchewan': 'v41692191',
    'Whitehorse, Yukon': 'v41692598',
    'Yellowknife, Northwest Territories': 'v41692722',
}


def city_fuel(d):
    from import_checks import count, unique
    months, cities = d['months'], d['cities']
    if (not months or len(months) > 24 or months != sorted(set(months)) or months[-1] != d['edition']
            or d['unit'] != 'cents per litre' or not unique(c['id'] for c in cities)):
        return False
    # Suppressed observations are omitted entirely. The published count is
    # for the final month only, not all cities seen across the rolling window.
    coverage = Counter()
    unique(c['city'] for c in cities)
    for c in cities:
        if (not re.fullmatch(r'v\d+', c['id']) or not c['city'].strip()
                or GASOLINE.get(c['city'], c['id']) != c['id']
                or any(not number(v) or v <= 0 for v in c['prices'].values())):
            return False
        coverage.update(c['prices'].keys())
    return (coverage.keys() == set(months) and all(map(month, months))
            and coverage[months[-1]] == count(d['city_count']))


# Economic-region prefixes and the province abbreviations in the Job Bank export.
PROVINCES = dict(zip('00 10 11 12 13 24 35 46 47 48 59 60 61 62'.split(),
                     'NAT NL PEI NS NB QC ON MB SK AB BC YK NWT NU'.split()))


def wages(d):
    from import_checks import count, digest, unique
    jobs, regions = d['occupations'], d['regions']
    # The field positions are the contract with all ten compact JSON shards.
    fields = ['low', 'median', 'high', 'annual', 'source', 'reference_period',
              'revision_date', 'comment', 'benefits_percent']
    rows = count(d['row_count'])
    if (not digest(d['sha256']) or d['sha256'][:16] != d['data_version'] or d['fields'] != fields
            or not jobs or not regions or len(jobs) != count(d['occupation_count'])
            or len(regions) != count(d['region_count']) or not max(len(jobs), len(regions)) <= rows <= len(jobs) * len(regions)
            or count(d['published_median_count']) > rows or count(d['annual_row_count']) > rows
            or any(not re.fullmatch(r'\d{5}', n) for n in jobs)
            or sorted({n[0] for n in jobs}) != d['shards']):
        return False
    for code, region in regions.items():
        if not re.fullmatch(r'ER\d{2,6}', code) or PROVINCES[code[2:4]] != region['province']:
            return False
    # Preserve source quality warnings, but they must point to real, distinct cells.
    warnings = unique((w['noc'], w['region']) for w in d['quality_warnings'])
    return len(warnings) <= rows and all(noc in jobs and region in regions for noc, region in warnings)


def cost_of_living(d):
    from import_checks import unique
    series, vectors = d['series'], d['vectors']
    if (not series or d['table'] != '18100004' or d['unit'] != '2002=100'
            or d['adjustment'] != 'Not seasonally adjusted' or series.keys() != vectors.keys()
            or not all(re.fullmatch(r'v\d+', v) for v in unique(vectors.values()))):
        return False
    end = max(series['Canada'])
    for place, data in series.items():
        # Iqaluit begins later. Only the final month is shared by all regions.
        if (CPI.get(place, vectors[place]) != vectors[place]
                or not contiguous(sorted(data)) or max(data) != end):
            return False
        for obs in data.values():
            value = obs['value']
            if value is not None and (not number(value) or value <= 0 or obs['flag'] in {'F', 'x', '..', '...'}):
                return False
    return True


def deciles(d):
    from import_checks import unique
    rows = d['profiles']
    if not unique((p['geo'], p['group'], p['concept']) for p in rows):
        return False
    vectors = set()
    complete = False
    for p in rows:
        cells = p['thresholds']
        values = []
        if len(cells) != 9:
            return False
        for t in cells:
            vector, value, flag = t['vector'], t['value'], t['quality']
            # Missing deciles have a placeholder. Suppressed rows keep their vector.
            if not vector:
                if vector != '' or value is not None or flag:
                    return False
                continue
            if vector in vectors or not re.fullmatch(r'v\d+', vector):
                return False
            vectors.add(vector)
            if value is not None:
                if type(value) is not int or flag in {'F', 'x', '..', '...'}:
                    return False
                values.append(value)
        if values != sorted(values):
            return False
        if (p['geo'], p['group'], p['concept']) == ('Canada', 'Economic families', 'After-tax income'):
            complete = len(values) == 9
    return complete and d['table'] == '11100192' and bool(re.fullmatch(r'\d{4} constant dollars', d['unit']))


def benefits(d):
    from import_checks import count
    total = 0
    annual = dict(cpp=12, oas=12, ccb=12, cgeb=4, gst=4, cdb=12, vdp=12,
                  nlds=12, acfb=4, otb=12, cwb=3)
    for key, program in d['programs'].items():
        dates = program['dates']
        region = {'nlds': 'NL', 'otb': 'ON', 'acfb': 'AB'}.get(key, 'CA')
        anchor = 'Canada-child-benefit' if key == 'ccb' else key
        if (not dates or dates != sorted(set(dates)) or program['region'] != region
                or program['source'] != d['source'] + '#' + anchor):
            return False
        # The federal transition divides the 2026 quarterly schedule between
        # two program IDs. Historical GST dates stay when its panel is retired.
        for year, n in Counter(date.fromisoformat(day).year for day in dates).items():
            expected = 2 if year == 2026 and key in ('gst', 'cgeb') else annual[key]
            if n != expected:
                return False
        total += len(dates)
    return total == count(d['record_count']) and total > 0


def pay_grid(d):
    from import_checks import count, unique
    groups = [d, *d['also']]
    unique(level for g in groups for level in g['levels'])
    for group in groups:
        preset = group['default']
        if group['unit'] != 'annual salary' or group['currency'] != 'CAD':
            return False
        for schedule in group['levels'].values():
            # Multiple adjustments can take effect on one date. Their codes
            # distinguish them and every row must preserve the step columns.
            if not unique(r['code'] for r in schedule):
                return False
            dates = [date.fromisoformat(r['date']) for r in schedule]
            if dates != sorted(dates):
                return False
            width = len(schedule[0]['amounts'])
            for r in schedule:
                steps = r['amounts']
                if (not width or len(steps) != width or steps != sorted(steps)
                        or not all(count(v) for v in steps)):
                    return False
        selected = group['levels'][preset['level']]
        if (not 1 <= count(preset['step']) <= len(selected[0]['amounts'])
                or not {preset['from'], preset['to']} <= {r['date'] for r in selected}):
            return False
    return True


CHECKS = {
    'bankrates/snapshot.json': ('Bank of Canada series and observation dates', rate_tracks),
    'bankrates/international.json': ('Chilean and Turkish rate dates, coverage and policy changes', international_rates),
    'scorecard/data/scorecard.json': ('Survey forecasts against their dated policy decisions', scorecard),
    'metroeconomy/data/summary.json': ('Metro labour indicators and monthly coverage', metro),
    'fuelwindow/data/prices.json': ('Regulated fuel prices against saved provincial schedules', regulated_fuel),
    'fuelwindow/data/city-prices.json': ('Monthly fuel prices by city and latest coverage', city_fuel),
    'wagewindow/data/index.json': ('Wage table columns, regions and occupation shards', wages),
    'wagewindow/data/cpi.json': ('Cost of living series, vectors and monthly coverage', cost_of_living),
    'budgetmirror/data/income-deciles.json': ('Income decile thresholds and suppressed values', deciles),
    'benefitcalendar/data/calendar.json': ('Payment dates by program and source year', benefits),
    'paygrid/data/rates.json': ('Salary steps, effective dates and default comparisons', pay_grid),
}
