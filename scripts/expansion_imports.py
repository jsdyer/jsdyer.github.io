"""Check expansion records in memory. Only the fixed companion paths below are read."""
from collections import Counter
from datetime import date, datetime, timedelta
from hashlib import sha256
import json
import math
import re
from urllib.parse import urlsplit


def fingerprint(rows):
    return sha256(json.dumps(rows, ensure_ascii=False, separators=(',', ':')).encode()).hexdigest()


def heritage(d):
    from import_checks import count, unique
    records = d['sites']
    through = date.fromisoformat(d['checked']).year
    # A transnational inscription gets one ID, regardless of the number of countries.
    return (urlsplit(d['source']).netloc == 'data.unesco.org' and '/whc001/' in d['source']
            and len(unique(r['id'] for r in records)) == count(d['count']) > 0
            and fingerprint(records) == d['digest']
            and {r['kind'] for r in records} == {'Cultural', 'Natural', 'Mixed'}
            and records == sorted(records, key=lambda r: (r['year'], r['name']))
            and all(re.fullmatch('[1-9][0-9]*', r['id']) and r['name'].strip()
                    and 1978 <= count(r['year']) <= through and isinstance(r['countries'], list)
                    and unique(s.strip() for s in r['countries']) for r in records))


def journeys(d):
    from import_checks import count, digest, instant, unique
    years, docks = d['years'], d['docks']
    as_of = instant(d['checked_at']).date()
    first, last = int(min(years)), int(max(years))
    if (d['schema'] != 1 or not 2025 <= first <= last <= as_of.year
            or set(years) != {str(y) for y in range(first, last + 1)}
            or sum(count(y['count']) for y in years.values()) != count(d['count'])
            or d['start'] not in unique(d['examples'])):
        return False
    bands = set()
    for year, r in years.items():
        archive = urlsplit(r['url'])
        start, end = date.fromisoformat(r['first']), date.fromisoformat(r['last'])
        n = r['count']
        m, a = map(count, r['morning'])
        p, b = map(count, r['evening'])
        bands.add((m, a, p, b, len(r['hashes'])))
        if (r['year'] != year or str(start.year) != year or start.year != end.year or not start <= end <= as_of
                or archive.netloc != 'opendata.toronto.ca' or archive.scheme != 'https'
                or not archive.path.endswith('/bikeshare-ridership-'+year+'.zip')
                or not n or sum(count(r[k]) for k in ('paired', 'same', 'excluded', 'unknown')) != n
                or not count(r['repeated_names']) <= n or n + count(r['outside_year']) != sum(map(count, r['files'].values()))
                or not all(name.lower().endswith('.csv') for name in r['files'])
                or not 0 <= m < a <= p < b <= 24 or not r['hashes'] or not all(map(digest, r['hashes']))
                or not r['names'] or any(not re.fullmatch('[1-9][0-9]*', key) or not isinstance(names, list)
                                         or not unique(n.strip() for n in names) for key, names in r['names'].items())):
            return False
    # Docks are optional and may predate a successful annual import. A common
    # label is never sufficient to identify a dock or a departure station.
    station_ids = unique(v[0] for v in docks['stations'].values())
    return (len(bands) == 1 and str(count(d['start'])) in years[str(last)]['names']
            and all(any(str(count(key)) in r['names'] for r in years.values()) for key in d['examples'])
            and (not station_ids or instant(docks['checked']) <= instant(d['checked_at']))
            and all(re.fullmatch('[1-9][0-9]*', code) and re.fullmatch('[0-9a-f]{32}', key) and name.strip()
                    for code, (key, name) in docks['stations'].items()))


def plastics(d):
    from import_checks import count, digest
    groups = d['groups']
    # Concentrations, pellets and sediment are different measurements. Only
    # reconcile the number of samples, never the values or the units.
    return (d['schema'] == 1 and digest(d['sha256']) and d['doi'] == 'https://doi.org/10.25921/v8gj-k896'
            and d['source'].startswith('https://services2.arcgis.com/')
            and '/Hub_Microplastics_Replace/FeatureServer/0' in d['source']
            and set(groups) == {'Beach', 'Nurdle Patrol', 'Ocean Sediment', 'Ocean Subsurface', 'Ocean Surface'}
            and min(map(count, groups.values())) > 0 and sum(groups.values()) == count(d['count'])
            and 0 < count(d['accessions']) <= d['count'] and 0 < count(d['methods']) <= d['count']
            and count(d['zeros']) <= d['count'] and count(d['canadian_pellets']) <= groups['Nurdle Patrol']
            and date.fromisoformat(d['first']) <= date.fromisoformat(d['last'])
            <= date.fromisoformat(d['edition']) <= date.fromisoformat(d['checked']))


