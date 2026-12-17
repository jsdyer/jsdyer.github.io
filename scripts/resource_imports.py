"""Reconcile historical indexes and selected published tables for Admin."""
from datetime import date, timedelta
import hashlib
import json
import math
import re
import unicodedata


def groups(d, required):
    from import_checks import count, unique
    rows = d['groups']
    return (required <= unique(r['label'] for r in rows)
            and all(r['file'] == f'group-{i}.json' and count(r['count']) for i, r in enumerate(rows, 1))
            and sum(r['count'] for r in rows) == count(d['count']))


def ballots(d):
    # These completed elections are expected to remain in the archive.
    return groups(d, {'Federal 2015', 'Federal 2019', 'Federal 2021', 'Federal 2025', 'Ontario 2025',
                      'BC 2005', 'BC 2009', 'BC 2013', 'BC 2017', 'BC 2020', 'BC 2024'})


def bills(d):
    # A session can disappear and still leave the headline total unchanged.
    return groups(d, {'37-1', '37-2', '37-3', '38-1', '39-1', '39-2', '40-1', '40-2', '40-3',
                      '41-1', '41-2', '42-1', '43-1', '43-2', '44-1', '45-1'})


def species(d):
    return groups(d, {'Endangered', 'Extirpated', 'Special Concern', 'Threatened'})


def shortages(d):
    from import_checks import count, digest, instant, unique
    # The browser reads positional columns from blocks of up to 3,200 reports.
    schema = ('kind id din brand ingredient strength form maker status reported updated '
              'anticipated start estimate end planned stopped tier3').split()
    parts = unique(d['parts'])
    return (d['fields'] == schema and date.fromisoformat(d['edition']) <= instant(d['checked_at']).date()
            and digest(d['sha256']) and d['source'].endswith(f"/{d['edition']}-{d['sha256'][:12]}.json.gz")
            and 0 < len(parts) == (count(d['count']) + 3199) // 3200
            and all(re.fullmatch(r'reports-[0-9a-f]{16}\.json\.gz', x) for x in parts))


def panel(d, keys):
    from import_checks import count
    groups = d['groups']
    return (groups.keys() == keys
            and all(0 < count(g['count']) == count(g['areas']) * count(g['periods']) for g in groups.values())
            and sum(g['count'] for g in groups.values()) == count(d['count']))


def vacancies(d):
    if not panel(d, {'monthly', 'quarterly'}):
        return False
    monthly, quarterly = d['groups']['monthly'], d['groups']['quarterly']
    m = date.fromisoformat(monthly['latest'] + '-01')
    q = date.fromisoformat(quarterly['latest'] + '-01')
    return (q.month in (1, 4, 7, 10) and quarterly['label'] == f'{q.year} Q{q.month // 3 + 1}'
            and monthly['label'] == m.strftime('%B %Y'))


def insurance(d):
    a, b = d['groups']['characteristics'], d['groups']['history']
    return (panel(d, {'characteristics', 'history'}) and a['areas'] == b['areas']
            and date.fromisoformat(a['latest']) == date.fromisoformat(b['latest'])
            and a['label'] == b['label'] and a['periods'] <= b['periods'])


def votes(d):
    from import_checks import count, instant, unique
    # The same member may appear in many divisions, but only once per division.
    votes, members = count(d['vote_count']), count(d['unique_members'])
    return (0 < len(unique(d['sessions'])) <= votes
            and members > 0 and max(votes, members) <= count(d['participant_entries']) <= votes * members
            and date.fromisoformat(d['latest_vote_date']) <= instant(d['checked_at']).date())