# Position is significant. The result files encode substances and sample
# types as dictionary offsets. Append future definitions after existing ones.
SUBSTANCES = [('Lead', 'UG/L'), ('Nitrate + Nitrite (as nitrogen)', 'MG/L'), ('Fluoride', 'MG/L'),
              ('Arsenic', 'UG/L'), ('Barium', 'UG/L'), ('Boron', 'UG/L'), ('Mercury', 'UG/L'),
              ('Benzene', 'UG/L'), ('Microcystin', 'UG/L')]
SAMPLES = ['DISTRIBUTED DRINKING WATER', 'TREATED SURFACE WATER', 'TREATED GROUND WATER']


def water(d):
    from import_checks import count, digest, unique
    sites, years = d['sites'], d['years']
    if (d['schema'] != 1 or not 1900 <= count(d['start']) <= count(d['end']) < date.fromisoformat(d['checked']).year
            or set(years) != {str(y) for y in range(d['start'], d['end'] + 1)}
            or len(sites) != count(d['systems']) or sum(count(v[1]) for v in sites.values()) != count(d['count'])
            or any(not re.fullmatch('[0-9]{9}', k) or not n or not name.strip() for k, (name, n, _) in sites.items())
            or set(d['hashes']) != {s[-2:] for s in sites} or not all(map(digest, d['hashes'].values()))
            or not unique(name for name, unit, definition in d['parameters'])
            or any(unit not in ('UG/L', 'MG/L') or not definition.strip() for _, unit, definition in d['parameters'])
            or [(name, unit) for name, unit, _ in d['parameters'][:len(SUBSTANCES)]] != SUBSTANCES
            or d['types'] != SAMPLES):
        return False
    unique(y['sha256'] for y in years.values())
    unique(y['url'] for y in years.values())
    kept = 0
    for year, y in years.items():
        main, extra = y['files']
        if (not digest(y['sha256']) or not y['url'].startswith(('https://files.ontario.ca/', 'https://data.ontario.ca/'))
                or main['repeated'] or not main['kept'] or extra['repeated'] > main['kept']
                or 'microcystin' not in extra['file'].lower() or 'microcystin' in main['file'].lower()):
            return False
        for sheet in (main, extra):
            if (not sheet['sheet'] or year not in sheet['file'] or not sheet['file'].lower().endswith('.xlsx')
                    or not count(sheet['rows']) or sheet['rows'] != sum(
                        count(sheet[k]) for k in ('blank', 'noHistory', 'otherType', 'otherTest', 'kept', 'repeated'))):
                return False
            kept += sheet['kept']
    return kept == d['count'] > 0


def library(d):
    from import_checks import count, digest, unique
    branches, other = d['branches'], d['other']
    checked = date.fromisoformat(d['retrieved'])
    if (d['schema'] != 1 or not branches or set(branches) & other.keys() or not {'VIR','BKONE'} <= other.keys()
            or set(d['sources']) != {'directory','visits','loans'} or not unique(v['url'] for v in d['sources'].values())
            or not all(digest(s['sha256']) and urlsplit(s['url']).netloc == 'ckan0.cf.opendata.inter.prod-toronto.ca'
                       and datetime.fromisoformat(s['metadata']).date() <= checked for s in d['sources'].values())
            or sum(len(v['rows']) for v in branches.values()) != count(d['count'])
            or sum('successor' not in v for v in branches.values()) != count(d['physical'])):
        return False
    for code, item in branches.items():
        if item['physical'] is not True or not item['name'].strip() or type(item['hub']) is not bool:
            return False
        for field, back in [('successor','earlier'), ('earlier','successor')]:
            if field in item and (item[field] == code or branches[item[field]].get(back) != code):
                return False
    totals = {'visits': [], 'loans': []}
    yearly = Counter()
    for code, rows in {**other, **{k:v['rows'] for k,v in branches.items()}}.items():
        if (not re.fullmatch('[A-Z0-9]{1,10}', code) or not rows or
                [r[0] for r in rows] != sorted(unique(r[0] for r in rows))):
            return False
        for year, visits, loans in rows:
            if not 1900 < count(year) <= checked.year or (visits is None and loans is None):
                return False
            for key, value in [('visits', visits), ('loans', loans)]:
                if value is None:
                    continue
                # One fractional High Park visit estimate is in the city CSV.
                if (code, year, key, value) != ('HP', 2024, 'visits', 151483.5271):
                    count(value)
                totals[key].append(value)
                if code in branches:
                    yearly[year, key] += 1
    for key, values in totals.items():
        number, total = d['totals'][key]
        if len(values) != count(number) or not math.isclose(math.fsum(values), total, rel_tol=0, abs_tol=1e-6):
            return False
    first, last = min(yearly)[0], max(yearly)[0]
    return all(yearly[year, key] >= count(d['physical']) * .9
               for year in range(first, last + 1) for key in totals)


def calendar(d):
    from import_checks import count, unique
    rows, periods = d['records'], d['quarters']
    checked = date.fromisoformat(d['checked'])
    if (not periods or len(unique(r['id'] for r in rows)) != count(d['count'])
            or sha256(json.dumps(rows, ensure_ascii=False, separators=(',', ':'), sort_keys=True).encode()).hexdigest()
            != d['digest']):
        return False
    years = sorted(map(int, periods))
    if not 1900 <= years[0] <= years[-1] < checked.year or years != list(range(years[0], years[-1]+1)):
        return False
    actual = {str(year): [0]*4 for year in years}
    for row in rows:
        day = date.fromisoformat(row['date'])
        pc = row['id']
        if (not re.fullmatch(str(day.year)+r'-[0-9]{4}', pc) or not (row['title'].strip() or row['summary'].strip())
                or not re.fullmatch(r'https://orders-in-council\.canada\.ca/attachment\.php\?attach=[0-9]+&lang=en&pc-number='+pc,
                                    row['source_url'])):
            return False
        actual[str(day.year)][(day.month-1)//3] += 1
    return actual == periods and all(count(n) for quarter in periods.values() for n in quarter)


MONTHS = 'January February March April May June July August September October November December'.split()
MONTH = 'wages-listing-industry-month'
QUARTER = 'wages-listing-industry-quarter'


def number(value):
    return type(value) in (float, int) and math.isfinite(value)


def settlements(d):
    from import_checks import count, unique
    end, industries = date.fromisoformat(d['asOf']), d['industries']
    if (not unique(r['id'] for r in d['records']) or not {MONTH, QUARTER, 'terms', 'expiry', 'cpi'} <= d['sources'].keys()
            or d['sources']['cpi'] != 'https://coolcode.ca/wagewindow/data/cpi.json'
            or any(not d['sources'][k].endswith('/wages/'+k+'.html') for k in (MONTH, QUARTER))):
        return False
    # Monthly and quarterly tables overlap. Each agreement appears once in
    # the list and contributes to every published period containing its date.
    months, quarters = [], []
    for i in range(12):
        year, month = divmod(12*end.year+end.month-1-i, 12)
        months.append(f'{MONTHS[month]} {year}')
    for i in range(4):
        year, quarter = divmod(4*end.year+end.month//3-1-i, 4)
        quarters.append(f'Q{quarter+1} {year}')
    coverage = {k:[0,0] for k in months+quarters}
    workers, deals, prior = Counter(), Counter(), set()
    for r in d['records']:
        key, sector, n = r['id'], r['industry'], count(r['employees'])
        day = date.fromisoformat(r['settled'])
        month = f'{MONTHS[day.month-1]} {day.year}'
        quarter = f'Q{(day.month-1)//3+1} {day.year}'
        if (not re.fullmatch('[0-9]{5}-[0-9]{2}', key) or n < 500 or day > end
                or sector not in industries or sector == 'All industries' or not r['employer'].strip()
                or not number(r['months']) or r['months'] <= 0 or type(r['cola']) is not bool
                or len(r['increases']) != 3 or r['increases'][0] is None
                or any(v is not None and (not number(v) or abs(v)>100) for v in r['increases']+[r['annual']])
                or r['source'] not in (MONTH, QUARTER)
                or (month if r['source']==MONTH else quarter) not in coverage):
            return False
        expiry = date.fromisoformat(r['expires'])
        # A retrospective settlement can follow its own expiry.
        if 'start' in r and date.fromisoformat(r['start']) > expiry:
            return False
        if 'previous' in r:
            old = r['previous']
            if (not re.fullmatch(key[:6]+'[0-9]{2}', old['id']) or old['id'] in prior
                    or int(old['id'][-2:])+1 != int(key[-2:])
                    or date.fromisoformat(old['expires'])+timedelta(days=1) != date.fromisoformat(r['start'])):
                return False
            prior.add(old['id'])
        for y in (day.year-1, day.year):
            value = d['cpi'][f'{y}-{day.month:02}']
            if not number(value) or not 0 < value < 1000:
                return False
        for label in (month, quarter):
            if label in coverage:
                coverage[label][0] += 1
                coverage[label][1] += n
        if day.year == end.year:
            for industry in (sector, 'All industries'):
                workers[industry] += n
                deals[industry] += 1
    if coverage != d['coverage'] or 'All industries' not in industries:
        return False
    for k, history in industries.items():
        if set(history) != {str(y) for y in range(end.year-9, end.year+1)}:
            return False
        if any(v is not None and (not number(v) or abs(v)>100)
               for record in history.values() for v in (record['annual'], record['firstYear'])):
            return False
        recent = history[str(end.year)]
        if deals[k] != recent['agreements'] or workers[k] != recent['employees']:
            return False
    return all(count(record[key]) == sum(count(v[year][key]) for k,v in industries.items() if k != 'All industries')
               for year, record in industries['All industries'].items() for key in ('employees','agreements'))


FORMATS = ['BOOK','EBOOK','AUDIOBOOK','SOUNDDISC']


def shelf(d):
    from import_checks import count, unique, instant, month_index
    checked = instant(d['checked']).strftime('%Y-%m')
    if d['schema'] != 1 or d['formats'] != FORMATS or not unique(b['id'] for b in d['books']):
        return False
    for b in d['books']:
        if not b['title'].strip() or not b['author'].strip() or not b['months']:
            return False
        for month, values in b['months'].items():
            if (not '2005-04' <= month <= checked or not month_index(month) or len(values) != len(FORMATS)
                    or not any(values) or not all(value is None or count(value)>0 for value in values)):
                return False
    return True


def checkouts(table, raw):
    from import_checks import count, unique
    if (table['checked'] != raw['checked_at'] or not shelf(table)
            or unique(b['id'] for b in raw['books']) != {b['id'] for b in table['books']}):
        return False
    by_id = {b['id']: b for b in raw['books']}
    for book in table['books']:
        source = by_id[book['id']]
        values = Counter()
        for group in source['groups']:
            for month, n in group['months'].items():
                values[month, group['format']] += count(n)
        # A missing format-month has no entry. Treating a gap as zero changes the comparison.
        visible = {(month, fmt): n for month, row in book['months'].items()
                   for fmt, n in zip(FORMATS, row) if n is not None}
        if (source['title'] != book['title'] or source['author'] != book['author']
                or dict(values) != visible or sum(values.values()) != count(source['checkouts'])):
            return False
    return True


def alberta(status, directory):
    from import_checks import count, unique, instant, month_index
    rows = directory['facilities']
    summary = {s['id']:count(s['record_count']) for s in status['sources']}
    if (status['checked_at'] != directory['checked_at'] or summary != dict(Counter(r['source'] for r in rows))
            or len(unique(r['id'] for r in rows)) != count(status['record_count']) or 'ab' not in summary):
        return False
    source, = [s for s in directory['sources'] if s['id']=='ab']
    info = source['inspections']
    start, end, baseline = (date.fromisoformat(info[k]) for k in ('start','end','baseline'))
    if (not baseline < end <= instant(source['checked_at']).date() or start.day != 1
            or month_index(info['end'][:7]) - month_index(info['start'][:7]) != 17
            or not 0 < count(info['comparable']) <= count(info['shared_ids']) <= summary['ab']):
        return False
    entries = []
    days = findings = undated = compared = changed = 0
    for r in rows:
        if r['source'] != 'ab':
            continue
        history, prior, capacity = r['ab_history'], r['ab_prior'], r['capacity']
        if (r['province'] != 'AB' or not re.fullmatch('ab-[a-f0-9]{32}', r['id']) or not history
                or history != sorted(history, reverse=True)):
            return False
        if capacity is not None:
            count(capacity)
        if prior is not None:
            count(prior)
            compared += 1
            changed += capacity is not None and capacity != prior
        visits = set()
        for when, reason, finding, action, remedy in history:
            if not any((when, reason, finding, action, remedy)):
                undated += 1
                continue
            if (not reason or not start <= date.fromisoformat(when) <= end
                    or (action or remedy) and not finding
                    or remedy and date.fromisoformat(remedy) < date.fromisoformat(when)):
                return False
            visits.add(when)
            findings += bool(finding)
        days += len(visits)
        entries.append([r['id'], r['name'], r['address'], capacity, prior, history])
    return (fingerprint(sorted(entries)) == info['sha256']
            and (days,findings,undated,compared,changed) == tuple(count(info[k]) for k in
                ('program_dates','finding_rows','undated_rows','comparable','capacity_changes')))


def inventory(index, snapshots):
    from import_checks import count, unique, instant
    programs = {'supervisa', 'visitor-outside-canada', 'work', 'study'}
    checked = instant(index['checkedAt']).date()
    if (not snapshots or not programs <= index['programs'].keys()
            or [s['asOf'] for s in snapshots] != sorted(unique(s['asOf'] for s in snapshots))):
        return False
    for s in snapshots:
        by_program = s['counts']
        # Only regular visitor visas and super visas belong in the TRV subtotal.
        if (set(by_program) != programs or min(map(count, by_program.values())) < 1
                or count(s['trvTotal']) != by_program['supervisa'] + by_program['visitor-outside-canada']
                or date.fromisoformat(s['asOf']) > checked or not s['source'].startswith(
                    'https://www.canada.ca/en/immigration-refugees-citizenship/corporate/transparency/committees/')):
            return False
    return True


def finances(status, rent):
    from import_checks import count, instant, unique
    editions, areas = status['rent_history'], status['cohorts_by_area']
    years = [count(e['year']) for e in editions]
    if (not years or years[0] != status['year'] or any(b != a-1 for a,b in zip(years,years[1:]))
            or not unique(e['source'] for e in editions) or editions != rent['editions']
            or set(rent['geos']) != set(areas) or len(rent['rows']) != count(status['industry_count'])):
        return False
    # The archive has its own matching and exclusion totals. The current
    # profile table narrows that population and uses aliases for some codes.
    for e in editions:
        if (not re.fullmatch('https://open[.]canada[.]ca/data/en/dataset/[0-9a-f-]{36}',e['source'])
                or not 1900 <= e['year'] <= instant(e['checked_at']).year or not count(e['records'])
                or count(e['invalid_means_excluded'])+e['records'] > count(e['matched'])
                or count(e['recovered_descriptors']) > e['matched']):
            return False
    codes = unique(code for r in rent['rows'] for code in [r['code'], *r['aliases']])
    if not all(re.fullmatch(r'(?:[0-9]{2,6}|31-33|44-45|48-49)', code) for code in codes):
        return False
    totals = Counter()
    for r in rent['rows']:
        if '00' not in r['areas'] or not r['name'].strip():
            return False
        for area, values in r['areas'].items():
            totals[area] += 1
            if (not count(values['n']) or type(values['profit']) is not int or type(values['rent']) is not int
                    or len(values['grades']) != 2 or not set(values['grades']) <= set('ABCDE')):
                return False
    return dict(totals) == areas and sum(totals.values()) == count(status['regional_cohorts'])


def evidence(url):
    address = urlsplit(url)
    return address.scheme == 'https' and address.hostname and not address.username and not re.search(r'\s',url)


def branches(d):
    from import_checks import REGIONS, count, unique
    reviewed = date.fromisoformat(d['reviewed'])
    banks, reports = d['banks'], d['reports']
    if not unique(v['name'].strip() for v in banks.values()):
        return False
    locations, represented, totals = set(), set(), Counter()
    for report in reports.values():
        if (not evidence(report['url']) or report['bank'] not in banks
                or not date.fromisoformat(report['fromDate']) <= date.fromisoformat(report['through']) <= reviewed):
            return False
    for section in ('records', 'notices'):
        for row in d[section]:
            kind = row['kind']
            if section == 'records':
                # A publication window is not an exact closure date.
                report = reports[row['report']]
                bank = report['bank']
                if kind not in ('closed','moved') or bool(row.get('destination')) != (kind=='moved'):
                    return False
                if 'effective' in row and (not row.get('reference')
                        or not report['fromDate'] == report['through'] == row['effective']):
                    return False
                if 'plan' in row and (not row.get('reference') or not date.fromisoformat(report['fromDate'])
                        <= date.fromisoformat(row['plan']) <= date.fromisoformat(report['through'])):
                    return False
                totals[row['report'],kind] += 1
            else:
                bank = row['bank']
                issued, plan = date.fromisoformat(row['issued']), date.fromisoformat(row['plan'])
                if (kind not in ('move','consolidation') or 'effective' in row or 'report' in row
                        or not row['destination'].strip() or not row['reference'] or issued > min(plan,reviewed)
                        or 'resume' in row and date.fromisoformat(row['resume']) < plan):
                    return False
            place = (bank, row['province'], *[re.sub(r'[^\w]', '', row[k].casefold()) for k in ('city','address')])
            if (not all(place) or place in locations or row['province'] not in REGIONS
                    or not all(evidence(row[k]) for k in ('reference','followup') if k in row)):
                return False
            locations.add(place)
            represented.add(bank)
    return (represented == set(banks) and bool(d['records'])
            and all(count(report[kind]) == totals[key,kind] for key,report in reports.items() for kind in ('closed','moved')))


def institutions(branches, register):
    bank_names = Counter(r['name'] for r in register if r['group']=='Banks')
    return bool(branches['banks']) and all(bank_names[v['name']]==1 for v in branches['banks'].values())


# Fixed NOAA editions. Pin the complete sorted source metadata (including
# column order, study IDs, raw-file hashes and DOIs) and the parsed samples
# separately. Re-review both pins if a new edition replaces either study.
ICE_PINS = {
    'gas': ('1047585607f6c2f378876297a867a4e7e51cb957ca731181adbd6ffbf099ebc8',
            '4aca2f3f76edc21505327c3ceec45ffdd9530dcdb2916f3c1fc9c4ce0af0d390'),
    'ice': ('0a171ca1813d7714ab863e2e85f8a94b19a9b8d5ce20f2229329c8711faf2988',
            'ab6a1c8debcc7c1c748a786081d817f6522d180975adfcb9d5408ecedee569c4'),
}


def deep_climate(d):
    from import_checks import count
    checked = date.fromisoformat(d['checked'])
    total = 0
    for kind, (source_digest, samples_digest) in ICE_PINS.items():
        series = d[kind]
        source, rows = series['source'], series['rows']
        if (fingerprint(dict(sorted(source.items()))) != source_digest
                or checked < date.fromisoformat(source['modified'])
                or not fingerprint(rows) == series['digest'] == samples_digest):
            return False
        # The clocks are independent. Count CO2 and temperature readings
        # separately, retaining missing ice measurements and valid zeroes.
        time, value = (0, 1) if kind == 'gas' else (2, 4)
        ages = [r[time] for r in rows]
        usable = sum(r[value] is not None for r in rows)
        if (not usable or usable != count(series['count']) or not all(map(number, ages))
                or any(b <= a for a, b in zip(ages, ages[1:]))):
            return False
        total += usable
    return count(d['schema']) == 1 and count(d['count']) == total


def drawer_revisions(d):
    from import_checks import count, digest, instant, period_index
    instant(d['checked'])
    periods = numeric = edits = 0
    for key, drawer in d['drawers'].items():
        if (not re.fullmatch('[a-z][a-z0-9_-]{0,49}', key) or not drawer['periods']
                or not drawer['name'].strip() or urlsplit(drawer['url']).scheme != 'https'):
            return False
        for month, version in drawer['periods'].items():
            period_index(month)
            changed = count(version['changed'])
            coverage = count(version['coverage'])
            same = count(version['same'])
            editions = count(version['editions'])
            first, last = version['first'], version['last']
            valid_files = {month[:4]+'.json', month[:7]+'.json', month[:3]+'0s.json'}
            if (changed + coverage + same == 0 or editions < 2 or version['file'] not in valid_files
                    or not digest(first) or not digest(last)
                    # The third or later edition can revert to the original.
                    or (first == last and (editions < 3 or changed or coverage))):
                return False
            periods += 1
            numeric += bool(changed)
            edits += changed
    return (0 < periods == count(d['count']) and numeric == count(d['numeric'])
            and edits == count(d['changes']))


# First month, reporting step, series per period, units and StatCan product.
# These are the reviewed dimensions, including suppressed values. Period counts
# and latest months can grow automatically. Survey gaps are source-specific.
DRAWER_GRIDS = {
    'cametals': ('2020-01', 1, 14, 'metric tonnes', '16100019'),
    'camineraltrade': ('1988-01', 1, 2*22, 'million CAD', '12100163'),
    'railfreight': ('1999-01', 1, 3*75, 'tonnes', '23100216'),
    'caemissions': ('1990-01', 12, 8, 'Mt CO₂e', None),
    'debtservice': ('1990-01', 3, 7, '%', '11100065'),
    'measures': ('2024-01', 12, 9, '%', None),
    'dayminutes': ('2022-01', None, 3744, 'minutes per day', '45100104'),
    'socialtime': ('1986-01', None, 180, 'minutes per day', '45100110'),
    'onbuildingenergy': ('2021-01', 12, 12, 'GJ/m²', None),
    'onbuildingghg': ('2021-01', 12, 12, 'kg CO₂e/m²', None),
    'wastedisposal': ('2002-01', 24, 12*3, 'tonnes', '38100032'),
    'wastediversion': ('2018-01', None, 12*18*3, 'tonnes', '38100179'),
    'wastesectors': ('2002-01', 24, 12*2, 'tonnes', '38100033'),
    'wasteearlier': ('2002-01', 24, None, 'tonnes', '38100034'),
}


def drawer_grids(drawers):
    from import_checks import count, digest, month_index
    for key, (start, step, size, unit, product) in DRAWER_GRIDS.items():
        r = drawers[key]
        periods = count(r['periods'])
        cadence = {1: 'month', 3: 'quarter'}.get(step, 'year')
        if (not periods or r['first'] != start or r['unit'] != unit or r['period'] != cadence
                or r.get('interval_months') != step or not digest(r['archive_sha256'])
                or r['complete_history'] is not True or periods < count(r['minimum_periods'])
                or product and r['feed'] != f'https://www150.statcan.gc.ca/n1/tbl/csv/{product}-eng.zip'):
            return False
        if step and month_index(r['last']) - month_index(start) != count(r['interval_months']) * (periods - 1):
            return False
        if key in ('dayminutes', 'socialtime'):
            years = r['years']
            if (periods != len(years) or years != sorted(set(map(count, years)))
                    or r['last'] != f'{years[-1]}-01' or start != f'{years[0]}-01'):
                return False
        if key == 'wastediversion':
            # 2018, 2020 and 2022, then at most one observation per year.
            if not r['last'].endswith('-01') or not 5 <= periods <= int(r['last'][:4]) - 2019:
                return False
        if key == 'wasteearlier':
            # Archived 2002, 2004–08 and 2010–16 definitions have different widths.
            if r['last'] != '2016-01':
                return False
            expected = (12*12 - 1) + 3*12*16 + 4*12*13
        else:
            # One school-year cohort ends earlier than the calendar-year series.
            expected = periods * size - int(key in ('onbuildingenergy', 'onbuildingghg'))
        if count(r['rows']) != expected:
            return False
    return all(drawers['onbuildingenergy'][k] == drawers['onbuildingghg'][k]
               for k in ('periods', 'last', 'rows', 'feed'))


def drawer_coverage(revisions, status):
    """Compare the built revision index with the status from this same release."""
    from import_checks import count, instant, period_index
    drawers = status['drawers']
    if instant(revisions['checked']) != instant(status['attempted']) or not drawer_grids(drawers):
        return False
    for key, entry in revisions['drawers'].items():
        row = drawers[key]
        rate = row.get('period', 'year' if key == 'licences' else 'month')
        # DigitalNZ dates are stored as January of the first year of each
        # decade. The revision index labels the observation, not its key.
        if key == 'nzdecades':
            expected = {f'{y}-01' for y in range(1850, 2011, 10)}
            if (rate != 'year' or row['interval_months'] != 120
                    or (row['first'], row['last']) != (min(expected), max(expected))
                    or row['periods'] != len(expected) or row['rows'] != 2 * len(expected)
                    or row['categories'] != {'images': 'Images', 'newspapers': 'Newspapers'}
                    or row['feed'] != 'https://api.digitalnz.org/v3/records.json'
                    or not entry['periods'].keys() <= expected):
                return False
            rate = 'decade'
        if (key != row['id'] or len(entry['periods']) > count(row['periods'])
                or entry['rate'] != rate
                or any(entry[k] != row.get(k, '') for k in ('name', 'publisher', 'url', 'unit', 'default'))):
            return False
        historical = row.get('complete_history') or row.get('adapter') in ('historical', 'profiles', 'experiments')
        first, last = map(period_index, (row['first'], row['last']))
        retained = 0
        for period, record in entry['periods'].items():
            if historical:
                bucket = period[:7] if entry['rate'] == 'day' else period[:3]+'0s'
            else:
                bucket = period[:7] if 'T' in period else period[:4]
            if (len(period) != len(row['first']) or not first <= period_index(period) <= last
                    or record['file'] != bucket+'.json'):
                return False
            # Added and removed rows both count toward coverage. Only unchanged
            # and numerically revised rows are guaranteed in the latest edition.
            retained += count(record['same']) + count(record['changed'])
        if retained > count(row['rows']):
            return False
    return True


def recent_figures(feed, index):
    """Do not mix a first-to-last difference with two adjacent saved editions."""
    from import_checks import count, instant, unique
    raw = json.dumps(feed, ensure_ascii=False, separators=(',', ':'), allow_nan=False) + '\n'
    if (sha256(raw.encode()).hexdigest() != index['latest_hash']
            or instant(feed['checked']) != instant(index['checked'])):
        return False
    expected = {}
    for key, drawer in index['drawers'].items():
        for period, info in drawer['periods'].items():
            many = info['editions'] > 2
            changes = count((info['adjacent'] if many else info)['changed'])
            if changes:
                expected[(key, period)] = (info['previous' if many else 'first'], info['last'], changes)
    totals = 0
    last = None
    for pair in feed['pairs']:
        key = (pair['drawer'], pair['period'])
        records = pair['records']
        saved = instant(pair['saved'])
        if (expected.pop(key, None) != (pair['first'], pair['last'], len(records))
                or instant(pair['observed']) > saved or (last and saved > last)
                or len(unique(r['id'] for r in records)) != len(records)):
            return False
        for row in records:
            if (not all(type(n) in (int, float) and math.isfinite(n) for n in (row['x'], row['y']))
                    or row['x'] == row['y'] or not row['name'].strip()):
                return False
        totals += len(records)
        last = saved
    return not expected and totals == count(index['latest_changes'])


REVISIONS = 'datadrawer/revisions/index.json'
BOOKS = 'bookgraveyard/sources/borrowed-pages.json'
BRANCHES = 'bankfamily/branches.json'
CHECKS = {
    REVISIONS: ('revised periods, edition files, hashes and changed reading totals', drawer_revisions),
    'datadrawer/deep-climate/records.json': ('NOAA study fingerprints, age order and separate climate sample totals', deep_climate),
    BRANCHES: ('branch locations, reporting periods, reported moves and separate notices', branches),
    'townheritage/world-heritage/sites.json': ('UNESCO site IDs, inscriptions, countries and content digest', heritage),
    'bikecounts/data/journeys/index.json': ('Toronto bike-share station IDs, time bands and trip outcomes', journeys),
    'oceanobservatory/data/plastics/index.json': ('NOAA sample groups, collection dates and pellet totals', plastics),
    'enforcementledger/lab/index.json': ('Ontario test file exclusions, repeated results and system totals', water),
    'strikewatch/data/settlements.json': ('agreement IDs, earlier expiries, CPI months and industry totals', settlements),
    'libraryworkbench/data/toronto.json': ('Toronto library branch histories, visits and circulation totals', library),
    'oicdiary/data/calendar.json': ('historical PC numbers, official links and quarterly approval counts', calendar),
    BOOKS: ('Seattle book IDs, checkout months and format coverage', shelf),
}

COMPANIONS = {
    'datadrawer/revisions/recent.json': (REVISIONS, 'recent changes, exact edition pairs and file digest', recent_figures),
    REVISIONS: ('datadrawer/data/status.json', 'revision dates, units, source tables and collection dimensions', drawer_coverage),
    BRANCHES: ('bankfamily/data/institutions.json', 'unique bank legal names for branch reports', institutions),
    'processinghistory/data/index.json': ('processinghistory/data/program-inventory.json',
        'national IRCC inventory dates, program identities and visa subtotals', inventory),
    'businessbench/data/status.json': ('businessbench/data/rent.json',
        'financial history editions, matched industries, profile aliases and regional counts', finances),
    BOOKS: ('bookgraveyard/sources/borrow-waves.json', 'checkout totals and missing formats by book and month', checkouts),
    'carecompass/data/status.json': ('carecompass/data/latest.json',
        'directory IDs, Alberta inspection histories, dates and capacity comparisons', alberta),
}