def depots(d):
    from import_checks import count, unique
    sources, coverage = d['source_counts'], d['coverage']
    city, ns = coverage['calgary'], coverage['nova-scotia']
    both = count(city['both_sources'])
    closed = unique(ns['closed_source_ids'])
    # Calgary's directory is authoritative for operating locations. GIS-only
    # points are not extra sites. Mobile listings are already included in NS.
    return (sources.keys() == coverage.keys() and both > 0
            and count(coverage['manitoba']['active_rows']) == sources['manitoba']
            and count(city['gis_rows']) == both + len(unique(city['gis_only']))
            and sources['calgary'] == both + len(unique(city['directory_only']))
            and count(ns['explicitly_closed']) == len(closed)
            and count(ns['directory_rows']) == sources['nova-scotia'] + len(closed)
            and count(ns['mobile_listings']) <= sources['nova-scotia']
            and sum(map(count, sources.values())) == count(d['location_count'])
            and d['location_count'] + sum(count(m['location_count']) for m in d['manual'].values())
            == count(d['searchable_count']))


def programs(d):
    from import_checks import count, digest, unique
    rows = d['editions']
    ids = unique(r['id'] for r in rows)
    return (bool(ids) and [r['id'] for r in rows] == sorted(ids, reverse=True)
            and d['latest'] == rows[0]['id'] and count(d['program_count']) == rows[0]['count']
            and all(date.fromisoformat(r['id'] + '-01') and r['file'] == f"programs-{r['id']}.json"
                    and 0 < count(r['organizations']) <= count(r['count']) and digest(r['sha256']) for r in rows))


def bids(d):
    from import_checks import count, digest, instant
    # An unchanged CSV can get a new Last-Modified without changing the edition.
    edition = instant(d['edition_modified_at'])
    prior, checked = d['previous_source_modified_at'], instant(d['checked_at'])
    return (digest(d['csv_sha256']) and count(d['notice_count']) > 0
            and (prior is None or instant(prior) <= edition)
            and edition <= instant(d['changes_observed_at']) <= checked
            and edition <= instant(d['source_modified_at']) <= checked)


def buildings(d):
    from import_checks import count, instant
    # Vancouver rejects duplicate addresses. Other cities can have several
    # inspections or violations per address.
    return ({'vancouver', 'halifax', 'toronto', 'montreal'} <= d.keys()
            and d['vancouver']['source_rows'] == d['vancouver']['buildings']
            and all(0 < count(city['buildings']) <= count(city['source_rows'])
                    and instant(city['source_updated_at']) <= instant(city['checked_at']) for city in d.values()))


def pipelines(d):
    from import_checks import count, digest, instant, unique
    previous = instant(d['checkedAt'])
    if not unique(c['id'] for c in d['captures']):
        return False
    for c in d['captures']:
        rows = c['sources']
        key = hashlib.sha256(json.dumps(rows, sort_keys=True).encode()).hexdigest()[:24]
        stamp = instant(c['capturedAt'])
        if (stamp > previous or key != c['id'] or c['file'] != f'captures/{key}.json.gz'
                or not unique(s['id'] for s in rows) or not unique(s['url'] for s in rows)
                or sum(count(s['rowCount']) for s in rows) != count(c['rowCount'])):
            return False
        for source in rows:
            if (not source['rowCount'] or not digest(source['sha256'])
                    or date.fromisoformat(source['firstMonth'] + '-01') > date.fromisoformat(source['lastMonth'] + '-01')):
                return False
        previous = stamp
    return True


def benefit_year(d):
    from import_checks import count, instant
    tax = count(d['latest_reference_tax_year'])
    # A postal prefix may cross provincial boundaries.
    return (d['latest_benefit_year'] == f'{tax + 1}–{tax + 2}' and count(d['edition_count']) > 0
            and 0 < count(d['latest_fsa_count']) <= count(d['latest_province_fsa_rows'])
            and instant(d['latest_pdf_checked_at']) <= instant(d['checked_at']))


def convictions(d):
    from import_checks import count, digest, instant
    stamp = instant(d['checked_at'])
    end = stamp.date()
    # The registry uses a calendar anniversary, with Feb 29 falling back to Feb 28.
    start = end.replace(year=end.year - 5, day=28 if (end.month, end.day) == (2, 29) else end.day)
    first, last = map(date.fromisoformat, (d['workbook_first_date'], d['workbook_last_date']))
    return (d['id'] == stamp.strftime('%Y%m%dT%H%M%SZ') and (d['start'], d['end']) == (str(start), str(end))
            and first <= last <= end and start <= last and 0 < count(d['records']) <= count(d['workbook_rows'])
            and (first >= start) == (d['records'] == d['workbook_rows'])
            and digest(d['workbook_sha256']) and digest(d['records_sha256'])
            and d['file'] == 'records-' + d['records_sha256'] + '.json')


def duty(d):
    from import_checks import count, digest, unique
    chapters = d['chapters']
    # Chapter 77 is reserved. Headings and subheadings also count as rows.
    return (chapters.keys() == {f'{i:02}' for i in range(1, 100) if i != 77}
            and count(d['chapter_count']) == len(chapters) and digest(d['workbook_sha256'])
            and all(r['url'].endswith(f'/ch{k}-eng.html') and count(r['row_count']) for k, r in chapters.items())
            and sum(r['row_count'] for r in chapters.values()) == count(d['row_count'])
            and 0 < count(d['item_count']) <= d['row_count'] - count(d['suffix_count'])
            and 'MFN' in unique(d['treatments']) and 0 < len(unique(d['verified_examples'])) <= d['suffix_count']
            and all(x[:2] in chapters and re.fullmatch(r'\d{4}(?:\.\d{2}){3}', x) for x in d['verified_examples']))


def herring(d):
    from import_checks import count, digest
    return (0 < count(d['locations']) <= count(d['records']) and digest(d['sha256'])
            and 0 < count(d['first_season']) <= count(d['last_season']) == count(d['edition'])
            and d['source'].endswith(f"/Pacific_herring_spawn_index_data_{d['edition']}_EN.csv"))


def phac_pair(pair):
    from import_checks import count
    # A missing report and a report with one or both values suppressed differ.
    if pair is None:
        return True
    positives, tested = pair
    return ((positives is None or count(positives) >= 0) and (tested is None or count(tested) >= 0)
            and (positives is None or tested is None or positives <= tested))


def phac_weeks(year):
    # PHAC weeks end Saturday. Week one contains Jan 4, seasons start in week 35.
    def first(y):
        anchor = date(y, 1, 4)
        return anchor + timedelta(days=(5 - anchor.weekday()) % 7)

    start, next_year = first(year), first(year + 1)
    return [[i + 1, str(origin + timedelta(weeks=i))]
            for origin, indices in ((start, range(34, (next_year - start).days // 7)), (next_year, range(34)))
            for i in indices]


def phac_hospital(h):
    from import_checks import count, instant
    # Figure 1 has four all-age series. CNISP publishes the Sunday start.
    # Every stored observation must instead be the lab week ending Saturday.
    names = {'Influenza A', 'Influenza B', 'RSV', 'COVID-19'}
    end = date.fromisoformat(h['through'])
    start = date(2024, 8, 10)
    if (end < date(2026, 12, 5) or end.weekday() != 5 or h.get('stale')
            or not end <= date.fromisoformat(h['released']) <= instant(h['checked']).date()
            or set(h['sites']) != names or not all(0 < count(n) < 1000 for n in h['sites'].values())
            or h['page'] != 'https://health-infobase.canada.ca/cnisp/viral-respiratory-infections.html'
            or not h['url'].startswith('https://health-infobase.canada.ca/api/cnisp-vri/query?')):
        return False
    weeks = h['weeks']
    if not count(h['count']) == len(weeks) == 1 + (end - start).days // 7:
        return False
    for i in range(len(weeks)):
        row = weeks[(start + timedelta(weeks=i)).isoformat()]
        if row.keys() != names or not all(type(x) in (int, float) and math.isfinite(x)
                                           and 0 <= x <= 1000 for x in row.values()):
            return False
    return hashlib.sha256(json.dumps(weeks, sort_keys=True, separators=(',', ':')).encode()).hexdigest() == h['digest']


def respiratory(d):
    from import_checks import count, instant, unique
    areas = unique(d['areas'])
    viruses = d['viruses'].keys()
    full, current = d['seasons'], d['current']
    checked = instant(d['checked_at'])
    if (not phac_hospital(d['hospital']) or 'Canada' not in areas or not {'flu', 'rsv', 'sarscov2'} <= viruses
            or d['source_edition'] != full[0]['released']
            or count(d['count']) != sum(len(s['weeks']) for s in full)):
        return False
    previous = None
    for s in [*reversed(full), *([current] if current is not None else [])]:
        weeks = s['weeks']
        year = int(s['label'][:4])
        calendar = phac_weeks(year)
        if (s['label'] != f'{year}-{(year + 1) % 100:02}' or (previous and previous != year - 1)
                or not weeks or s['values'].keys() != areas or any(type(pair[0]) is not int for pair in weeks)):
            return False
        previous = year
        if s is current:
            if (s['released'] is not None or s['partial'] is not True or calendar[:len(weeks)] != weeks
                    or date.fromisoformat(weeks[-1][1]) > checked.date()):
                return False
        elif weeks != calendar or not date.fromisoformat(weeks[-1][1]) <= date.fromisoformat(s['released']) <= checked.date():
            return False
        for area, series in s['values'].items():
            if series.keys() != viruses:
                return False
            for values in series.values():
                if len(values) != len(weeks) or not all(map(phac_pair, values)):
                    return False
                if area == 'Canada' and (None in values or not any(p is not None and n for p, n in values)):
                    return False

    # Replay each saved change against the provisional table. The final archive
    # may legitimately differ from an earlier provisional release.
    if current is not None:
        expected = {(day, area, virus): pairs[i] for area, series in current['values'].items()
                    for virus, pairs in series.items() for i, (_, day) in enumerate(current['weeks'])}
        seen = {}
        last, through = None, ''
        for capture in d['revisions'][current['label']]:
            stamp = instant(capture['checked'])
            if ((last and stamp <= last) or stamp > checked or capture['through'] < through
                    or date.fromisoformat(capture['through']) > stamp.date()):
                return False
            last, through = stamp, capture['through']
            changed = set()
            for day, area, virus, pair in capture['rows']:
                key = day, area, virus
                if day > through or key in changed or key not in expected or not phac_pair(pair):
                    return False
                seen[key] = pair
                changed.add(key)
            if through not in {day for _, day in current['weeks']} or len(seen) != sum(k[0] <= through for k in expected):
                return False
        if seen != expected or last != checked:
            return False
    return True


def sightlines(d, table):
    from import_checks import unique
    if (date.fromisoformat(d['retrieved']) != date.fromisoformat(table['retrieved'])
            or not {'vancouver', 'halifax', 'ottawa'} <= table['cities'].keys()):
        return False
    for city in table['cities'].values():
        west, south, east, north = city['bounds']
        if (not -180 <= west < east <= 180 or not -90 <= south < north <= 90
                or city['default'] not in unique(r['id'] for r in city['records'])):
            return False
        for r in city['records']:
            if not r['rings'] or not all(name and west <= x <= east and south <= y <= north
                                         for name, x, y in r.get('origins', [])):
                return False
            for ring in r['rings']:
                if (len(ring) < 4 or ring[0] != ring[-1] or len(set(map(tuple, ring))) < 3
                        or not all(west <= x <= east and south <= y <= north for x, y in ring)):
                    return False
    return True


def grain(d, table):
    from import_checks import count, digest, unique
    years, crops, stations = table['years'], table['crops'], table['stations']
    first = int(d['first_year'][:4])
    if (not years or count(d['years']) != len(years) or d['first_year'] != years[0]
            or not years[-1] == d['last_year'] == d['edition'] or not digest(d['sha256'])
            or years != [f'{y}-{y + 1}' for y in range(first, first + len(years))]
            or crops != sorted(unique(crops)) or len(crops) != count(d['crops']) or len(stations) != count(d['stations'])
            or unique(d['provinces']) != {s['province'] for s in stations}):
        return False
    unique((s['province'], s['name']) for s in stations)
    total, used, reported = 0, set(), set()
    for station in stations:
        if not station['name'].strip() or len(station['years']) != len(years) or not any(station['years']):
            return False
        for year, points in zip(years, station['years']):
            if points is None:
                continue
            # Each station-year packs alternating zero-based crop IDs and kilograms.
            if not isinstance(points, list) or not points or len(points) % 2 or points[::2] != sorted(set(points[::2])):
                return False
            for crop, kg in zip(points[::2], points[1::2]):
                if count(crop) >= len(crops):
                    return False
                count(kg)
                used.add(crop)
                reported.add(year)
                total += 1
    return total == count(d['records']) and len(used) == len(crops) and len(reported) == len(years)


def pet_names(d, table):
    from import_checks import count, instant, unique
    years = {int(k[:4]) for k in table}
    if (date.fromisoformat(d['source_refresh']) > instant(d['checked_at']).date()
            or table.keys() != {f'{y}-{a}' for y in range(min(years), max(years) + 1) for a in ('cat', 'dog')}):
        return False
    total = 0
    for key, series in table.items():
        historical = int(key[:4]) < 2020
        if series['kind'] != ('historical' if historical else 'published') or not unique(r[0] for r in series['rows']):
            return False
        # Historical workbooks use tied competition ranks. Toronto's newer CSV
        # uses consecutive positions even when counts tie.
        previous = None
        for position, (_, n, rank) in enumerate(series['rows'], 1):
            if not count(n) or (previous is not None and n > previous):
                return False
            if not historical or previous != n:
                expected = position
            if count(rank) != expected:
                return False
            previous = n
            total += 1
    return total == count(d['count'])


def trawls(d, table):
    from import_checks import count, digest, unique
    start, stop = date.fromisoformat(d['start']), date.fromisoformat(d['through'])
    years, observed = table['years'], unique(table['observed'])
    # The taxonomic dictionary includes species absent from this survey.
    return (start <= stop <= date.fromisoformat(d['retrieved']) and digest(d['sha256'])
            and years == sorted(unique(years)) and (years[0], years[-1]) == (start.year, stop.year)
            and len(years) == count(d['years']) <= count(d['records'])
            and len(observed) == count(d['observed_taxa']) <= count(d['catches']) <= len(observed) * d['records']
            and str(table['defaultCode']) in observed and table['shortcuts'].keys() <= observed
            and observed <= table['taxa'].keys() and all(any(table['taxa'][code]) for code in observed))


def food_banks(d, table):
    from import_checks import count, instant, unique
    records = table['records']
    dates = [date.fromisoformat(r['updated']) for r in records]
    return (instant(d['checked_at']) == instant(table['checked_at'])
            and 0 < len(unique(r['id'] for r in records)) == count(d['count'])
            and all(r['id'].isdigit() and r['city'].strip() and r['name'].strip() for r in records)
            and len({r['city'] for r in records}) == count(d['localities'])
            and min(dates).isoformat() == d['oldest_record_date'] and max(dates).isoformat() == d['latest_record_date'])


def dose(d, table):
    from import_checks import count, digest, unique
    stations, sources = table['stations'], table['sources']
    if (len(stations) != count(d['stations']) or not unique(s['url'] for s in sources.values())
            or not all(digest(s['sha256']) for s in sources.values())):
        return False
    total, dates, measured = 0, set(), set()
    for key, station in stations.items():
        label = station['system'] + ' ' + station['name']
        plain = unicodedata.normalize('NFKD', label).encode('ascii', 'ignore').decode().lower()
        if (not station['months'] or not station['name'] or not station['system']
                or key != re.sub(r'[^a-z0-9]+', '-', plain).strip('-')):
            return False
        for month, values in station['months'].items():
            date.fromisoformat(month + '-01')
            if month[:4] not in sources or not isinstance(values, list) or len(values) != 4:
                return False
            for v in values:
                if v not in (None, '-', 'x'):
                    count(v)
            if type(values[3]) is int:
                measured.add(month[:4])
            dates.add(month)
            total += 1
    return (measured == sources.keys() and total == count(d['count'])
            and min(dates) == d['first'] and max(dates) == d['last'])


def members(d, table):
    from import_checks import count, unique
    reports = table['reports']
    if (table['categories'] != ['Salaries', 'Travel', 'Hospitality', 'Contracts']
            or not 0 < len(unique(r['id'] for r in reports)) == count(d['quarters'])
            or reports[-1]['end'] != d['latest_period_end']):
        return False
    previous, total = None, 0
    for report in reports:
        start, end = date.fromisoformat(report['start']), date.fromisoformat(report['end'])
        q = start.month // 3 or 4
        year = start.year if q == 4 else start.year + 1
        if (start.day != 1 or start.month not in (1, 4, 7, 10)
                or end != date(start.year, start.month + 2, 30 if q <= 2 else 31)
                or report['id'] != f'{year}-q{q}' or (previous and start - previous != timedelta(days=1))
                or not unique((r[0], r[1]) for r in report['rows'])):
            return False
        previous = end
        for row in report['rows']:
            # Currency is signed integer cents. Credits are legitimate.
            if not row[0] or not row[1] or len(row) != 7 or any(type(v) is not int for v in row[3:]):
                return False
            total += 1
    return total == count(d['count'])


def bursts(d, table):
    from import_checks import count, unique
    rows, counts = table['events'], table['counts']
    return (d['source_release'] == table['version'] and all(count(r['components']) for r in rows)
            and 0 < len(unique(r['id'] for r in rows)) == count(counts['bursts']) == count(d['bursts'])
            and sum(r['components'] for r in rows) == count(counts['rows'])
            and sum(r['components'] for r in rows if r['source']) == count(counts['repeat_rows'])
            and len({r['source'] for r in rows if r['source']}) == count(counts['repeating_sources']))


CHECKS = {
    'ballothistory/data/index.json': ('election coverage, district totals and files', ballots),
    'billclock/data/index.json': ('parliamentary sessions, bill totals and files', bills),
    'saraatlas/data/index.json': ('species by legal status and group file', species),
    'shortagediary/data/status.json': ('shortage report columns, edition checksum and file count', shortages),
    'respiratoryseasons/data/index.json': ('weekly test counts, revisions, hospital release dates and all four hospital rates', respiratory),
    'vacancywindow/data/index.json': ('monthly and quarterly area coverage and period labels', vacancies),
    'eidesk/data/index.json': ('regional history and current benefit periods', insurance),
    'voterecord/data/status.json': ('division and member counts against participation', votes),
    'depotfinder/data/status.json': ('directory and map matches, exclusions and searchable locations', depots),
    'programshelf/data/status.json': ('program workbooks, edition files and latest totals', programs),
    'bidwindow/data/status.json': ('tender changes against retained and latest source editions', bids),
    'buildingreport/data/status.json': ('city building counts against dated source rows', buildings),
    'pipepulse/data/index.json': ('pipeline capture fingerprints and monthly source totals', pipelines),
    'fsaprofile/data/status.json': ('benefit period, reference tax year and postal coverage', benefit_year),
    'enforcementledger/data/status.json': ('five-year conviction window, workbook totals and file checksum', convictions),
    'dutycheck/data/status.json': ('tariff chapter links, row totals and verification examples', duty),
    'herringshore/data/status.json': ('herring seasons, location counts and source edition', herring),
}


COMPANIONS = {
    'sightlines/data/refresh.json': ('sightlines/data/views.json', 'protected view IDs, closed boundaries and map extents', sightlines),
    'prairiegrain/data/status.json': ('prairiegrain/data/grain.json', 'station, crop and year delivery records', grain),
    'petnamewaves/data/status.json': ('petnamewaves/data/names.json', 'annual cat and dog ranks, ties and totals', pet_names),
    'trawldeck/data/status.json': ('trawldeck/data/index.json', 'survey years and observed species codes', trawls),
    'foodaccessatlas/data/status.json': ('foodaccessatlas/data/directory.json', 'food bank IDs, localities and record dates', food_banks),
    'backgrounddose/data/status.json': ('backgrounddose/data/catalogue.json', 'dose station IDs, monthly values and sources', dose),
    'memberledger/data/status.json': ('memberledger/data/catalogue.json', 'quarterly member and riding records and cost columns', members),
    'burstboard/data/status.json': ('burstboard/data/catalogue.json', 'burst IDs, components and repeating sources', bursts),
}
